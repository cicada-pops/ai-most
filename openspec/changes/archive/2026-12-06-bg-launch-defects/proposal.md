# Closed launches of a daemon-hosted harness, and one role with two live sessions: `bg-launch-defects`

## Why

Some harnesses run a background session in a [harness daemon](../../../../docs/glossary.md#harness-daemon): Claude Code's `claude --bg` is a client that hands the session to a daemon and exits at once.
The daemon is started on demand by whichever client comes first, outlives it, spawns every session itself, and builds the session's environment from its own process and the settings files — not from the client that asked.
The dispatcher's closed launch of the `claude` adapter is such a client, and the code treats it as if it were the session.

What goes wrong today:

- The provider of a role reaches a daemon-hosted session only in a settings file; a gateway given as process variables is not passed on, and the harness stops the session.
  Yet the dispatcher starts a closed launch of a liveness adapter with its whole environment (`wake_run` with no `env`), while a detached launch gets a short allowlist: two launches of one bridge, two environments, and the first one may decide the provider of the daemon every later session gets.
- The dispatcher counts the client exiting 0 as a successful resume and ends the role's failure streak at once (`wake_ok(name, "resume")`).
  A session the daemon stops seconds later is invisible to the streak, so a role that can never start is retried every fifteen minutes and its owner is never told.
- The launch runs inside `systemd-run --scope` with `MemoryMax=4G`, which holds the client only: if the client started the daemon, the daemon and every session it spawns land in that scope together; if the daemon was already up, the session is not in the scope at all.
  The cap bounds either nothing or unrelated sessions together.
- A role can have two live sessions under one name: a session moved to the background, a resumed copy, a second start.
  The adapter's `sessions()` lists both, but the dispatcher reads the first row for the role's state and nudges by name, so a chat message may wake a copy the owner has left, and nobody is told there are two.

## What changes

- One function builds the environment of every adapter launch, closed and detached alike, by the rule the owner chooses (`AIMOST_LAUNCH_ENV`): `all`, the default — everything but the provider variables the adapter names and what the owner drops (`AIMOST_LAUNCH_ENV_DROP`); or `listed` — only the bridge's variables, the owner's session environment and what the owner keeps (`AIMOST_LAUNCH_ENV_KEEP`); `docs/adapters.md` gives both lists and examples.
  A provider is selected by the role's settings, never by process variables.
  A `cmd` entry keeps the dispatcher's environment as documented.
  An adapter may name its harness's provider variables (`PROVIDER_ENV`); the dispatcher says once at start which of them its own environment carries — names, never values — and that adapter launches do not pass them on.
- A role that cannot start is reported at once from its own bot: a minute after a resume whose session is gone, a reply in the thread of each waiting post and a direct message to the owner with the start hint — not after five failures.
- An adapter may declare that its launch only hands the session to a harness daemon (`HANDS_OFF`; `claude` does): the client then runs in its own scope without a memory cap, and the spec says what the cap bounds.
- When `sessions()` reports more than one live session under a role's name, the dispatcher wakes none of them and the role's bot tells the owner at once which is which — background or terminal, directory, start, last activity — and which to keep; the decision log says `ambiguous`, and `aimost setup --check` names the role.

## Impact

- Affected spec: `delivery` (ADDED: four requirements).
- Affected code: `src/aimost/dispatch.py` (`wake_run`, `_detached_env`, `verify`, the pass over a role), `src/aimost/adapters/__init__.py` and `claude.py` (`HANDS_OFF`, `PROVIDER_ENV`, `session_id` in rows), `src/aimost/cli_setup.py`, `src/aimost/trace.py`, `docs/adapters.md`; tests in `tests/test_dispatch.py`, `tests/test_adapters.py`, `tests/test_inbox.py`.
- Behaviour a person can see: a role whose resumed session dies at once is reported within about a minute, in the waiting thread and to its owner; a gateway in the dispatcher's environment no longer rides into closed launches; `AIMOST_WAKE_MEM` applies only to launches that are the session; a role with two live sessions is not woken and its owner is told which is which.
