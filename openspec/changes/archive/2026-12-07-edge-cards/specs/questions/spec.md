## ADDED Requirements

### Requirement: A question card is published by the edge
`aimost post --ask` SHALL ask the *[edge](../../../../../docs/glossary.md#edge)* for the question *[card](../../../../../docs/glossary.md#card)* (*edge* spec, "The *edge* publishes a *card* on its *[bot](../../../../../docs/glossary.md#bot)*'s request") and SHALL record the *card*'s id, not a post of its *bot*, in the registry of questions.
An answer SHALL count only on the *edge*'s *card* whose `requester` is the asking *bot*; a press on a question *card* a *bot* drew MUST NOT reach the inbox.
The *edge* SHALL redraw its own *card* after each answered part; `--cancel`, the deadline of `--ttl` and the redraw of a question a sink's plugin answered SHALL go to the *edge* as requests of kind `close` or `redraw`.
The free-text dialog SHALL stay as it is, recorded by the *edge* on its *card*.

#### Scenario: a question of two parts
- **WHEN** a role asks a question of two parts, and the *[owner](../../../../../docs/glossary.md#owner)* answers the first with a button and the second in the dialog
- **THEN** the *edge*'s *card* shows both answers, and the session gets two `answer` events, the second with the retelling demand
Test: NEW — `tests/test_post.py` (EdgeAsks.test_a_question_goes_through_the_edge), `tests/test_waiting.py` (EdgeCard.test_two_parts_on_the_edge_card)

#### Scenario: a press on a question card a bot drew
- **WHEN** a session posts a question *card* with its own *bot* and the *owner* presses a button
- **THEN** no record, no `answer` event
Test: NEW — `tests/test_waiting.py` (EdgeCard.test_a_bot_drawn_question_is_not_answered)

#### Scenario: the session cancels its question
- **WHEN** the session runs `aimost post --cancel <ask-id> "<why>"`
- **THEN** the *edge* closes its *card* in place with "⏹ Question cancelled: <why>", and a later press does not reach the inbox
Test: NEW — `tests/test_post.py` (EdgeAsks.test_cancel_goes_through_the_edge)

#### Scenario: the edge does not answer
- **WHEN** a role asks a question, and the command `/agent card` fails
- **THEN** `aimost post --ask` exits with code 3, the request post is deleted, and no question is in the thread, neither as a *card* nor as text
Test: NEW — `tests/test_post.py` (EdgeAsks.test_the_edge_down_refuses_a_question)

### Requirement: The owner declines a question
Every question *card* SHALL carry a "🚫 Decline" button, whatever `ASK_BUTTON` says; those who may answer the question MAY press it, and a press by anyone else MUST NOT count.
The *edge* SHALL record the press as an `answer` record with `declined: true` and no option, and SHALL redraw its *card* closed, "🚫 declined — @<who>", without buttons; no reason is asked.
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL put one `answer` event marked `declined`, without an option, into the asking session's inbox, and SHALL take the question as closed: the registry, the "Waiting for you" pin and the reminder to cancel hanging questions treat it as closed, and a later press MUST NOT reach the inbox.
A confirmation *card* SHALL NOT carry it; its "❌ Cancel" is the *owner*'s no.

#### Scenario: the owner declines
- **WHEN** the *owner* presses "🚫 Decline" on a question *card* of two parts with one part answered
- **THEN** the *card* reads "🚫 declined — @*owner*" without buttons, the session gets one `answer` event marked `declined` with no option, and the question leaves "Waiting for you"
Test: NEW — `tests/test_edge.py` (EdgeCards.test_decline_closes_the_card), `tests/test_waiting.py` (EdgeCard.test_a_decline_closes_the_question)

#### Scenario: a non-addressee declines
- **WHEN** a *[person](../../../../../docs/glossary.md#person)* who is not an addressee presses "🚫 Decline"
- **THEN** the *edge* answers that the question is for its addressees, records nothing, and the question stays open
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_non_addressee_cannot_decline)
