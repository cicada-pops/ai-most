## MODIFIED Requirements

### Requirement: A button is a short label, the meaning stands in the post text
An option of a `--ask` question, from the command line or from a `.json` spec, SHALL be at most 40 characters, counted as characters and not bytes, after its ends are trimmed.
A question with a longer option MUST NOT be sent (exit code 4, nothing is posted), the same code as for a question over 300 characters.
The message SHALL name the offending option by its number and the beginning of its text, say the limit, say that the details of the options belong in the post text above the buttons and that the button carries a short label or the option's number, and show the good shape: a numbered list of the options in the post text, the buttons "1", "2", "3", the label "(Recommended)" on the recommended option in the list and `--rec N` for its button.
There SHALL be no exception and no override: `--plain` does not apply to a question, and a text post without `--ask` has no options and is not checked.
The buttons the *[bridge](../../../../../docs/glossary.md#bridge)* adds itself and the star on the recommended one are outside the limit.
An option that is a bare label — a number or a single letter, optionally followed by "."
or ")" — SHALL have its meaning on the *[card](../../../../../docs/glossary.md#card)* itself: the question's context or the item's text SHALL hold a line that starts with that label (for example "1. Merge as it is (Recommended) — …").
A question with a bare label whose meaning is not on the *card* MUST NOT be sent (exit code 4, nothing is posted); the message SHALL say that the meaning of a numbered button belongs in the *card* and show a `.json` spec with the numbered list in `context`, and on the command line, which has no field for the list, it SHALL say to use that spec.
The good shape the messages show SHALL put the numbered list into `context` of a `.json` spec, never into a separate post.

#### Scenario: a sentence with consequences as an option
- **WHEN** an option of 200 characters ("Yes (Recommended): I will do A, then B, because …") is passed to `--ask`
- **THEN** exit code 4, nothing is posted, the message names the option and the limit of 40 and says the details belong in the post text above the buttons
Test: `tests/test_questions.py` (OptionLength.test_a_long_option_is_refused_with_the_message), `tests/test_post.py` (Asks.test_a_long_option_posts_nothing)

#### Scenario: a short label passes
- **WHEN** an option of 25 characters is passed
- **THEN** the question is posted with that button
Test: `tests/test_questions.py` (OptionLength.test_a_short_option_passes)

#### Scenario: exactly the limit and one over
- **WHEN** an option has exactly 40 characters, and then another has 41
- **THEN** the first passes and the second is refused
Test: `tests/test_questions.py` (OptionLength.test_the_limit_is_inclusive)

#### Scenario: characters, not bytes
- **WHEN** an option is 40 Cyrillic letters (80 bytes), or 40 emoji of one code point each, and another is 41 Cyrillic letters
- **THEN** the first two pass and the third is refused
Test: `tests/test_questions.py` (OptionLength.test_characters_not_bytes)

#### Scenario: a number or a numbered label
- **WHEN** the options are "1", "2", "3", or "1. Deploy now (Recommended)", "2. Wait"
- **THEN** they pass, and `--rec 1` puts the star on the first button
Test: `tests/test_questions.py` (OptionLength.test_numbers_and_numbered_labels_pass)

#### Scenario: a .json spec is checked as well
- **WHEN** a `.json` spec has a part with an option of 200 characters
- **THEN** the same refusal, exit code 4
Test: `tests/test_questions.py` (OptionLength.test_a_json_spec_is_checked)

#### Scenario: a plain text post is untouched
- **WHEN** a post without `--ask` is sent with `--plain`, with a line of 200 characters in it
- **THEN** the option rule is not involved and the post goes out
Test: `tests/test_post.py` (Asks.test_a_plain_post_has_no_option_rule)

#### Scenario: the refusal names the option and the limit
- **WHEN** the second of three options is over the limit
- **THEN** the message says "option 2", shows its beginning cut with an ellipsis and says "at most 40"
Test: `tests/test_questions.py` (OptionLength.test_the_message_names_the_option_and_the_limit)

#### Scenario: numbered buttons without their meaning on the card
- **WHEN** a session runs `aimost post --ask "What do we do with repo!58?"
  "1" "2" "3" --rec 1`
- **THEN** exit code 4, nothing is posted, and the message shows a `.json` spec with "1. …", "2. …", "3. …" in `context`
Test: `tests/test_questions.py` (OptionMeaning.test_bare_labels_without_meaning_are_refused), `tests/test_post.py` (EdgeAsks.test_numbered_buttons_without_meaning_post_nothing)

#### Scenario: numbered buttons with the list in the card
- **WHEN** a `.json` spec has `context` "1. Merge as it is (Recommended)\n2. Ask for changes\n3. Close" and the options "1", "2", "3"
- **THEN** the question is posted, the list stands above the buttons
Test: `tests/test_questions.py` (OptionMeaning.test_the_list_in_context_or_text_passes)

#### Scenario: word options need no list
- **WHEN** a question has the options "Merge" and "Wait" and no context
- **THEN** the question is posted
Test: `tests/test_questions.py` (OptionMeaning.test_word_options_are_not_checked)
