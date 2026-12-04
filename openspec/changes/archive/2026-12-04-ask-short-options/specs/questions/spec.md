## ADDED Requirements

### Requirement: A button is a short label, the meaning stands in the post text
An option of a `--ask` question, from the command line or from a `.json` spec, SHALL be at most 40 characters, counted as characters and not bytes, after its ends are trimmed.
A question with a longer option MUST NOT be sent (exit code 4, nothing is posted), the same code as for a question over 300 characters.
The message SHALL name the offending option by its number and the beginning of its text, say the limit, say that the details of the options belong in the post text above the buttons and that the button carries a short label or the option's number, and show the good shape: a numbered list of the options in the post text, the buttons "1", "2", "3", the label "(Recommended)" on the recommended option in the list and `--rec N` for its button.
There SHALL be no exception and no override: `--plain` does not apply to a question, and a text post without `--ask` has no options and is not checked.
The buttons the bridge adds itself and the star on the recommended one are outside the limit.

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
