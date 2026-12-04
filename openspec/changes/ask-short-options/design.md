# Design: a short label on the button

## Decisions

### D1. The check lives in `questions.check`, beside the question-form check

A question's title is already refused there when it is over 300 characters or has a line break, with `AskError` code 4 and a message that says where the context goes.
`check` runs for the command line form, for a `.json` spec (`from_args`) and again in `Post.ask`, so one more rule there reaches every way a question is made, including the internal callers that pass a spec directly.
It is not a text check of the pipeline in `textcheck.py`: those run on a post's text, and an option is not text of a post.
The exit code is 4, the same as the other form refusals of a question, and `cli_post` already prints an `AskError` as `aimost post: <message>`.

The rule has no `--plain` escape.
`--plain` exists to skip the checks of a text post (a quote, a log); `--ask` builds buttons and the question title check does not read it either.
A plain post carries no options, so it is untouched, and a question with a long option cannot be made plain to get through.

### D2. The limit is 40 characters, a constant, no override

An option is the label of a button.
A phone shows about 25 to 30 characters of a button before cutting it; a desktop card, a few more.
Forty lets a short phrase through ("Rename, keep the old names", "Yes, deploy to the test host") and refuses a sentence with a reason.
The label of the recommended option in the same line, "Yes (Recommended)", is 17.

The existing form limits (`TITLE_MAX` in `questions.py`, the layout limits in `markup.py`) are plain constants and none has an environment override, so the new one follows them: `OPTION_MAX = 40`, no `AIMOST_ASK_OPTION_MAX`.
An override would let an agent set it to 400 in its own environment, which is the exception the maintainer asked not to have, and the limit is about what a reader sees, not about a machine.
If 40 proves wrong it is changed in one line, with the spec.

Counting is Python's `len` on the option after `str.strip()`: characters (code points), not bytes, so a Cyrillic label of 40 letters (80 bytes) passes and one of 41 is refused, and 40 single-code-point emoji pass.
A joined emoji sequence counts as its code points; that is stricter, not looser, and a label that long is not a label.
Trimming only ignores accidental spaces; it does not allow padding, since the limit applies to what remains.

### D3. The message reads as an instruction to an agent

The message names the option by its number in the list and shows its beginning, so the author sees which one:

```
aimost post: --ask: option 2 is 200 characters ("Yes (Recommended): I will do A, then B, becau…"); a button label is at most 40.
The details of each option belong in the post text above the buttons, and the button carries a short label or the option's number.
Good shape: the post text lists the options as a numbered list ("1. <what and why> (Recommended)", "2. …"), the buttons are "1", "2", "3", and --rec 1 marks the recommended one.
In a .json spec the list goes into "context"; on the command line, post the list as a separate post in the thread first.
```

Only the first offending option is named, with how many others are over the limit when there are more ("and 2 more").
The beginning shown is cut at 40 characters with an ellipsis, so a 3000-character option cannot flood the terminal.
The exit code is 4 and nothing is posted, as for the title.

### D4. Why a numbered list and number buttons is the recommended shape

A number button needs no reading: the person matches "2" to the second line of the text above, where a paragraph of consequences renders as text, can be long and can carry formatting.
The list and the buttons cannot drift apart: the order is the key.
A short label (e.g. "Deploy now") is allowed too, because it passes the limit and is sometimes clearer, but it must still stand for details in the text when there are any.
"(Recommended)" stands on the recommended option in the list, where it has room; `--rec N` puts the star on the button, so the recommendation is visible in both places.
When the buttons are numbers, `--rec 1` is the number form that `norm_rec` already accepts; an option whose text is exactly "1" is still addressed as the number 1, which is the same option, so nothing is ambiguous.

The place for the list matters.
On the command line a question has no context field: a title (one sentence, 300 characters) and options.
So the list goes into a post before the question, or the question is made with a `.json` spec whose `context` is the text above the buttons (the layout check of a question's context allows lists, and a numbered list counts as structure).
Whether the command line should get a context flag is Q4.

### D5. Existing callers

Call sites of `questions.check` or of a question spec, read on `main`:

| call site | options | effect |
| --- | --- | --- |
| `src/aimost/cli_post.py` through `questions.from_args` | the agent's own | the point of the change: long options are refused |
| `src/aimost/post.py` `Post.ask` (the spec path, `.json`) | the agent's own | same |
| `src/aimost/prefixsuggest.py`, the rename offer of the bridge | "✅ Rename", "❌ Not now" (8 and 9) | passes |
| `src/aimost/link.py`, the "still needed?" question of a stale launch | "yes, run it", "no, drop it" (11 and 11) | passes |
| `src/aimost/waiting.py` menu | its own buttons, not made through `check` | unchanged |
| the sink path (`Post.ask` with `--sink`) | the spec is checked before the sink's own buttons replace the options | long options are refused as well |
| `src/aimost/hooks.py` ask-guard hint | text only, `"<option (recommended)>"` | the hint is rewritten to the numbered form so it does not teach the refused shape |

No internal caller breaks.
The plugin's slash commands in `commands/` do not build questions.
Questions already open are stored in the post's props and are never re-checked; only a new question is.
The buttons the bridge adds itself ("✍️ own answer", "💬 discuss in DM") and the star are outside the limit.

### D6. What is not tested for in text

The check cannot tell whether the post text above really lists the options; it does not read the text.
It enforces the one thing that can be known without reading: the button is short.
A label that is short but empty of meaning ("yes", "no") is allowed; that is a matter of review, not of a refusal.

## Open questions for the owners

- Q1. Is 40 the right limit, or 30 (a phone) or 50 (a desktop)?
  This design takes 40 as the largest that a phone mostly shows whole and no more.
- Q2. May an option carry a trailing "(Recommended)" counted inside the limit (the design: yes, it counts, "Yes (Recommended)" is 17), or should the suffix be free so a 40-character label can also be recommended?
- Q3. Should the same limit apply to the questions the hooks relay from `AskUserQuestion` (the ask-guard turns a session's terminal question into an `--ask` hint; the agent then builds the options), or only to what `--ask` receives?
  The design: only `--ask` is checked, because the hook builds no options itself and the agent meets the rule at `--ask`.
- Q4. The command line has no context field, so the numbered list must go in a previous post or a `.json` spec.
  Should `--ask` get a flag for the text above the buttons (the design: not in this change, named so it can be a next one)?
- Q5. Should an environment override exist for an operator who runs the bridge for a team with a different chat client (the design: no, constants like every other form limit)?
