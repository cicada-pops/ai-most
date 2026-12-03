# Harness adapters and the wake registry

An [adapter](glossary.md#adapter) is the bridge-side knowledge of one coding-agent harness.
The dispatcher decides when a role must be woken; the adapter says how.
Behaviour is specified in `openspec/specs/delivery`; this page is the author's guide.

## The interface

An adapter is a Python module, duck-typed: no base class, no version pin.
It may define:

| Name | Required | What it is |
| ---- | -------- | ---------- |
| `NAME` | no | The adapter's name, informational. The file name (or bundled name) is what is looked up. |
| `MODEL_FLAG` | no | How the harness names its model flag (`--model`, `-m`), informational for the dispatcher. |
| `wake(name, *, model, args, flags, unread)` | yes | Builds the launch of the role's session. |
| `live(name)` | no | Liveness of the role's session. |
| `find(name)` | no | The harness session the role resolves to, as a string, or `None`. |
| `hint(name)` | no | The command that starts the role, as a string. |

Anything else a module carries is ignored.

`wake` receives the role `name`, the registry entry's `model` (a string or `None`) and `args` (a list of strings), the owner's `flags`, and `unread`, the number of unread events.
`flags` is a dict of the shape `{"args": [...], "settings": "..."}`: `args` is the owner's `AIMOST_WAKE_ARGS` split into words, `settings` is the role's resolved `--settings` value (empty when none).
An adapter applies what its harness understands and may drop the rest.
The adapter also composes the text the session is told to read: the bare `/inbox` where the harness takes it, a line naming `unread` where the wake word does.

`wake` returns one of three things:

- `(argv, cwd)`: the command as a list of strings and the directory to run it in.
  Everything is an argv element, never a shell string.
- `None`: there is no session behind that role's name.
  This is the "nobody to wake" case, not a failure; the owner gets a DM carrying `hint(name)`.
- It raises: a failure of this wake.
  The reason goes to the dispatch log in one line and counts as an `adapter` failure toward the role's failure streak.

`live(name)` returns `"none"`, `"idle"`, `"busy"` or `"waiting"`, or `None` when the query did not answer.
`hint(name)` is optional; without it the DM names `aimost wake add <role>`.

A detached launch gets the role in `AIMOST_ROLE` from the dispatcher, and the adapter's command must keep it in the environment of the session it starts, because the session's hook names its role by it.
Every call into an adapter (`wake`, `live`, `hint`, the import of the module itself, a synchronous launch) is bounded by `AIMOST_WAKE_TIMEOUT_S` (60 s); a call that raises or does not return is an `adapter` failure of that role and stops no one else.
A `hint` that raises or does not return falls back to the default text, and an import that does not return makes the adapter unloadable.

## Discovery

`aimost` looks for `<adapter>.py` in three places, in order, and the first hit wins:

1. `$AIMOST_ADAPTERS_DIR`
2. `~/.config/aimost/adapters/`
3. the adapters bundled with the bridge

A file in an earlier place shadows a bundled adapter of the same name.
A module that fails to import, or that raises when asked to wake, unwakes only its own role.
The dispatcher loop and other roles are not affected.

## The bundled adapters

Two adapters ship with the bridge: `claude` and `codex`.
They are the harnesses the bridge itself supports with hooks, so they are the ones whose launch mechanics it can keep correct.
Every other harness, and every other way to launch a known one, lives outside the bridge, in an adapter file of its own; the example below shows the shape.
The bundled set stays minimal on purpose: each bundled adapter is a promise to track its harness, and a surface-specific launch is the owner's policy, not the bridge's.

**`claude`** resumes the newest Claude Code session titled with the role name: `claude --bg <owner flags> -n <role> [--settings s] --resume <id> [--model m] /inbox`, run from the session's own directory.
It has `live`, from `claude agents --json`, so the dispatcher also nudges a live session instead of relaunching it.

**`codex`** runs `codex exec resume <session> <prompt>` detached, with `-m <model>` for the model.
It has no `live`, and it applies neither of the owner's `flags`; it logs that drop once.
The role resolves to a session only through the adapter's own map of role to session, a JSON file under the bridge's state directory (`adapters/codex-sessions.json`).
A session joins the map in one of two ways:

- It speaks to the bridge for the first time through its hook, and the hook names the session and the role (the role comes from `AIMOST_ROLE`).
  The first session to speak keeps the role.
- A resume the adapter launches keeps the entry it resolved through.

A session that never spoke to the bridge has no entry and is no session of that name; the harness's most recent session (`--last`) is never used, it may be a stranger's.
The session directory must be pinned in the entry's `args` (`-C <dir>`); with none pinned the role reports no session.
Where the map holds nothing for the role, the owner gets the "nobody to wake" DM with the start command from `hint`.
The adapter checks that the `codex` binary is on `PATH` before launching, and a missing binary is an `adapter` failure of that role.

## The registry

The registry is the file of roles the dispatcher may wake.
It lives at `$AIMOST_WAKE_LIST`, by default `wake.list` in the bridge's configuration directory, and it is TOML:

```toml
version = 1

[[entry]]
name = "reviewer"
adapter = "claude"
model = "sonnet"
relaunch = "on"

[[entry]]
name = "builder"
adapter = "codex"
args = ["-C", "/srv/build"]

[[entry]]
name = "pager"
cmd = ["sh", "-c", "notify-send \"$AIMOST_WAKE_PROMPT\""]
```

Fields:

- `name`: the role, matching the bridge's name pattern.
- `adapter`: the adapter name; absent means `claude`.
- `model`: passed to the adapter, which maps it to its harness's flag.
- `args`: extra launch arguments, passed to `wake` as a list.
- `cmd`: a black-box launch as an argv array, used instead of an adapter.
  The wake environment (`AIMOST_WAKE_ROLE`, `AIMOST_WAKE_COUNT`, `AIMOST_WAKE_PROMPT`) is handed to it.
- `relaunch`: `on`, `off` or `warn`; absent means `warn`.
- `version`: top level, written by the CLI; absent means 1. A file of a newer version is not loaded and says so.

An entry with a field the reader does not know is not woken, and the owner is told why.

Write the registry through the CLI, not by hand:

```
aimost wake add <role> [--adapter A] [--model M] [--args X]... [--cmd X]... [--relaunch on|off|warn]
aimost wake rm <role>
aimost wake show [<role>]
aimost wake migrate
```

`--args` and `--cmd` repeat, one element per occurrence, and are never split or shell-parsed: `--args -C --args /srv/build` is the two elements `-C` and `/srv/build`.
The writer refuses, writes nothing, and prints one line on stderr with exit code 2 when:

- the role name is outside the name pattern, or the model fails the model pattern;
- the adapter cannot be resolved through the discovery order (a typo would otherwise leave the role unwoken forever);
- `--relaunch` is given for a `cmd` entry or for an adapter without `live`, because their launch is the wake itself;
- the file is of a newer `version`, or is neither TOML nor the old line format (the line is named, with the repair).

Writes are atomic replacements under a lock, so two writers do not lose each other.
`aimost wake migrate` converts the old line format (`<name>`, `<name> --model <m>`, `<name> cmd <words>`) in place, idempotently, stamping `relaunch = "on"` on every converted entry except a `cmd` one.
It refuses while the running dispatch unit is older than the CLI or its version cannot be told, because an older reader would read the migrated file as garbage roles; run `aimost setup --fix` first.
The first `wake add` against an old-format file migrates it the same way.

## relaunch

`relaunch` is asked only of entries whose adapter has `live`, because only there does the bridge know a session is closed.

- `on`: a closed session is resumed through the adapter.
- `off`: it is never launched.
  A live session is still nudged; for a closed one nothing runs, no DM goes out, and the log names the leave-alone once an hour.
- `warn` (the default): nothing is launched; the owner gets one DM with the start hint per batch of new events, never repeated by a timer.

## Fire-and-forget and liveness

An adapter with `live` reports whether the session is alive, so the dispatcher resumes only a closed one and waits for a resume to end; the resume is retried no more often than every 15 minutes.
A liveness harness whose resume is not read never counts toward the failure streak; only a failed launch does.

An adapter without `live` is fire-and-forget.
The dispatcher starts the command detached and neither awaits it nor judges its exit code; there is no launch timeout.
A launch whose hand-off times out is not repeated within the same batch, the cursor decides.
The inbox cursor is the whole proof: if it moves within `AIMOST_WAKE_VERIFY_S` (300 s) the wake landed.
A cursor that did not move, judged at the latest when the next launch replaces the pending one, counts as an `adapter` failure of the role, and five such failures in a row (`AIMOST_WAKE_ALERT_N`) make one ALERT line and one DM to the owner.
A read wake ends the streak.
A fire-and-forget role is re-fired only per batch of new events, never by the 15-minute timer.
The only failure a detached launch can report before the hand-off is a missing executable, so an adapter checks for its binary and raises.

## A worked example: resume into a tmux tab

The question this page is asked first: "I want the resumed session in a tab I can see."
The bundled `claude` adapter resumes into a background session; an adapter of your own can choose the surface.
This one resumes the role's Claude Code session into a window of a tmux session.
It reuses the bundled `claude` adapter to find the session and its directory, and chooses only the launch.
It has no `live`, so it is fire-and-forget.

Save it as `~/.config/aimost/adapters/tmuxtab.py`:

```python
"""Resume a Claude Code session into a tmux window instead of a background session."""
import os
import shutil

NAME = "tmuxtab"
MODEL_FLAG = "--model"
SESSION = os.environ.get("AIMOST_TMUX_SESSION", "agents")   # the tmux session that holds the tabs


def hint(name):
    return f"`claude -n {name}` in a tab of the tmux session {SESSION!r}, or `aimost wake add {name} --adapter tmuxtab`"


def wake(name, *, model, args, flags, unread):
    if shutil.which("tmux") is None:   # the one failure a detached launch can report: raise, do not return None
        raise RuntimeError("tmux is not on PATH")
    from aimost.adapters import claude   # the bundled adapter already knows where a role's session lives
    sid = claude.find(name)
    if not sid:
        return None                      # no session of that name: the "nobody to wake" DM carries hint()
    resume = ["claude"] + [str(a) for a in flags.get("args") or []] + ["-n", name]   # the owner's permission flags
    if flags.get("settings"):
        resume += ["--settings", str(flags["settings"])]
    resume += ["--resume", sid] + [str(a) for a in args]
    if model:
        resume += [MODEL_FLAG, model]
    resume.append("/inbox")
    cwd = claude.session_dir(sid)
    argv = ["tmux", "new-window", "-d", "-t", SESSION + ":", "-n", name, "-c", cwd,
            "-e", f"AIMOST_ROLE={name}"] + resume
    return argv, cwd
```

Register it, then check:

```
aimost wake add reviewer --adapter tmuxtab --model sonnet
aimost wake show reviewer
```

Notes on what it does:

- `flags["args"]` and `--settings` ride in the command exactly as in the bundled `claude` adapter, so a resumed session keeps the owner's `AIMOST_WAKE_ARGS` permission flags; `-n <role>` names the session as the bundled adapter does.
- `-e AIMOST_ROLE=<name>` puts the role in the new window's environment, so the session's hook names its role; the dispatcher's own environment does not reach a window of a running tmux server.
- The tmux session named by `AIMOST_TMUX_SESSION` (default `agents`) must already exist; otherwise the launch does nothing, the cursor never moves, and the streak alerts.
- A fire-and-forget adapter is called again for every new batch of events, and this one opens a window each time; if the role may already sit in a window, make `wake` check that first.

## The seam is tested

The adapter seam is proven by a test, not by this page: `FixtureAdapter.test_a_fixture_from_the_adapters_dir_wakes_without_core_changes` in `tests/test_adapters.py` writes an adapter file into a directory, points `AIMOST_ADAPTERS_DIR` at it, and wakes a role through it with no change to the bridge.
The neighbouring tests there cover discovery order, a broken adapter that unwakes only its role, and the streak feed.
