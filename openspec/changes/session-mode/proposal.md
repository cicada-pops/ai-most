# The owner sets a session's mode in its own terminal, and only the owner: `session-mode`

## Why

A session's mode says whether the inbox wakes it and where its questions go.
Today the bridge writes the `chat` label itself: the delivery hook of a background session, of a role started with `--agent` and of Codex on its first event, and the dispatcher for a live session its adapter reports as background.
A label is stronger than everything derived, so a session that once ran in the background stays in `chat` after the owner attaches a terminal and types into it: its questions go to the chat while the owner sits at the terminal.
It happened on 06.12: a terminal session moved to the background by a stray key, kept the label, and every question went to Mattermost.

The owner had no direct way out of the terminal either.
The plugin of the session layer offers `/session-config mode auto`, but that writes the setting of another tool, not the bridge's label, so the label stayed; the working command, `aimost inbox mode <role> auto`, is a shell command the owner has to know.
One setting with two owners is the defect; the bridge owns the mode, so the bridge gives the command.

## What changes

- A label is the owner's choice only: no hook, dispatcher or launch writes one any more.
  A session live in the background derives `chat` for waking and delivery while it is so (the source `background`), recomputed on every read, and an unlabelled session asks where the owner spoke last, as it does today in `auto`.
- A plugin command `/session-mode [cli|chat|auto]`: the bridge's prompt hook applies it as `aimost inbox mode` does and answers with one line in the terminal, refusing the prompt so the model takes no turn — the way Claude Code's own `/config <key>=<value>` answers.
- `aimost setup --check` names the labels the bridge wrote before this change (design Q1).

## Impact

- Affected specs: `delivery` (the requirement "Session mode — chat or cli" modified; a requirement for `/session-mode` added).
- Affected code: `src/aimost/hooks.py` (`inbox_hook` stops labelling, a `session_mode` prompt hook), `src/aimost/dispatch.py` (stops labelling), `src/aimost/inbox.py` (`mode_of` takes the background fact and names the source), `commands/session-mode.md`, `hooks/hooks.json` (a `UserPromptSubmit` entry), `src/aimost/setup.py` (the check of Q1).
- Affected tests: `tests/test_inbox.py` (SessionMode), `tests/test_dispatch.py` (Wake), `tests/test_hooks.py` (AskGuard, a new SessionMode).
- Outside this repository: the session-layer plugin's `/session-config mode` stops keeping a mode of its own and calls `aimost inbox mode` where the bridge is installed — a note to that plugin, not part of this change.
- Out of scope: a menu like `/config` without arguments draws — a plugin cannot draw one.
