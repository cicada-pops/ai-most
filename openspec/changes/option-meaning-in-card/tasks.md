# Tasks — the meaning of numbered options stands in the card itself

## 1. Red tests first
- [ ] `tests/test_questions.py` (OptionMeaning): bare labels ("1", "2)", "A.")
  without a line starting with each in context or the item's text are refused with code 4 and a `.json` example; the list in `context` or in the item's text passes; word options are not checked; the 40-character hint no longer says "separate post".
- [ ] `tests/test_post.py` (EdgeAsks): `--ask "Q" "1" "2" "3"` posts nothing, exit code 4.
- Verify: the new cases fail on the current code.

## 2. The check
- [ ] `questions.check`: the bare-label rule per item; the message with the `.json` shape; `_check_options` hint points to `context`.
- [ ] The ask-guard hint in `hooks.py`, if it sends the list to a separate post.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green.

## 3. Documents
- [x] none: no document describes the shape of a question's options; the author meets the rule in the refusal's message and in `aimost post --help`.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape` — green.
