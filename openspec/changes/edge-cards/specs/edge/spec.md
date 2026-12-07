## MODIFIED Requirements

### Requirement: The edge records presses next to the server
The *[edge](../../../../../docs/glossary.md#edge)* SHALL record a choice in the properties of the question or confirmation *card* (`props.aimost_answers`), for display, and SHALL also post a record of the press as the *[edge account](../../../../../docs/glossary.md#edge-account)* in the *card*'s thread, carrying the pressed *card*, the answer, the pressing user's id taken from the chat server's callback, the hash of the *card*'s text, the *[bot](../../../../../docs/glossary.md#bot)* that requested the *card* (`requester`, read from the *card*'s `aimost_card`) and, for a confirmation, the command block the *[owner](../../../../../docs/glossary.md#owner)* saw verbatim and its `merges` line, all read from the server at press time and never from the button's context.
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

## ADDED Requirements

### Requirement: The edge publishes a card on its bot's request
A *[card](../../../../../docs/glossary.md#card)* — a confirmation or a question with buttons — SHALL be published by the *edge account*, never by a role's *bot*.
A *bot* SHALL ask for it with a request post (`aimost_card_request`, kind `confirm`, `ask`, `close` or `redraw`) and the command `/agent card <request post id>` called with the same *bot* in the request's channel.
The *edge* SHALL serve the request only when the callback's caller is a *bot*, the request post's author is that caller, the post is in the channel of the call, not deleted, at most 60 seconds old by the server's time and not served before, and its content passes the *bridge*'s own checks (`confirm_spec.check`, `questions.check`); the addressees MUST be people, not *bots*.
For `confirm` and `ask` it SHALL draw the *card* with its own template and its own buttons, signed with a key only the *edge* holds (never `EDGE_SECRET`), publish it as the *edge account* in the request's channel and thread read from the server, with a first line that names the *bot* that asks, with `aimost_card` = {kind, id or q, requester, request, agent, nonce, at}, and answer `card <post id>`.
For `close` and `redraw` it SHALL act only on its own *card* whose `requester` is the caller, and write the *card* itself.
A refused request SHALL get an answer naming the reason and no *card*.

#### Scenario: a role asks for a confirmation card
- **WHEN** a role's *bot* posts a request of kind `confirm` and calls `/agent card <its id>`
- **THEN** a *card* by the *edge account* appears in the same thread with "✅ Confirm" and "❌ Cancel", its first line names that *bot*, its `requester` is that *bot*, and the *bot* gets `card <post id>` in the command's answer
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_bot_request_becomes_an_edge_card), `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_a_bot_asks_and_the_edge_publishes)

#### Scenario: a bot asks with another bot's request
- **WHEN** *bot* A calls `/agent card` with the id of a request post that *bot* B wrote
- **THEN** refused, no *card*
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_request_of_another_author_is_refused)

#### Scenario: a request served twice, or too old
- **WHEN** the same request id is sent a second time, or a request post is 2 minutes old
- **THEN** refused, no second *card*
Test: NEW — `tests/test_edge.py` (EdgeCards.test_a_request_is_served_once_and_fresh)

#### Scenario: an honest "Cancel"
- **WHEN** the *owner* presses "❌ Cancel" on the *edge*'s confirmation *card*
- **THEN** the *edge*'s record says `no`, whatever the role put into its request
Test: NEW — `tests/test_edge.py` (EdgeCards.test_cancel_is_no), `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_cancel_is_no)

### Requirement: No role's bot can change a card
No role's *bot* SHALL hold the permission to edit or delete another account's post (`edit_others_posts`, `delete_others_posts`) on the server, in a team, or in a channel where its *cards* go.
`aimost setup --check` SHALL read, for every *bot* of the connection, its system roles, its team roles and the roles of its channel memberships, resolved to permissions by the server, and SHALL fail naming the *bot* and the permission when either is held.

#### Scenario: the default server
- **WHEN** a role's *bot* of the default role tries to patch, update or delete the *edge*'s *card* in a channel it is a member of, in a channel it created, and in its direct message with the *owner*
- **THEN** each call is refused by the server (403), and `aimost setup --check` passes
Test: NEW — `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_a_bot_cannot_change_an_edge_card), `tests/test_setup.py` (CardRights.test_default_roles_pass)

#### Scenario: a bot made team administrator
- **WHEN** a role's *bot* has the team administrator role
- **THEN** `aimost setup --check` fails naming the *bot* and `edit_others_posts`
Test: NEW — `tests/test_setup.py` (CardRights.test_a_bot_that_may_edit_others_posts_fails)

### Requirement: The "❓" button asks about a card
When the request asks for it, the *edge* SHALL add a button labelled only "❓" to a confirmation *card* or a question *card*; the *bridge* SHALL ask for it when its connection sets `ASK_BUTTON=on`, and not otherwise; pressing it SHALL open a dialog, and its submission SHALL be posted as an *edge* record of kind `question` with the text, in the *card*'s thread.
Only those who may press the *card*'s other buttons MAY press it.
The *bridge* SHALL put a `question` event with the text, the *card* and the thread into the asking session's inbox, with the presser's weight; a `question` record MUST NOT count as an answer or a confirmation, and the *card* SHALL stay open with its timers unchanged.
The button is off unless the setting turns it on.

#### Scenario: the setting is off
- **WHEN** a connection has no `ASK_BUTTON` setting, and its role asks a question
- **THEN** the *edge*'s *card* has no "❓" button
Test: NEW — `tests/test_post.py` (EdgeAsks.test_the_question_button_follows_the_setting)

#### Scenario: the owner asks before confirming
- **WHEN** a connection sets `ASK_BUTTON=on`, and the *owner* presses "❓" on its confirmation *card* and writes "which hosts?"
- **THEN** the session gets a `question` event with that text, the *card* still has its buttons, and its 15 minutes run as before
Test: NEW — `tests/test_edge.py` (EdgeCards.test_the_question_button_records_a_question), `tests/test_waiting.py` (QuestionButton.test_a_question_is_not_an_answer)
