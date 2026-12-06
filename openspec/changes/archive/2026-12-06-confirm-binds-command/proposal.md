# A confirmation covers only the commands it names and shows: `confirm-binds-command`

## Why

The owner presses "yes" on a card that describes one action, and the session gets a confirmation id.
Today that id lets through any dangerous command for 15 minutes, not only the one the card was about: the guard checks the role, the id and the time, and compares the command only for merges.
The `commands` field of a confirmation is kept but never compared and never shown, so the owner cannot see what will run, and the bridge does not hold the session to it.
`docs/authority.md` lists this among the known gaps.

## What changes

- A confirmation shows its `commands` on the card, so the owner sees what exactly will run before pressing.
- A dangerous command that is not a merge goes through only when its text after the `AIMOST_CONFIRM=<id>` prefix is one of the confirmation's `commands`, compared as a whole after collapsing runs of whitespace; a chain that adds anything to a listed command does not match.
  A command that does not match is refused and the confirmation is not spent, as a merge outside `merges` is today.
- A confirmation with several commands covers each of them once, in any order, within its 15 minutes, and is spent when the last one has run: an action of four steps, such as back up a config, change it, reload, read it back, is one "yes", not four.
- A merge stays covered by `merges` as today.
- `docs/authority.md` drops the gap from its list.

## Impact

- Affected spec: `authority` (the requirement "A confirmation describes the action" modified).
- Affected code: `src/aimost/hooks.py` (`confirm_guard`), `src/aimost/confirm.py` (the card shows the commands), `docs/authority.md`.
- Affected tests: `tests/test_hooks.py` (ConfirmGuard), `tests/test_confirm.py`.
- Out of scope: the forgery of the owner's press by a session holding its bot's token — that is `owner-word-forgery`; this change holds an honest session to the action the owner saw.
