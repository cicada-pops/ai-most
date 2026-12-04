# A button carries a short label, the meaning of an option stands in the post text

## Why

Agents put whole sentences into the options of `aimost post --ask`, for example "Yes (Recommended): I will do A, then B, because …".
The chat shows a button as one short line: a long label is cut off, wraps badly on a phone and cannot be read as a choice.
The person then decides on half a sentence, or presses blind.
The meaning of each option has to stand in the post text above the buttons, where it is rendered as text, and the button has to be a label or a number the person can match to it.
The form checks of a question already refuse a question that is too long or has line breaks (exit code 4), so the options are the one part of the form still left to the author's taste.

## What changes

- A new requirement in the `questions` spec: an option of a question is at most 40 characters, counted as characters and not bytes, after trimming its ends.
  A longer option refuses the question with exit code 4, nothing is posted, and the message names the option and the limit and says where the details go and what the button carries.
- The check sits in the same place as the question-form check and has the same exit code, so it covers the command line (`--ask "<question>" "<option>"…`) and a `.json` spec alike.
- The message shows the good shape: the post text lists the options as a numbered list, the buttons are "1", "2", "3", and the recommended option carries "(Recommended)" in the list; `--rec N` marks its button.
- The hint of the ask-guard hook, which relays a blocking question of a session into chat, is rewritten to show that shape instead of "<option (recommended)>".
- No exceptions: `--plain` is not an escape, because a plain post has no options and `--ask` has no plain mode.

## Impact

- Affected specs: `questions` (one requirement added).
- Affected code: `src/aimost/questions.py` (the limit and the check beside `TITLE_MAX` in `check`), `src/aimost/hooks.py` (the hint text of the ask-guard), `src/aimost/cli_post.py` (the module help names the rule), `tests/test_questions.py`, `tests/test_post.py`, `tests/test_hooks.py`.
- Callers: the internal questions of the bridge are all far under the limit and keep working (`design.md`, D4); only the callers that build questions from free text can be refused, and that is the point.
- Deployment: none beyond the release; an open question already posted is not re-checked.
- Out of scope: the "✍️ own answer" and "💬 discuss in DM" buttons, which the bridge adds itself, and a question's title and context, whose rules do not change.
