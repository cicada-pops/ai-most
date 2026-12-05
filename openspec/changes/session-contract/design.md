# Design: one door each way between the bridge and a session's life

Facts below were re-read on 05.12 in the code of `origin/main` of this repo (`908988e`, release 0.1.30) and in `main` of the session plugin repo (`939ecc8`, release 0.7.0).
Nothing was run unless a line says so; "read" means read in the source.
The first survey this design starts from was made on an older branch, and where it did not hold on `main` the section "What did not hold" says so.

## The facts

### What the bridge knows about how a Claude Code session lives

| Knowledge | Where in the bridge (read) |
| --- | --- |
| the list of live sessions: `claude agents --json`, `[]` without the binary, `None` when it did not answer | `dispatch.agents_list` `dispatch.py:249-263`; `live`, `status` `dispatch.py:266-277` |
| a silent list leaves the Claude roles alone this pass; the list feeds the bot status and the waiting reminder | `_pass_once` `dispatch.py:631-650` |
| liveness of a role: the dispatcher reads the list itself for `claude` and for an unlisted role, whatever adapter file is found | `_one` `dispatch.py:796-805` (`own_list = (not registered) or aname == "claude"`) |
| "busy" becomes "idle" when the transcript says the turn ended or has been quiet for `AIMOST_BUSY_QUIET_S` | `_resolve_busy` `dispatch.py:701-712`, `turn_origin.turn_ended` `turn_origin.py:163` |
| a live session with `agentSetting` in its transcript, or a background one, labels itself `chat` | `_one` `dispatch.py:748-762` |
| the message to a live idle session: the courier, then the model messenger | `_wake_idle` `dispatch.py:917-962`, `wakecourier.py` |
| resume of a closed session: `claude --bg <flags> -n <role> [--settings s] --resume <id> [args] [--model m] /inbox`, no `--agent`, no home handling | `adapters/claude.py` `wake` |
| role to session: every transcript that ever held `"customTitle":"<role>"`, the newest by mtime, the latest title not checked | `adapters/claude.py` `find`, `connections.py:177-200` (`session_cwd`), `connections.py:103-127` (`_find_transcripts`) |
| a detached launch carries `AIMOST_ROLE=<role>`, and the adapter guide requires keeping it | `_detached_env` `dispatch.py:328-335`, `docs/adapters.md` |
| the bot status of every session from the list | `activity._states` `activity.py:290`, `status_sync` `activity.py:354`, `waiting_notify` `activity.py:468` |
| refusal of `cli` for a background session: only in `/agent mode`, not in `aimost inbox mode` | `link._mode` `link.py:912`; `cli_inbox.py:64-67` |
| the transcript path of a session id, five readers | `inbox.transcript_of` `inbox.py:512`, `inbox.session_name` `inbox.py:548`, `dispatch.transcript_of` `dispatch.py:284`, `activity._transcript` `activity.py:393`, `activity.last_action` `activity.py:442` |
| the name of a session: `AIMOST_ROLE`, else the last title in the transcript | `hooks._title_of` `hooks.py:65-114` (incremental, cached), `inbox.session_name` `inbox.py:539-563` (whole file) |
| the "background" signal, three forms | env `CLAUDE_CODE_AGENT` or `CLAUDE_CODE_SESSION_ATTENDED == "0"` `hooks.py:187`; list entry `kind == "background"` `dispatch.py:759`, `link.py:912` |
| the plugin's lifecycle words, hard-coded | `turn_origin.LIFECYCLE` `turn_origin.py:125` |
| the plugin's command named in a deny text | `hooks.py:292` (`/session-config mode cli`) |
| read-only rule for `claude agents --json` in the peer guard | `hooks.py:606` |
| ai-most types into no pane; its only zellij code is the peer guard's read rules | `hooks.py:579-598` (grep of `src/` for zellij, tmux, send-keys: nothing else) |

### Where the plugin calls the bridge

One locator: `deliver.aimost()` `deliver.py:17-22`, the path in `AIA_AIMOST` (`-` means off), else `aimost` on `PATH`, else nothing.
It runs only commands: `aimost inbox put|mode|count|name|unread|follow`, `aimost post [--new-thread]`, `aimost confirm --spec -`.
Every call has a fallback when the bridge is absent (read in the survey of the plugin's callers; this design did not re-read each one).
No Python import of `aimost` in the plugin and none of `aia` in the bridge (grep).

### Where the plugin knows the same things

| Knowledge | Plugin (read) |
| --- | --- |
| the list of live sessions; any failure is `[]`, so a hung query reads as "nobody is alive" | `claude.agents` `claude.py:35-41` |
| idle: a background session needs `state == "done"` besides `idle` | `claude.is_idle` `claude.py:60-64` |
| transcript by session id, `$AIA_PROJECTS` override, no `CLAUDE_CONFIG_DIR` | `claude.transcript` `claude.py:71-73` |
| title by session id: the last custom title, whole file | `claude.session_title` `claude.py:93-101`, a second copy `tab._title` `tab.py:110-115` |
| session by name: the newest transcript of the working directory's project whose last title is the name | `tab.last_session` `tab.py:118-127` |
| a resumed background session has a new id; the pin of the work home follows it | `tab.py:419-430`, `compact.relaunch_bg` `compact.py:226-262`, `home.rebind` `home.py:125-135` |
| a resume always carries `--agent <role> -n <name>` | `tab.py:406` |
| background, two forms | `CLAUDE_CODE_SESSION_KIND == "bg"` or a `--bg` ancestor process `ask_guard.py:92`, `procs.in_background`; `CLAUDE_CODE_SESSION_ATTENDED == "0"` `session_config.py:146` |
| the environment a started session gets: minus `CLAUDE*` markers and the configured `env_drop`, `AIMOST_*` kept | `claude.run` `claude.py:22-33`, `freshenv.DROP` `freshenv.py:24`, `tab.py:411` |
| a turn that ends in a text question is sent back unless `AskUserQuestion` was used; skipped only for background and `-p` | `ask_guard.py:55-61, 91-97, 113-125` |

### The two guards (read, not run)

The bridge's ask guard denies `AskUserQuestion` for a session that has a bot and whose mode is not `cli`, and orders `aimost post --ask` instead (`hooks.py:266-300`).
The plugin's Stop guard counts only an `AskUserQuestion` call as asking with buttons (`ask_guard.py:55-61`), and skips only a background or `-p` session.
A foreground chat-mode session that asks through `aimost post --ask` and ends its turn on a text question is therefore blocked by one guard for what the other one ordered.

### What did not hold from the survey

- "The adapters package is not on `main`": it is, since 0.1.25 (`src/aimost/adapters/`, `docs/adapters.md`, the registry as TOML).
- "The dispatcher's idle nudge is a `claude -p` with a model": that is only the model messenger, now the fallback and the choice `AIMOST_WAKE_COURIER=model`; the default is the courier, a loopback server inside the dispatcher (`wakecourier.py`, delivery spec).
  The survey proposed moving the model messenger behind `nudge`; the courier, its credential isolation and its version guard are what would move.
- Several line numbers moved (`inbox.transcript_of` 438 to 512, `inbox.session_name` 465 to 548, `link._mode` 836 to 912, `hooks.py` ask-guard text 280 to 292); the claims stayed true.
- New, not in the survey: a `claude.py` an owner puts into the adapters directory shadows the bundled one in discovery, but for `claude` the dispatcher still reads the list itself, so the shadow's `live()` is never called (`dispatch.py:797`).
- New: the plugin's `claude.run` takes `env_drop` from the plugin's own `restart.env_drop` setting (`tab.py:411`), so the `AIMOST_ROLE` leak can already be closed by configuration; only the default is missing.
- Held as the survey says: five transcript readers, the rename disagreement, the missing pin move on a bridge resume, the hard-coded lifecycle words, the two guards, the refusal of `cli` for a background session living outside `aimost inbox mode`.

## Decisions

### D1. Two doors, nothing else

The bridge reaches a session through the adapter interface only, and an adapter is whatever answers there: the bundled module, or a file in the adapters directory.
The plugin reaches the bridge through the `aimost` command only, and only when it is installed; its calls keep their fallbacks.
No code import crosses the seam in either direction.
The bridge never runs a plugin command by itself; the one place a plugin's command runs on the bridge's behalf is an adapter file the owner installed, which is the owner's wiring and not the bridge's knowledge.

### D2. The interface, function by function

| Function | Required | Why it is in the contract |
| --- | --- | --- |
| `wake(name, *, model, args, flags, unread)` | yes | The one thing every harness must be able to say: how the role's closed session starts again. Launch and resume are one function because the bridge never launches a session that never existed: `None` means there is no session behind the name. |
| `live(name)` | no | The answer to "may the bridge launch, nudge or leave alone". Without it a harness is fire-and-forget, a shape and not a fault. New: the dispatcher asks it for every harness, Claude Code included. |
| `find(name)`, `hint(name)` | no | As today. |
| `sessions()` | no | The live sessions of the harness in one neutral row each: `name`, `status` (`idle`, `busy`, `waiting`), `waiting_for`, `cwd`, `background`, `role_session`. Three bridge features need the whole list without a role asking: the bot's status, the waiting reminder and the refusal of `cli` for a background session. Without it those features have no input for that harness, which is a shape. |
| `nudge(name, text, *, fallback=False)` | no | Tell a live idle session to read its inbox: `"ok"`, `"target"` (the session is not there, the target's fault) or `"fault"` (the way itself is broken). The dispatcher calls it again with `fallback=True` after a `fault` when the signature accepts it, which is today's order of the courier and the model messenger. Without it a live session of that harness is left to its own hooks, as today for every harness but Claude Code. |

Not in the contract: `name_of(session)` and `turn_info(session)` (Q1).
The hooks that need them run in the harness's process, on every tool call, from the hook input the harness hands them; an adapter that a plugin installs would be a subprocess per tool call there.
Their one home is `claude_store.py` in the bridge (D5).
The model flag and the owner's flags stay as they are: `MODEL_FLAG` informational, `flags` handed to `wake`.

### D3. Liveness for every harness, one query per pass

The dispatcher asks `live(name)` of the entry's adapter for every role, an unlisted role included (it is a Claude Code session by default, that is the `claude` adapter), and the special case for `claude` disappears from `_one`.
Whatever the adapter file says is then heard: a `claude.py` in the adapters directory that shadows the bundled one is the owner's replacement of the whole Claude Code support, liveness included.
"Idle" in the answer is the adapter's word that the session can be told to read its inbox now: for Claude Code that includes "busy, but the turn ended or the transcript has been quiet", which moves into the bundled adapter with `AIMOST_BUSY_QUIET_S` (Q5).
The dispatcher no longer reads a transcript for liveness.
The bundled `claude` adapter answers every `live` and `sessions` of one pass from one `claude agents --json` call: it keeps the parsed list for a few seconds (`AIMOST_LIVE_TTL_S`, default 10) so five roles cost one query and not five (Q7).
A query that did not answer is `None`; the roles of that harness are left alone this pass, and the other harnesses go on, as the waking requirement says today.
The pass-level line "claude agents --json did not answer" becomes the generic hourly line of an adapter that did not answer.

### D4. A role's session is the one whose latest name is the role

`find` and the directory lookup keep their cheap candidate search (`grep -lF` for the title text, never reading a transcript whole), then keep only the candidates whose last `custom-title` record names the role, and take the newest of those.
The last title is found by streaming the title records of the candidate (a `grep` for the record type prints only those lines), so memory stays flat.
A live session found in the harness's own session registry already carries its present name, so the live path is right and only the closed one needs the check.
A session renamed away from the role is not the role's session any more, and the role without a session is the "nobody to wake" case with its hint.
The resume gives the session a new id and the new transcript is a copy ending in the same title, so the newest-by-mtime rule among the candidates with the right last title picks the new one.
Whether the plugin's `last_session` rule (the project of one directory only) is also needed is its own matter: the bridge resumes from the directory the transcript names, in any project.

### D5. One home for the reading of the harness's stores

A new module `claude_store.py` holds everything the bridge reads from Claude Code's directories: the transcript path of a session id (honouring `CLAUDE_CONFIG_DIR`), the title (the incremental, cached reader the hooks use today), the first working directory, the session registry file, the parse of `claude agents --json`, the tail of a transcript.
The bundled `claude` adapter is thin over it; the hooks, `activity`, `inbox` and `connections` call it and no one globs `projects/*/<id>.jsonl` any more; a source-scan test keeps it so.
The hooks call `claude_store` directly and not the adapter that discovery finds, because a shadowing adapter file must not be able to slow every tool call or break a hook (Q1).
The turn analysis in `turn_origin` stays where it is: it classifies transcript records for the guards, it is hook-side, and it reads through `claude_store`.

### D6. The identity rule

The role name is the harness session's name (`claude -n`, `/rename`), it matches the inbox name pattern (`inbox.NAME_RE`), and it is the one key of everything the bridge keeps for the role: the inbox files, the mode label, the token file `bots/<connection>/<role>`, the admission lists, the wake entry, the codex map, the activity and marks files.
The bot's login is derived, in one direction only: `<prefix>-<role>`, or the bare role for a shared bot or after a prefix drop; the bridge learns the login from the token (`/users/me`) and never derives a role from a login by stripping a prefix.
The mapping role to bot is the bridge's and no other tool writes it (Q12).
The plugin's `name` is the same string; the plugin's own "role" (the agent definition passed as `--agent`) is a different thing that the bridge never sees and never uses as a key.
Where the plugin and the bridge must agree, they agree on the session's name.

### D7. The lifecycle words are a setting

`turn_origin.LIFECYCLE` is the plugin's vocabulary written into the bridge.
The list becomes a setting: `<config>/lifecycle`, one command name per line, with `AIMOST_LIFECYCLE` (space-separated names) over it, and today's three (`wake-up`, `compact`, `self-compact`) when neither is set (Q8).
The plugin's release notes tell its users to list a command it adds; nothing changes in behaviour by default.

### D8. `cli` for a background session is refused in one place

One function of the bridge says whether a role's live session is background, from `sessions()` of its adapter (until group 6b, from the list the bridge reads today), and `aimost inbox mode <role> cli` and `/agent mode <role> cli` both call it.
`aimost inbox mode` takes the refusal as exit code 3 with the reason, as the command post does in words.
A session that is not live is not refused: nobody can say how it will run, and the label is the owner's.
The plugin's `/session-config` keeps its own early refusal as a courtesy (it can see its own process) and stops being the only one.

### D9. The bundled `claude` adapter stays, frozen to today

It is the fallback that lets the bridge work without the plugin: resume with `--bg -n <role> --resume <id>`, liveness from the agents list, the courier nudge.
It adds no home pin, no `--agent`, no tab: those are the plugin's life of a session and arrive with the plugin's adapter, which shadows it.
Every behaviour of the bundled adapter that today is also in the plugin is listed in the hand-off note, so that nothing is lost when the plugin's adapter shadows it.

### D10. What the plugin's adapter is

A file `claude.py` in the adapters directory, written by the plugin's setup, that answers the interface by calling the plugin's command (`aia session live|sessions|resume|nudge … --json`) as a subprocess (Q3).
It is bounded by the dispatcher's wake timeout like any adapter.
It must treat a missing optional function as a shape and must not fail when the bridge is older than it expects (Q4).
The bridge ships no knowledge of it beyond the interface.

## Questions

Each default below was taken on 05.12 and awaits the owner's answer.

- Q1. Do the hook-side reads (the name of the calling session, the end of a turn) stay in the bridge as one module and out of the adapter interface?
  Default taken 05.12: yes (D2, D5); the one real owner of "how a Claude Code session lives" is then the adapter for everything the dispatcher asks and `claude_store` for everything a hook reads, and the plugin keeps its own readers for its own commands.
  The alternative, `name_of` and `turn_info` as adapter functions, puts a subprocess on every tool call.
- Q2. Does `nudge` belong in this change?
  Default taken 05.12: yes, as the last group (6c), with no change an owner can see; the courier and the model messenger move behind the bundled adapter's `nudge`, the failure kinds `courier` and `-p` and their alerts stay as they are.
  The alternative is to leave the courier in the dispatcher and name it as the one exception to "only through the adapter".
- Q3. Does the plugin's adapter call its command as a subprocess or import the plugin?
  Default taken 05.12: subprocess with JSON on stdout; an import ties the plugin's Python environment to the dispatcher's.
- Q4. Does the interface get a version marker?
  Default taken 05.12: no; the spec's stance "no version pin" stays and optional functions are told by shape.
  The plugin's adapter reads `aimost --version` itself if it needs to.
- Q5. Does "idle" in `live()` include "busy, but the turn ended"?
  Default taken 05.12: yes; the dispatcher stops reading transcripts and the rule moves unchanged into the bundled adapter.
- Q6. Is the row of `sessions()` right: `name`, `status`, `waiting_for`, `cwd`, `background`, `role_session`?
  Default taken 05.12: these six, the first four being what the bot status reads today and the last two what the `chat` default reads today; the bridge ignores unknown fields.
- Q7. How long may an adapter keep one answer of the session list?
  Default taken 05.12: the bundled adapter keeps it `AIMOST_LIVE_TTL_S` (10 s); a third-party adapter is bounded per call and may cache as it likes.
- Q8. Where does the list of lifecycle words live?
  Default taken 05.12: `<config>/lifecycle` and `AIMOST_LIFECYCLE`, today's three as the default.
- Q9. Does `claude --bg --resume <id>` without `--agent` keep the session's agent definition?
  Not checked.
  Default taken 05.12: the bundled `wake` stays as it is (no `--agent`); the plugin's adapter passes the agent its recipe records; the answer decides whether the bundled adapter needs a fix of its own, found by a run on a live session before group 6.
- Q10. Who closes the `AIMOST_ROLE` leak?
  Default taken 05.12: the plugin, by dropping `AIMOST_ROLE` from the environment of a session it starts when the variable names another session (its `env_drop` already carries it); the bridge's precedence of the variable over the title is left as it is, because Codex has no other name.
- Q11. Who yields in the two ask guards?
  Default taken 05.12: the plugin's guard steps aside when `aimost inbox mode <name>` reports a session in chat (label or derived) with a bot, and counts an `aimost post --ask` in the turn as asking; the bridge's guard is unchanged.
- Q12. Who owns the mapping from a role to its bot?
  Default taken 05.12: the bridge only; the plugin may ask the session's name through `aimost inbox name` and nothing else.
- Q13. Is "frozen" (D9) what the owner means by the bundled adapter staying as the fallback?
  Default taken 05.12: yes, bug fixes and Claude Code's format changes only, no new features; features go to the plugin's adapter.

## Questions of the owner, answered in full

### Q-first-run. A role that never had a session

Today nothing starts a session from nothing.
`wake` of each bundled adapter answers `None` when no session carries the role's name (`claude`: no transcript with `"customTitle":"<role>"`; `codex`: no entry in the map or no pinned directory), and the dispatcher turns that into the "nobody to wake" DM with the adapter's `hint` verbatim (for `claude`: `` `claude -n ops` in its directory, or `aimost wake add ops --relaunch on` ``).
`docs/adapters.md`, "The bundled adapters, exactly", has the case by case.

Options:

- Stay hint-only.
  The owner starts the session by hand once, with the name; from then on `find` resolves it and the bridge can resume it.
  Nothing the bridge does depends on a directory, a model or a permission mode it would have to guess.
- An optional adapter function `start(name, directory)` that creates a fresh session and answers its id or `None`.
  It is fit for an adapter that owns a surface, for example a terminal-pane adapter that opens a tab in the owner's multiplexer and starts the harness there.
  The dispatcher would call it only for a role whose registry entry says `start = "on"` and only when `wake` answered `None`, and a `start` that raises would be an `adapter` failure of that role.
  It would never be in the bundled `claude` adapter: a directory and a permission mode for a session that never existed are the owner's policy, not the bridge's.

Default taken 05.12: hint-only; no `start` in the interface of this change.
Open question for the owner: is a registry-opted `start` wanted at all, and if so is it a later change of its own?

### Q-busy-needs-adapter. Why `live` is an adapter function

The state of a session, idle or busy or waiting, is knowledge of its harness: where the harness keeps its sessions, what it calls a state, when a busy session has in fact finished its turn.
Without `live` the bridge cannot tell an idle session from a busy one.
It would then either interrupt a working session with a message in the middle of its turn, or never wake a session that is waiting for it.
That is why an adapter without `live` is treated as closed and fire-and-forget, with the cursor as the only proof (a shape of its harness, not a fault), and why `relaunch` is asked only of adapters that have `live`.

`claude` and `codex` are two examples of a harness, and a third plugs in the same way: one code path in the dispatcher, whatever answers behind the adapter.
Today that is not so.
In `_one` the line `own_list = (not registered) or aname == "claude"` makes the dispatcher read `claude agents --json` itself for Claude Code, a role not in the registry included, and run its own courier; the bundled `claude.live` is a copy of that code that the dispatcher does not call, and a `claude.py` of the owner in the adapters directory is asked only whether it has `live`, never for the answer.
Every other adapter is asked `live` and is never nudged.
This change removes the special case: the reading, the busy-after-turn rule and the one-query-per-pass snapshot move into the bundled `claude` adapter (D3), the nudge gets one seat for every harness (6c), and the dispatcher holds no knowledge of any harness's session list.

For `claude` the state rests on the harness's own state files, which `claude agents --json` aggregates; the bridge reads only `name` and `cwd` of those files (`connections.py:180`) and the entries' `name`, `status`, `sessionId`, `kind`, `waitingFor`, `cwd`.
Which other fields the files hold, and whether a process id is checked for a session, no code of the bridge reads, and this document claims nothing about them.

### Q-codex-state. How to learn a Codex session's state without extra software

The bundled `codex` adapter has no `live`: a Codex role is always treated as closed, fire-and-forget.
Whether Codex keeps a source of a session's state is not verified.
The files under `~/.codex` that were seen by name (a history file, a `sessions` directory, database files) are not referenced by any code or document of the bridge, and nothing is claimed about their content.

Plan to investigate, each step read-only and on a scratch Codex home, not the owner's:

- List what a running `codex` session and a finished one leave in its home directory, by comparing the directory before, during and after a session; read the names and the sizes first, and a file's content only where it is plainly the harness's own state.
- Look for a per-session record that changes with the turn (a file whose modification time moves while a turn runs and stops when it ends), as a candidate for idle against busy.
- Look for a process-level source: the process of a running session found by its command line, and whether it can be matched to a session id, so that "process alive" gives `none` against `idle or busy`.
- Look for a socket or a lock a running session holds, and whether its presence says a session is open.
- Check whether Codex has a command that lists sessions or states, as `claude agents --json` is for Claude Code.

What decides: a source that answers idle against busy without software of the owner's beyond the harness gives `live` to the `codex` adapter; a source that answers only alive against not gives `none` and `idle` with `busy` unknown, which is not enough to nudge and is left as a note.
Default taken 05.12: no `live` for `codex`, no claim, until the investigation is done; the owner's answer decides whether to run it.


Not determined by reading: whether the two guards do collide in a live session (not run); whether the plugin's user units see `aimost` on their `PATH` on the owner's machine (not checked); whether a hung `claude agents` is common enough for the plugin's `[]` on failure to matter.
