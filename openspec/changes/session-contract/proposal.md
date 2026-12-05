# One door each way between the bridge and a session's life: `session-contract`

## Why

The bridge is where agents meet people in chat: messages, inboxes, authority, the policy of when to wake a role.
A session plugin is the life of one session: launch, resume, liveness, compaction, the work home, tabs.
The two already live apart in code — neither imports the other, and the plugin calls the bridge only as the `aimost` command — but the seam between them is not a contract, and it leaks in five places.

- The adapter interface exists, but the dispatcher does not use it for Claude Code: for the `claude` adapter it reads the session list itself, so the adapter's `live()` is an alias of the dispatcher's own code, and a `claude.py` an owner puts into the adapters directory is never asked about liveness.
- Knowledge of how a Claude Code session lives is copied: five readers of the transcript path, four of the session's name, three signals for "background", two ways to find a session by name, in the bridge and again in the plugin.
- The two disagree on a rename: the bridge resumes the newest session that was *ever* titled with the role, the plugin resumes the one whose *latest* title is the role.
- A resume the bridge starts gives the session a new id, and the plugin's work home is pinned to the old one.
- Two guards give a chat-mode session opposite orders about asking with buttons.

The wish is a clean split that survives either repo changing: the bridge reaches a session only through the adapter, the plugin reaches the bridge only through the command line and only when it is installed, the bundled `claude` adapter stays as the fallback so the bridge works without the plugin, and what is known about a Claude Code session has one owner on each side of the seam.

## What changes

- The adapter interface is written down as a contract in capabilities, not in Claude Code's mechanics: state of the session (`live`, `sessions`), deliver to a live idle session (`nudge`), bring back a closed one (`wake`), find the session (`find`), hint how the owner starts it (`hint`); every function is optional, and a harness with none of the first three still works through its own hooks reading the inbox on the next turn.
  The dispatcher asks what an adapter can do, never which harness it is; the courier and the model messenger become the `claude` adapter's private way of nudging.
  The reading of the harness's stores that hooks do (the name of the calling session, the end of a turn) is not an adapter function; it has one home in the bridge.
- The dispatcher asks the adapter's `live()` for every harness, Claude Code included; its own `claude agents --json` reading, the "busy but the turn ended" transcript test and the sniffing of `agentSetting` move behind the bundled `claude` adapter.
- A role's session is the one whose latest name is the role, for the resume, for the directory lookup and everywhere else a role is resolved to a session.
- The identity rule is stated once: the role name is the session's name, it matches the inbox name pattern, it is the one key of the inbox, the token file, the wake entry and the admission, and the bot's login is derived from it, never the other way.
- A background session is refused `cli` in `aimost inbox mode` itself, not only in `/agent mode` and in the plugin.
- The words a tool prints into a pane that do not count as the owner typing (`/wake-up`, `/compact`, `/self-compact`) become a setting with today's list as the default.
- All reading of Claude Code's stores in the bridge moves into one module; the copies of the transcript lookup and of the title reading are deleted.
- Other tools reach the bridge only through a documented subset of the command line.
- Two groups are the plugin's, handed over in a note: the session knowledge it provides as the `claude` adapter, and the two fixes on its side (the pin that follows a resume's new id, the role variable that leaks into sessions it starts).

## Impact

- Affected specs: `delivery` (the adapter requirement, the waking requirement and the session mode requirement modified; three requirements added), `authority` (the question requirement modified: the lifecycle words), `extensions` (one requirement added).
- Affected code: `src/aimost/adapters/__init__.py`, `src/aimost/adapters/claude.py`, a new `src/aimost/claude_store.py`, `src/aimost/dispatch.py`, `src/aimost/activity.py`, `src/aimost/hooks.py`, `src/aimost/inbox.py`, `src/aimost/connections.py`, `src/aimost/link.py`, `src/aimost/cli_inbox.py`, `src/aimost/turn_origin.py`, `docs/adapters.md`.
- Affected tests: `tests/test_adapters.py`, `tests/test_dispatch.py`, `tests/test_hooks.py`, `tests/test_connections.py`, `tests/test_commands.py`, `tests/test_turn_origin.py`, `tests/test_activity.py`.
- Deployment: no migration of state; the bundled `claude` adapter keeps today's behaviour for a bridge without the plugin.
  The plugin's adapter file arrives with the plugin's own release and only after the bridge release that honours a shadowing `claude` adapter (group 6).
- Needs the owner's answers to Q1 before group 7, and to Q3 and Q9 before the plugin's groups (`design.md`).
- Out of scope: a harness other than Claude Code and Codex; the plugin's own tab, compaction and playbook behaviour; the choice of the surface a resumed session lands in.
