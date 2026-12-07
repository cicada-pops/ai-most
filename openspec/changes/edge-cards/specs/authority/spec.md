## MODIFIED Requirements

### Requirement: A confirmation mark names its attested record
A confirmation mark SHALL carry the id of the attested record that granted it and the id of the *[card](../../../../../docs/glossary.md#card)* it was pressed on, and spending the mark SHALL check both against the chat server: the record's author is the *[edge account](../../../../../docs/glossary.md#edge-account)*, the *card*'s author is the *edge account* and its `requester` is the role's *[bot](../../../../../docs/glossary.md#bot)*, the record names that *card*, the pressing user is allowed, the confirmation id matches, the record is at most 15 minutes old, and the command has not already run under it according to a per-command ledger in the *[bridge](../../../../../docs/glossary.md#bridge)*'s state, keyed by the record id and the command, that a reset of the marks file does not undo.
The actions it covers SHALL be those of the record, which carries the command block the *[owner](../../../../../docs/glossary.md#owner)* saw verbatim and the `merges` line, copied by the *[edge](../../../../../docs/glossary.md#edge)* from the *card* it read on the server at press time; the file's `commands` and `merges` MUST equal them.
A mark whose confirmation has an earlier "no" record MUST be refused for good, and the commands the *owner* saw are a list with one entry per command, so a command of two lines is not two commands.
A record on a *card* a *bot* drew MUST NOT count, whatever it says.
A mark without a record, with a record that does not check, or while the server cannot be reached MUST be refused; with the server unreachable the refusal comes after about 5 seconds and says "chat unreachable, retry later".
A `done` mark on an answer, written by a plugin on the server, SHALL count only after the *bridge* asks that plugin over the server whether it recorded the answer; "no", an error or no reply does not count, and neither does a reply that names a question (`q`, the plugin's own id of it, such as `<plan>/Q-<n>`) other than the `ref` the *[bridge](../../../../../docs/glossary.md#bridge)* holds for that question in its registry; a reply without `q` is taken as before.

#### Scenario: a bot writes a done mark
- **WHEN** a session writes a `done` mark on an answer, and the plugin it names did not record that answer
- **THEN** the answer does not count and no `answer` event reaches the inbox
Test: `tests/test_waiting.py` (Attested.test_a_done_mark_the_plugin_does_not_know_does_not_count, Attested.test_a_done_mark_counts_when_the_plugin_confirms)

#### Scenario: a plugin answers for another question
- **WHEN** a session writes a `done` mark on an answer, and the plugin replies that it recorded an answer for a question other than the one the registry holds for this post
- **THEN** the answer does not count and no `answer` event reaches the inbox
Test: `tests/test_waiting.py` (EdgeCard.test_a_plugin_reply_for_another_question_does_not_count, EdgeCard.test_a_plugin_reply_for_this_question_counts, EdgeCard.test_a_plugin_reply_without_q_still_counts)

#### Scenario: a spent confirmation set back to unused
- **WHEN** a confirmation was spent and the session rewrites its marks file with `used: false`
- **THEN** the spend is refused for every command the ledger lists as run
Test: `tests/test_confirm.py` (SpendChecksTheServer.test_a_spent_record_stays_spent_when_the_marks_file_is_reset)

#### Scenario: a hand-written mark
- **WHEN** a session writes `<state>/marks/<role>/<id>.json` by hand and runs a command under that id
- **THEN** the spend is refused and the mark is not used up
Test: `tests/test_confirm.py` (SpendChecksTheServer), `tests/test_hooks.py` (ConfirmGuard.test_a_hand_written_mark_does_not_pass)

#### Scenario: a record on a card the bot drew
- **WHEN** a mark names a record of the *edge account* whose *card* was posted by the role's *bot*
- **THEN** the spend is refused and the mark is not used up
Test: NEW — `tests/test_confirm.py` (EdgeCard.test_a_record_on_a_bot_drawn_card_is_not_spent)

## ADDED Requirements

### Requirement: A confirmation is asked through the edge's card
`aimost confirm` SHALL ask the *edge* for the confirmation *card* (*edge* spec, "The *edge* publishes a *card* on its *bot*'s request") and SHALL take the *card* as its own only when the *card*'s author is the *edge account*, its `request` is the request post the *bot* wrote and its `requester` is the role's *bot*; it SHALL then delete its request post and wait for the *edge*'s record of a press on that *card*.
With the *edge* not answering, or answering without a *card*, the confirmation MUST be refused with exit code 3 and "the *edge* did not answer — nothing to press; retry later", and nothing MUST be left for the *owner* to press.
An expired confirmation SHALL be closed by a request of kind `close`.

#### Scenario: the owner confirms on the edge's card
- **WHEN** a role asks a confirmation, and the *owner* presses "✅ Confirm" on the *edge*'s *card*
- **THEN** the mark is saved with the record and the *card*, and `spend` lets the listed command through once
Test: NEW — `tests/test_confirm.py` (EdgeCard.test_a_press_on_the_edge_card_confirms), `tests/test_edge_it.py` (ConfirmThroughEdge.test_owner_confirms)

#### Scenario: the edge is down
- **WHEN** a role asks a confirmation, and the command `/agent card` fails
- **THEN** exit code 3, the request post is deleted, and no *card* is in the thread
Test: NEW — `tests/test_confirm.py` (EdgeCard.test_the_edge_down_refuses)
