# Tasks — session-mode

## 1. No automatic labels (red first)

- [ ] Write the failing tests first: `tests/test_inbox.py` (SessionMode: a background fact derives `chat` with the source `background` and writes no file; the label still wins), `tests/test_dispatch.py` (Wake: a `role_session` row writes no label), `tests/test_hooks.py` (InboxHook: a first event with `CLAUDE_CODE_SESSION_ATTENDED=0` writes no label; AskGuard: an unlabelled background session asks in the terminal when the owner typed this turn).
- [ ] `inbox.mode_of(role, background=False)`; `hooks.inbox_hook` and `dispatch` pass the fact instead of calling `set_mode(..., if_unset=True)`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k SessionMode -k Wake -k InboxHook -k AskGuard -v` — the check must catch: any label file written by a hook or the dispatcher, a background session that derives `cli`, and a question sent to the chat in a turn the owner typed into the terminal.

## 2. `/session-mode` (red first)

- [ ] Write the failing tests first: `tests/test_hooks.py` (SessionMode: no argument, each of the three words, an unknown word, `cli` refused for a live background session, an unnamed session, the bridge not set up — each asserts the line, the label file and that the hook refuses the prompt).
- [ ] `hooks.session_mode` on `UserPromptSubmit` for a prompt starting `/session-mode` or `/ai-most:session-mode`; `commands/session-mode.md`; the `hooks/hooks.json` entry.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k SessionMode -v` — the check must catch: a prompt that reaches the model, a label written for a session without a name, and a `cli` label on a live background session.

## 3. The old labels, docs and the gates

- [ ] `aimost setup --check`: the line of design Q1 as the owner answers it.
- [ ] README: `/session-mode` next to `/inbox`; the note to the session-layer plugin about `/session-config mode`.
- [ ] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k Setup -k test_openspec_shape -k test_prose_lines -k test_glossary -v` — the check must catch: a check that removes a label, and a requirement without its `Test:` line.
