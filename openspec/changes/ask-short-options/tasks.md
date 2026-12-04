# Tasks — a short label on the button

## 1. The check (red first)

- [x] Write the failing tests first: `tests/test_questions.py` (OptionLength: 200 characters refused with the message, 25 passes, exactly 40 passes, 41 refused, Cyrillic and emoji counted as characters, a leading number or label passes, the message names the option number and the limit, a `.json` spec is checked too, several options over the limit are counted), `tests/test_post.py` (Asks: a long option on the command line exits 4 and posts nothing; a `--plain` text post is untouched; the sink path refuses a long option).
- [x] Add `OPTION_MAX = 40` beside `TITLE_MAX` in `src/aimost/questions.py` and the check in `check`, after the options-count check, as `AskError` code 4 with the message of `design.md` D3; the option is trimmed before it is counted and an option that is not a string is read as `str(option)`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_questions tests.test_post -v` — the check must catch: an option of 200 characters reaching a post, a limit counted in bytes (a Cyrillic label of 30 letters refused), an off-by-one at 40 or 41, a `.json` spec that skips the check, and a message that does not say the details belong in the post text.

## 2. The callers and the hint

- [ ] Write the failing test first: `tests/test_hooks.py` (the ask-guard hint shows the numbered list and number buttons and no longer shows `"<option (recommended)>"`).
- [ ] Rewrite the hint in `src/aimost/hooks.py` and the usage in the module help of `src/aimost/cli_post.py`.
- [ ] Run the questions the bridge makes itself: the existing tests of `prefixsuggest` and `link` stay green with no change.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_hooks tests.test_questions tests.test_link -v` — the check must catch: a hint that still teaches a long option, and an internal question refused by the new limit.

## 3. The spec gates

- [ ] The delta applied to `openspec/specs/questions/spec.md` when the change is archived; no new glossary term.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` and the full suite `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — the check must catch: a requirement without its `Test:` line, and a line that breaks mid-clause.
