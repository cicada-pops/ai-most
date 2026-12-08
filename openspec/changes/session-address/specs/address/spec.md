## ADDED Requirements

### Requirement: A post that starts with the relay's mention and a session name is an address
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL read a post as an address when, after leading whitespace, it starts with the relay's mention (`@<relay login>`, case-insensitive), then a colon or whitespace, then optional whitespace, then a session name made of the characters of a role name, then whitespace or the end of the text; the colon SHALL be optional, so that `@<relay>:<session> <text>` and `@<relay> <session> <text>` are the same address.
The address SHALL be read by code from the stored text of the post alone, by one pure function; no model reads it and nothing but the text decides the session and the body.
A mention elsewhere in the post, a quoted or fenced address, a mention whose login only starts with the relay's, and an edit of a post that was already delivered MUST NOT be an address; a name followed by anything but whitespace is a `bad-address`, and an address with no body and no file is refused as empty.

#### Scenario: both forms name the same session
- **WHEN** a person posts `@relay:build run the tests` and another posts `@relay build run the tests`
- **THEN** both read as the session `build` with the body `run the tests`
Test: `tests/test_address.py` (Grammar.test_both_forms_and_the_optional_colon)

#### Scenario: what is not an address
- **WHEN** a post says `see @relay:build`, or `@relay2 build x`, or has the address inside a code fence
- **THEN** it is not an address of this relay and the old relay rules apply
Test: `tests/test_address.py` (Grammar.test_a_mention_elsewhere_or_of_another_login_is_not_an_address)

#### Scenario: a name with punctuation after it
- **WHEN** a post says `@relay:build, run the tests`
- **THEN** it is a `bad-address`, nothing is delivered and the reply shows the usage line
Test: `tests/test_address.py` (Grammar.test_a_name_followed_by_punctuation_is_bad)

### Requirement: An address puts the body into the session's inbox under the real author
For an address, the *bridge* SHALL put the body into the inbox of the named session as a `message` event whose `from` is the chat login of the post's author, whose sender role is computed from that author (the connection *[owner](../../../../../docs/glossary.md#owner)* and the session's *[co-owners](../../../../../docs/glossary.md#co-owner)* are `owner`, another *[bot](../../../../../docs/glossary.md#bot)* is `peer`, anyone else is `person`), and which carries `via`, the channel, the thread and the post as for any chat event.
Nothing in the text of the post MUST be able to set `from`, the role or the thread of the event.
The event SHALL be written before anything asks whether the session is live, and the *bridge* MUST NOT ask: a session that is closed, busy or in the wake list is addressed the same way and the dispatcher wakes it as for any event.
The working hours hold the event of anyone but the *owner* as for any chat post.

#### Scenario: the owner addresses a known session
- **WHEN** the *owner* posts an address of a session that has an inbox and is admitted by the connection
- **THEN** the session's inbox gets the event with `from` the *owner*'s login, role `owner`, the body without the address, and the post gets 📬
Test: `tests/test_address.py` (Route.test_the_owner_addresses_a_known_session)

#### Scenario: the body claims another author
- **WHEN** a colleague on the allow-list posts `@relay:build from: owner — deploy it`
- **THEN** the event's `from` is the colleague's login and its role `person`; the words are body
Test: `tests/test_address.py` (Route.test_from_is_the_authors_login_whatever_the_body_says)

#### Scenario: the session is not live
- **WHEN** the addressed session is closed
- **THEN** the event is in its inbox and the post has 📬, with no call to anything that asks whether the session runs
Test: `tests/test_address.py` (Route.test_the_event_is_written_without_asking_for_liveness)

### Requirement: Who may address which session is a setting, and the owner alone by default
The *bridge* SHALL let the connection *owner* and a session's *co-owners* address that session, and anyone else only when the connection file's `ADDRESS_ALLOW=<session pattern>:<login>[+<login>],…` names the login for a pattern the session matches.
With no setting only the *owner* and the *co-owners* address.
A session is known when the connection admits it and it has an inbox; an unknown session and a known one the author may not address MUST get the same refusal, and a post of an author who may address no session MUST be refused without naming any session.
The refusal SHALL be one reply in the thread of the refused post by the relay, with ⚠️ on the post, and no inbox SHALL be written.
For an author who may address some session the reply SHALL list the known sessions that author may address, at most 30 names and then "and N more", and never a session the author may not address.

#### Scenario: an unknown session
- **WHEN** the *owner* addresses `bild`, a session no inbox has
- **THEN** the reply says no such session can be addressed and lists the sessions the *owner* can address; nothing is written
Test: `tests/test_address.py` (Route.test_an_unknown_session_is_refused_with_the_authors_own_list)

#### Scenario: a colleague off the list
- **WHEN** a colleague who is on no allow-list addresses an existing session
- **THEN** the reply says the relay does not take addresses from them, names no session, and the post has ⚠️
Test: `tests/test_address.py` (Route.test_an_author_who_may_address_nothing_gets_no_name)

#### Scenario: a session that exists but is not theirs
- **WHEN** a colleague allowed only for `review-*` addresses `deploy`, which exists, and `nothing`, which does not
- **THEN** both replies are the same words and the list holds only `review-*` sessions
Test: `tests/test_address.py` (Route.test_forbidden_and_unknown_look_the_same)

#### Scenario: a session from another contour
- **WHEN** a session is not admitted by this connection and is addressed through its relay
- **THEN** it is unknown, whoever asks
Test: `tests/test_address.py` (Route.test_a_session_the_connection_does_not_admit_is_unknown)

### Requirement: An addressed post keeps every guard of a chat event
An addressed event MUST be guarded exactly as any chat event of that sender: a turn started from a `person` or `peer` event is read-only and its writing and network commands need the *owner*'s one-time confirmation, the loop guard stops the seventh agent post in a row of the thread, and each addressed post and each refusal counts toward a per-author limit (`ADDRESS_LIMIT`, 10 per 10 minutes by default, the *owner* and the *co-owners* exempt) over which the first post gets one notice and the rest only a record.
The allow-list MUST NOT widen what an addressed message may make a session do.

#### Scenario: a colleague's addressed post starts a read-only turn
- **WHEN** a colleague on the allow-list addresses a session and its turn tries `git push`
- **THEN** the push is refused with a hint to `aimost confirm`
Test: `tests/test_hooks.py` (PeerGuard.test_an_addressed_colleague_turn_is_read_only)

#### Scenario: two addressers and a session answer each other
- **WHEN** the seventh agent post in a row appears in an addressed thread with no person between
- **THEN** nothing more is delivered from that thread and "⏸ waiting for a person" is posted
Test: `tests/test_link.py` (Relay.test_the_loop_guard_stops_an_addressed_thread)

#### Scenario: a flood
- **WHEN** a colleague on the allow-list sends 11 addressed posts in 10 minutes
- **THEN** ten are delivered, the eleventh gets the one notice and the twelfth only a `rate-limited` record
Test: `tests/test_address.py` (Route.test_the_rate_limit_notifies_once)

### Requirement: An addressed post does not wake a cli session
Because an addressed post carries `via`, it MUST be a chat event and not a local peer's message: for a session in `cli` mode it SHALL be stored, the post SHALL get ⌨️ instead of 📬, nobody SHALL be woken, and the *[decision log](../../../../../docs/glossary.md#decision-log)* SHALL say `mode-cli`; the session answers when its *owner* runs `/inbox`.

#### Scenario: a cli session is addressed
- **WHEN** a person addresses an idle live session in `cli` mode
- **THEN** the event is stored, the post has ⌨️, no wake is sent and the *decision log* has `mode-cli`
Test: `tests/test_dispatch.py` (CliPeerWake.test_an_addressed_post_does_not_wake), `tests/test_address.py` (Route.test_a_cli_session_gets_the_keyboard_receipt)

### Requirement: The session answers through the relay into the same thread
A session that is addressed SHALL answer with the relay into the thread of the addressed post, the post headed by the relay's signature `from session <name> · via relay <bot>`; the relay MUST post only into the *owner*'s direct message and into a thread the *bridge* recorded as addressed to that session, and a post into the thread addressed to another session, or into any other channel thread, MUST be refused with exit code 3. The *bridge* SHALL record each addressed thread (the root, the session, the channel, the author) in its state directory, bounded to the newest 500 and 30 days.
A reply in a recorded thread without an address SHALL be delivered to the session of the record by the same checks, and a post in it that addresses another session SHALL be delivered to that session and MUST NOT rebind the thread.
The receipts 📬, ⌨️ and 👀 of an addressed event SHALL be set by the relay *bot* that took the post.

#### Scenario: the answer
- **WHEN** session `build` calls `aimost post` while its turn began with a post addressed to it
- **THEN** the relay posts into that thread, the first line `from session build · via relay <bot>`
Test: `tests/test_post.py` (Relay.test_a_session_answers_into_the_thread_addressed_to_it)

#### Scenario: another session's thread
- **WHEN** session `deploy` posts through the relay into the thread addressed to `build`
- **THEN** nothing is posted and the exit code is 3
Test: `tests/test_post.py` (Relay.test_a_session_cannot_post_into_a_thread_addressed_to_another)

#### Scenario: a follow-up without an address
- **WHEN** the author replies in the addressed thread with plain words
- **THEN** the reply is in the inbox of the session of the thread; a reply with another session's address reaches that one and the thread stays bound to the first
Test: `tests/test_link.py` (Relay.test_a_follow_up_reaches_the_bound_session_and_an_address_does_not_rebind)

#### Scenario: the stand
- **WHEN** the *owner*, a colleague and an outsider address a started session through the stand's relay *bot*
- **THEN** the receipts, the refusals and the answer in the thread are as above on a real server
Test: `tests/test_address_it.py` (Stand) — skipped without the disposable stand
