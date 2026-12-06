# Tasks — confirm-binds-command

## 1. The guard compares the command, red first

- [x] Tests first: `tests/test_hooks.py` (ConfirmGuard) — the listed command goes through once; another dangerous command under the same id is refused and the confirmation stays unused; the listed command with `&& <anything>` appended is refused; extra spaces still match; a confirmation without `commands` refuses a non-merge dangerous command; a merge under `merges` goes through as before; three listed commands each go through once in any order, a repeat is refused, and the confirmation is spent after the last.
- [x] `confirm_guard` compares the command after the prefix with the record's `commands`; `confirm.spend` takes the matched command and marks it run, the record used when every listed command has run.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k ConfirmGuard -v` — the check must catch: a different command passing under a confirmation, a chain passing under its first part, and a refused command spending the confirmation.

## 2. The card, docs and the gates

- [x] Tests first: `tests/test_confirm.py` — the card of a confirmation with `commands` shows each command; the edge keeps that text on a press.
- [x] `render_confirm_spec` shows the commands; `docs/authority.md` drops the gap and says what a confirmation covers.
- [x] Full suite and the spec gates green.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — the check must catch: a card without its commands.
