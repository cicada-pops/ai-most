## MODIFIED Requirements

### Requirement: The edge records presses next to the server
The *[edge](../../../../../docs/glossary.md#edge)* SHALL record a choice in the properties of the question or confirmation *[card](../../../../../docs/glossary.md#card)* (`props.aimost_answers`), for display, and SHALL also keep a record of the press, carrying the pressed *card*, the answer, the pressing user's id taken from the chat server's callback, the hash of the *card*'s text, the *[bot](../../../../../docs/glossary.md#bot)* that requested the *card* (`requester`, read from the *card*'s `aimost_card`) and, for a confirmation, the command block the *[owner](../../../../../docs/glossary.md#owner)* saw verbatim and its `merges` line, all read from the server at press time and never from the button's context.
The record SHALL be a post of the *[edge account](../../../../../docs/glossary.md#edge-account)* in the *card*'s thread, and, when the *edge*'s setting `EDGE_PRESS_POSTS` is `off`, an entry of the *card*'s own list `aimost_presses`, written in the same call that displays the choice, with no post; a press on a *bot*'s post (the pin's buttons) SHALL always be recorded by a post.
An entry in a *card* SHALL carry the same fields as a record post, its id `<card post id>:<n>` (`n` counted from 1 in the list) and its time from the *edge*'s clock.
A press on a confirmation or question *card* MUST be recorded only when the *card*'s author is the *edge account* itself and the *card*'s `edit_at` is the one the *edge*'s own last write left; a press on a *card* a *bot* drew, or on a *card* someone else edited, MUST NOT be recorded.
The *edge* SHALL write every change to its own *card*, including the choice it displays, through the posts API and keep the `edit_at` that call returns.
It SHALL take the addressees from the *card* and MUST NOT record a press by a non-addressee.
Every property a press writes (`aimost_answers`, `aimost_confirm`, `aimost_waiting_drop`, `aimost_waiting_snooze`, `aimost_discuss`) SHALL be display and a pointer, and the same record SHALL stand behind each.
Whether an answer counts SHALL be decided by the *owner*'s *[bridge](../../../../../docs/glossary.md#bridge)*, from the *edge*'s record and never from the properties of the post.

#### Scenario: an addressee presses
- **WHEN** an addressee of a question presses a button of the *edge*'s *card*
- **THEN** the *card* shows the choice, the *edge*'s record is in the thread, and the *bridge* puts an `answer` into the asking session's inbox
Test: `test_edge.Addressees`, `test_edge_it.RealEdge.test_a_person_presses_a_button` (oracle `chat-ask-to.test.sh`, `chat-confirm-confirmers.test.sh`); `tests/test_edge.py` (PressRecords); NEW (`tests/test_edge_it.py`, the card through `/agent card`)

#### Scenario: a press on a card a bot drew
- **WHEN** a role's *bot* posts a confirmation *card* of its own with "✅ Confirm" and "❌ Cancel", and the *owner* presses one of them
- **THEN** the *edge* records nothing and answers the presser that the *card* is not the *edge*'s
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_press_on_a_bot_drawn_card_is_not_recorded)

#### Scenario: a card edited after the edge's last write
- **WHEN** the *edge*'s *card* has an `edit_at` later than the one the *edge* wrote last, and the *owner* presses
- **THEN** the *edge* records nothing
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_card_edited_by_another_is_not_pressed)

#### Scenario: the posts are switched off
- **WHEN** `EDGE_PRESS_POSTS` is `off` and an addressee presses option 1 of a question *card*
- **THEN** the *card* shows the choice and carries one entry in `aimost_presses` naming the presser's user id, no post appears in the thread, and the *bridge* puts an `answer` into the asking session's inbox
Test: NEW `tests/test_edge.py` (PressRecords.test_a_record_in_the_card_when_posts_are_off), `tests/test_edge_it.py` (RealEdge.test_a_press_without_a_record_post)

#### Scenario: the pin's press keeps its post
- **WHEN** `EDGE_PRESS_POSTS` is `off` and the *owner* presses "drop" on the pin "Waiting for you"
- **THEN** the *edge* posts a record in the pin's thread as before
Test: NEW `tests/test_edge.py` (PressRecords.test_a_pin_press_is_posted_with_posts_off)
