# edge Specification

## Purpose
Mattermost buttons, dialogs and slash commands call a URL the chat server can reach, and the owner's machine is not reachable from the server.
So the endpoint — `aimost edge` — runs next to the chat server (a container in its compose).
It only records the choice in the properties of the post itself; what counts is decided by the owner's bridge, which sees the change over its outbound connection.

## Requirements

### Requirement: The edge records presses next to the server
The *[edge](../../../docs/glossary.md#edge)* SHALL record a choice in the properties of the question or confirmation *[card](../../../docs/glossary.md#card)* (`props.aimost_answers`), for display, and SHALL also keep a record of the press, carrying the pressed *card*, the answer, the pressing user's id taken from the chat server's callback, the hash of the *card*'s text, the *[bot](../../../docs/glossary.md#bot)* that requested the *card* (`requester`, read from the *card*'s `aimost_card`) and, for a confirmation, the command block the *[owner](../../../docs/glossary.md#owner)* saw verbatim and its `merges` line, all read from the server at press time and never from the button's context.
The record SHALL be a post of the *[edge account](../../../docs/glossary.md#edge-account)* in the *card*'s thread, and, when the *edge*'s setting `EDGE_PRESS_POSTS` is `off`, an entry of the *card*'s own list `aimost_presses`, written in the same call that displays the choice, with no post; a press on a *bot*'s post (the pin's buttons) SHALL always be recorded by a post.
An entry in a *card* SHALL carry the same fields as a record post, its id `<card post id>:<n>` (`n` counted from 1 in the list) and its time from the *edge*'s clock.
A press on a confirmation or question *card* MUST be recorded only when the *card*'s author is the *edge account* itself and the *card*'s `edit_at` is the one the *edge*'s own last write left; a press on a *card* a *bot* drew, or on a *card* someone else edited, MUST NOT be recorded.
The *edge* SHALL write every change to its own *card*, including the choice it displays, through the posts API and keep the `edit_at` that call returns.
It SHALL take the addressees from the *card* and MUST NOT record a press by a non-addressee.
Every property a press writes (`aimost_answers`, `aimost_confirm`, `aimost_waiting_drop`, `aimost_waiting_snooze`, `aimost_discuss`) SHALL be display and a pointer, and the same record SHALL stand behind each.
Whether an answer counts SHALL be decided by the *owner*'s *[bridge](../../../docs/glossary.md#bridge)*, from the *edge*'s record and never from the properties of the post.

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

### Requirement: Buttons are signed with the bot owner's key
Every button context SHALL carry the key of the bots' owner (`EDGE_SECRET`, identified by `EDGE_KEY_ID`).
Owner keys SHALL be derived by the edge from its master key, owner id and generation (`EDGE_MASTER`); the edge keeps a keys file with owner, generation and revocation, without secrets.
A key MUST be accepted only on posts of its owner's bots; a revoked key, a key of another owner and a broken keys file MUST make the edge refuse buttons with that key id.
Keys are issued and revoked with the `/bot-token key` slash command.

#### Scenario: a key used on another owner's bot
- **WHEN** a button on a post of owner B's bot carries owner A's key
- **THEN** refused, the post is unchanged
Test: `test_edge.OwnerKeys`, `test_edge.Dialog`, `test_edge_it.RealEdge.test_owner_key_signs_buttons` (oracle `chat-edge-keys.test.sh`, `chat-edge-dialog-state.test.sh`)

### Requirement: Slash command URLs are keyed
Each slash command SHALL be registered in Mattermost with the URL `/<command>?k=<hmac(EDGE_SLASH_SECRET, command)>`; the edge MUST answer 403 to a call with a wrong key — its port is visible to the chat server only, the key stops other callers.

#### Scenario: a call without the key
- **WHEN** a request reaches `/unfollow` without a valid `k`
- **THEN** 403, nothing changes
Test: `test_edge.Http`, `test_commands.Registry.test_registration_urls_are_keyed` (oracle `chat-unfollow.test.sh`)

### Requirement: The bridge notices a stale edge
The edge SHALL report its version; the bridge SHALL warn the owner once per version when the edge version differs from its own.
A changed edge MUST NOT be assumed live before it re-executes: the edge checks its package files between requests (`EDGE_RELOAD_S`) and re-executes in place on a change; code that does not compile is not run (one log line, the previous code keeps serving).

#### Scenario: the bridge was upgraded, the edge was not
- **WHEN** the bridge runs version N+1, and the edge reports N
- **THEN** the owner gets one direct message: the edge is stale, restart it
Edge side (`GET /version`, re-exec): `test_edge.Http`, `test_edge.Reload` (oracle `chat-edge-reload.test.sh`); the bridge warning — NEW, lands with the bridge.

### Requirement: One props prefix per chat server
The names ai-most leaves in the chat (post props, preference categories) SHALL be `<prefix>_<name>` with the prefix `aimost` unless set (`AIMOST_PROPS_PREFIX`, or `<config>/props-prefix` on the owner's machine), so that a server whose posts an earlier bridge version wrote under another prefix keeps working.
Behaviour MUST NOT depend on the prefix.
The edge SHALL report its prefix in `GET /version`; a bad prefix SHALL stop the process before it touches the chat.

#### Scenario: a team moving from the earlier bridge
- **WHEN** the bridge and the edge run with prefix `chat`
- **THEN** buttons of posts the earlier bridge wrote are answered, and every behaviour suite passes with `chat_*` names
Test: `tests/test_names.py`

### Requirement: The edge watches bridge heartbeats
The edge SHALL check the heartbeats of the bots once a minute and, for a stale one, set the status and answer posts as the status spec says; it SHALL keep the answered post ids in its data directory so that a post is answered once, and stop for a bot as soon as its heartbeat is fresh.
Without `EDGE_BOT_TOKEN` (admin) the watcher is off.

#### Scenario: one answer per post
- **WHEN** a bot is offline, and a colleague's post to it was answered at 18:45
- **THEN** at 18:46 and later the same post gets no second answer, also after an edge restart
NEW. Test: `tests/test_edge.py` (Offline)

### Requirement: The edge publishes a card on its bot's request
A *[card](../../../docs/glossary.md#card)* — a confirmation or a question with buttons — SHALL be published by the *[edge account](../../../docs/glossary.md#edge-account)*, never by a role's *[bot](../../../docs/glossary.md#bot)*.
A *bot* SHALL ask for it with a request post (`aimost_card_request`, kind `confirm`, `ask`, `close` or `redraw`) written into its own direct message with the *edge account*, and the command `/agent card <request post id>` called with the same *bot* in that direct message; the request SHALL name where the *card* goes — `place` = {`channel_id`, `root_id`?} — for `confirm` and `ask`.
The request post SHALL NOT be written where a person reads: a post there notifies them, and the request is deleted a second later, so the notification would lead to a post that no longer exists.
The *[edge](../../../docs/glossary.md#edge)* SHALL serve the request only when the callback's caller is a *bot*, the request post's author is that caller, the post is in the channel of the call, not deleted, at most 60 seconds old by the server's time and not served before, and its content passes the *[bridge](../../../docs/glossary.md#bridge)*'s own checks (`confirm_spec.check`, `questions.check`); the addressees MUST be people, not *bots*.
When the call comes from the caller's direct message with the *edge account*, the *card*'s channel SHALL be `place.channel_id`, where the caller MUST be a member, and its thread `place.root_id`, which MUST be a post of that channel; a request without a `place`, or with a place the caller is not a member of, SHALL be refused.
A request post written in the *card*'s own channel, by a *bridge* older than this rule, SHALL still be served there, as before.
For `confirm` and `ask` it SHALL draw the *card* with its own template and its own buttons, signed with a key only the *edge* holds (never `EDGE_SECRET`), publish it as the *edge account* in that channel and thread, with a first line that names the *bot* that asks, with `aimost_card` = {kind, id or q, requester, request, agent, nonce, at}, and answer `card <post id>`.
For `close` and `redraw` it SHALL act only on its own *card* whose `requester` is the caller, and write the *card* itself.
A refused request SHALL get an answer naming the reason and no *card*.

#### Scenario: a role asks for a confirmation card
- **WHEN** a role's *bot* posts a request of kind `confirm` with the place of a thread into its direct message with the *edge account* and calls `/agent card <its id>` there
- **THEN** a *card* by the *edge account* appears in that thread with "✅ Confirm" and "❌ Cancel", its first line names that *bot*, its `requester` is that *bot*, and the *bot* gets `card <post id>` in the command's answer
Test: `tests/test_edge.py` (EdgeCards.test_a_bot_request_becomes_an_edge_card), `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_a_bot_asks_and_the_edge_publishes)

#### Scenario: nobody is notified of the request
- **WHEN** a role's *bot* asks the *[owner](../../../docs/glossary.md#owner)* a question in their direct message
- **THEN** the *owner*'s mention count of that direct message grows by one, for the *card*, and no notification points to the deleted request
Test: `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_the_request_notifies_nobody) — NEW

#### Scenario: a place the bot is not in
- **WHEN** a *bot* asks for a *card* with `place.channel_id` of a channel it is not a member of, or a `root_id` of another channel
- **THEN** refused, no *card*
Test: `tests/test_edge.py` (EdgeCards.test_the_place_must_be_the_bots) — NEW

#### Scenario: a bridge older than the rule
- **WHEN** a *bot* writes the request into the thread itself and calls `/agent card` there, as before
- **THEN** the *card* appears in that thread, as before
Test: `tests/test_edge.py` (EdgeCards.test_a_request_in_the_place_itself_is_still_served) — NEW

#### Scenario: a bot asks with another bot's request
- **WHEN** *bot* A calls `/agent card` with the id of a request post that *bot* B wrote
- **THEN** refused, no *card*
Test: `tests/test_edge.py` (EdgeCards.test_a_request_of_another_author_is_refused)

#### Scenario: a request served twice, or too old
- **WHEN** the same request id is sent a second time, or a request post is 2 minutes old
- **THEN** refused, no second *card*
Test: `tests/test_edge.py` (EdgeCards.test_a_request_is_served_once_and_fresh)

#### Scenario: an honest "Cancel"
- **WHEN** the *owner* presses "❌ Cancel" on the *edge*'s confirmation *card*
- **THEN** the *edge*'s record says `no`, whatever the role put into its request
Test: `tests/test_edge.py` (EdgeCards.test_cancel_is_no), `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_cancel_is_no)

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
