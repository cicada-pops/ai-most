# Tasks — session-mode

## 1. `auto` as a value, and no automatic writes (red first)

- [ ] Write the failing tests first: `tests/test_inbox.py` (SessionMode: `auto` is written and read back; a missing file reads as `auto`; the printed line starts with the value; a background fact resolves `auto` to `chat` with the source `background` and writes no file; `chat` and `cli` still win), `tests/test_dispatch.py` (Wake: a `role_session` row writes no label), `tests/test_hooks.py` (InboxHook: a first event with `CLAUDE_CODE_SESSION_ATTENDED=0` writes no mode file; AskGuard: a background session in `auto` asks in the terminal when the owner typed this turn).
- [ ] `inbox.set_mode` writes `auto` instead of removing the file; `inbox.mode_of(role, background=False)` reads `auto`; the printed line of `aimost inbox mode` and `/agent mode`; `hooks.inbox_hook` and `dispatch` pass the fact instead of calling `set_mode(..., if_unset=True)`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k SessionMode -k Wake -k InboxHook -k AskGuard -v` — the check must catch: any mode file written by a hook or the dispatcher, a printed line whose first word is not the value, a background session that derives `cli`, and a question sent to the chat in a turn the owner typed into the terminal.

## 2. `/session-mode` (red first)

- [ ] Write the failing tests first: `tests/test_hooks.py` (SessionMode: no argument, each of the three words, an unknown word, `cli` refused for a live background session, an unnamed session, the bridge not set up — each asserts the line, the label file and that the hook refuses the prompt).
- [ ] `hooks.session_mode` on `UserPromptSubmit` for a prompt starting `/session-mode` or `/ai-most:session-mode`; `commands/session-mode.md`; the `hooks/hooks.json` entry.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k SessionMode -v` — the check must catch: a prompt that reaches the model, a mode written for a session without a name, and `cli` written for a live background session.

## 3. The old mode files, docs and the gates

- [ ] `aimost setup --check`: the list of design D3, removing nothing.
- [ ] README: `/session-mode` next to the `/inbox` command.
- [ ] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k Setup -k test_openspec_shape -k test_prose_lines -k test_glossary -v` — the check must catch: a check that changes a mode file, and a requirement without its `Test:` line.
