# Tasks — bg-launch-defects

## 1. One environment for adapter launches, red first

- [ ] Tests first, red on the shipped code: by default a closed adapter launch's environment holds no `ANTHROPIC_*`, `CLAUDE_CODE_USE_*` or OAuth token and holds `AIMOST_ROLE`, `SSH_AUTH_SOCK` and the other unit variables; `AIMOST_LAUNCH_ENV_DROP` removes names and prefixes; `AIMOST_LAUNCH_ENV=listed` passes only the bridge's variables, the session list and `AIMOST_LAUNCH_ENV_KEEP`, never a provider variable; the detached launch's environment is the same mapping; a `cmd` entry still gets the whole environment plus `AIMOST_WAKE_*`.
- [ ] One builder (`_detached_env` renamed for both paths) used by `wake_run` for an adapter launch; `wake_run` keeps its `env` parameter for the `cmd` and messenger callers.
- [ ] `PROVIDER_ENV` read from the adapter (optional); `claude` names the courier's strip list, one constant shared; one `dispatch.log` line at dispatcher start naming the provider variable names its environment carries for the adapters in use (names, never values), silent when there are none.
- [ ] `docs/adapters.md`: a section on the environment of a launch — the two rules, the default session list, the provider rule, and examples of variables to keep or drop (macOS `TMPDIR`, X11 `XAUTHORITY`, company certificates, a proxy).

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_dispatch.LaunchEnv tests.test_wakecourier -v` — the check must catch:

- a gateway variable in the dispatcher's environment reaching the `claude --bg` argv's process environment.
- the closed path lacking `AIMOST_ROLE` that the detached path has.
- a `cmd` entry losing its environment by accident (it keeps it).
- a start-up line that prints a value.

## 2. A role that cannot start is reported at once, red first

- [ ] Tests first, red on the shipped code (`tests/test_dispatch.py` DeadResume): a resume whose session `live` reports `none` at the settle time is reported on the first pass after it — a reply from the role's bot in each waiting post's thread and one direct message to the owner with the start hint; a second failure without new events reports nothing; `idle`, `busy`, `waiting` or no answer reports nothing; a role without a bot reports through the relay's direct message.
- [ ] `AIMOST_WAKE_SETTLE_S`; the settle check in the dispatcher's pass, the report and its once-per-batch mark; the failure still fed to the streak.
- [ ] `trace`: the `wake-verdict` record says `gone`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k DeadResume -k Trace -v` — the check must catch:

- a dead resume reported only after five failures, or not at all.
- a report that misses the waiting thread or comes from another bot.
- a live role that has not read yet reported as dead.
- the same report sent again on a retry without new events.

## 3. The scope of a hands-off launch, red first

- [ ] Tests first, red on the shipped code: a launch of an adapter with `HANDS_OFF = True` runs under `systemd-run --scope` with neither `MemoryMax` nor `MemorySwapMax`; every other launch keeps `AIMOST_WAKE_MEM`.
- [ ] `HANDS_OFF` read like `MODEL_FLAG` (optional, informational otherwise); `claude` sets it; `wake_run` takes a `capped` flag from the plan.
- [ ] The module docstring's sentence about the scope corrected, `docs/adapters.md` names `HANDS_OFF`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_dispatch.Scope tests.test_adapters -v` — the check must catch:

- the cap staying on the client of a hands-off launch.
- the cap vanishing from the codex adapter's unit or from a `cmd` entry.

## 4. Two live sessions under one name, red first

- [ ] Tests first, red on the shipped code: two rows named `ops` in `sessions()` and unread events — no nudge, no resume, one direct message from the role's bot with a line per session (background or terminal, directory, start, last activity, id) and the advice to keep the one active last, a `wake-skipped` record with `ambiguous`; the next pass without new events sends no second message; one row again — the role is woken as today; an adapter without `sessions()` — as today.
- [ ] The count in the dispatcher's pass over a role, before `live`; `session_id`, `started_at`, `last_active_at` in the `claude` adapter's rows and in the contract table of `docs/adapters.md`; the reason word in `src/aimost/trace.py`.
- [ ] `aimost setup --check`: a role with two live sessions is a ✗ naming them.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_dispatch tests.test_inbox -k Ambiguous -v` — the check must catch:

- a nudge or a resume sent while two sessions carry the name.
- the owner told again on a pass without new events.
- a role with one live session left unwoken.

## 5. Close-out

- [ ] Full suite and the spec gates.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` and `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary tests.test_prose_lines`.
