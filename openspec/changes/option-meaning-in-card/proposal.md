# The meaning of numbered options stands in the card itself

## Why

A question asked as `aimost post --ask "<question>" "1" "2" "3"` shows buttons that carry only numbers.
The rule for short buttons told the author to post the numbered list of the options as a separate post in the thread first, because the command line has no field for it.
The *[owner](../../../docs/glossary.md#owner)* then sees a *[card](../../../docs/glossary.md#card)* with "1", "2", "3" and has to find the list somewhere above it, and on 07.12 did not: the meaning of the buttons was not on the *card*.
A button that is only a number is a reference, and a reference must point to something on the same *card*.

## What changes

- A question whose option is a bare label — a number or a single letter, with an optional "."
  or ")" — MUST carry, on the *card* itself, the meaning of each such option: a line of the question's context or of the item's text that starts with that label.
  Otherwise the question is refused with exit code 4 and nothing is posted.
- The message shows the good shape as a `.json` spec with the numbered list in `context`, ready to fill in; on the command line, where there is no field for the list, it says to use the `.json` spec.
- The hint of the 40-character rule stops sending the list to a separate post: the list goes into `context` of a `.json` spec.
- Options that are words ("Merge", "Wait", "Yes") are not checked: they carry their meaning themselves.

## Impact

- Affected specs: `questions` (the requirement "A button is a short label, the meaning stands in the post text" is modified).
- Affected code: `src/aimost/questions.py` (`check`, the hint of `_check_options`), `src/aimost/hooks.py` (the ask-guard hint, if it shows the separate post), `tests/test_questions.py`, `tests/test_post.py`.
- Callers: the questions the *[bridge](../../../docs/glossary.md#bridge)* asks itself use words, not numbers, and keep working; a session that asks with numbered buttons on the command line is refused until it uses a `.json` spec with the list.
- Deployment: none beyond the release; an open question already posted is not re-checked.
