# The owner sets a session's mode in its own terminal, and only the owner: `session-mode`

## Why

A session's mode says whether the inbox wakes it and where its questions go.
Today the bridge writes the `chat` label itself: the delivery hook of a background session, of a role started with `--agent` and of Codex on its first event, and the dispatcher for a live session its adapter reports as background.
A label is stronger than everything derived, so a session that once ran in the background stays in `chat` after the owner attaches a terminal and types into it: its questions go to the chat while the owner sits at the terminal.
The way back is a shell command the owner has to know, `aimost inbox mode <role> auto`; nothing in the session itself offers it.

## What changes

- `auto` becomes an explicit value like `chat` and `cli`, and the default: the mode file holds one of the three, a missing file reads as `auto`, and `aimost inbox mode` prints the value first and, for `auto`, what it resolves to now (`auto → chat (own bot; …)`).
- The mode is the owner's choice only: no hook, dispatcher or launch writes it any more.
  A session in `auto` that is live in the background resolves to `chat` for waking and delivery while it is so (the source `background`), recomputed on every read, and asks where the owner spoke last.
- A plugin command `/session-mode [cli|chat|auto]`: the bridge's prompt hook applies it as `aimost inbox mode` does and answers with one line in the terminal, refusing the prompt so the model takes no turn — the way Claude Code's own `/config <key>=<value>` answers.
- `aimost setup --check` lists the `chat` labels that may have been written by an earlier version (design D3).

## Impact

- Affected specs: `delivery` (the requirement "Session mode — chat or cli" modified; a requirement for `/session-mode` added).
- Affected code: `src/aimost/hooks.py` (`inbox_hook` stops labelling, a `session_mode` prompt hook), `src/aimost/dispatch.py` (stops labelling), `src/aimost/inbox.py` (the mode file holds `auto|chat|cli`; `mode_of` takes the background fact and names the source), `commands/session-mode.md`, `hooks/hooks.json` (a `UserPromptSubmit` entry), `src/aimost/setup.py` (the check of D3).
- Affected tests: `tests/test_inbox.py` (SessionMode), `tests/test_dispatch.py` (Wake), `tests/test_hooks.py` (AskGuard, a new SessionMode).
- Out of scope: a menu like `/config` without arguments draws — a plugin cannot draw one.
