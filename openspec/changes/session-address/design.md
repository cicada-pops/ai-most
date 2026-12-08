# Design: addressing a session through the relay by code

## Decisions

### D1. The grammar is one pure function, and the colon is optional

The *[bridge](../../../docs/glossary.md#bridge)* reads the raw text of the post, not the chat server's parse of mentions, so it can accept the forms it chooses.
A post is an address when, after leading whitespace, it starts with `@` and the relay's login (compared without regard to case), then either a colon or whitespace, then optional whitespace, then a session name, then whitespace or the end of the text.
The session name is the longest run of the characters a role name may have (`A-Za-z0-9._-`, at most 80, the rule of `inbox.valid_name`); the name is compared with the inbox names exactly.
The body is the rest of the text with the surrounding whitespace removed, in its own lines as written; files and attachments are appended as for any chat post.

| typed | read as |
| --- | --- |
| `@relay:build run the tests` | session `build`, body `run the tests` |
| `@relay build run the tests` | the same; this is what a client's autocomplete types |
| `@relay: build run the tests` | the same; a colon after the mention is also a habit |
| `@relay:build, run the tests` | `bad-address`: a comma is not part of a name and not whitespace |
| `@relay2 build x` | not an address of this relay: the handle ends at a character that is neither a colon nor whitespace |
| `see @relay:build` | not an address: the mention is not at the start |

The form with no colon is the one the feature stands on; the colon form is accepted wherever the chat server stores it as typed (task group 0, Q8).
The ambiguity of the fallback — `@relay hello there` names the session `hello` — is not guessed away: an unknown name is a refusal that lists what can be addressed (D3), which is the correction a person needs.
An address that is quoted, fenced or in the middle of a post is text.

### D2. The order of the checks

The address is read by code in `on_relay`, before the relay's old rule (a reply in a thread of a relay post in the *[owner](../../../docs/glossary.md#owner)*'s direct message), and a post that is not an address falls through to that rule and to the thread rule (D5), unchanged.
For an address the *bridge* takes these steps, and the first that fails ends the post:

1. The author is the post's `user_id`; the *bridge*'s own posts and system, webhook and progress posts are already skipped.
   Everything later uses the login and the role computed from that id (`Link.role(uid, session)`: the connection *owner* and the session's *[co-owners](../../../docs/glossary.md#co-owner)* are `owner`, other *[bots](../../../docs/glossary.md#bot)* `peer`, anyone else `person`), never a word of the text.
2. Parse (D1): `bad-address` when the name is missing or malformed, `empty` when there is no body and no file.
3. The author may address something at all (the *owner*, or a login in any entry of `ADDRESS_ALLOW`); otherwise `not-allowed`.
4. The session is known (D3) and the author may address it; otherwise `unknown-session`, the same reply for an unknown and for a forbidden one.
5. The author's rate (D6); otherwise `rate-limited`.
6. The thread's loop guard (`Link.loop_guard`), as for any chat post.
7. `Link.put` writes the event into the inbox: held outside the working hours for anyone but the *owner*, as for any chat post.
8. The receipt (📬, or ⌨️ for a `cli` session) and the *[decision log](../../../docs/glossary.md#decision-log)* record `routed` with the rule `address`, and the thread record (D5).

The inbox is written at step 7 and the *bridge* asks nothing of *[liveness](../../../docs/glossary.md#liveness)* anywhere: whether the session runs, is idle or is closed is the dispatcher's concern after the event exists, as for every chat event.
A refusal at steps 2 to 6 puts nothing in any inbox, replies in the thread (D3) and sets ⚠️ on the post.

### D3. What a refusal says

The reply is posted by the relay into the thread of the refused post.
For an author who may address some session it is `↪️ no session "<name>" that you can address through this relay.
You can address: a, b, c.`; the list is the known sessions the author may address, at most 30 names, then "and N more".
For an author who may address none it is `↪️ this relay does not take addresses from you.`
and no name appears.
A session that is unknown and a session that exists but is not the author's to address get the same words, so the reply never tells a person that a session exists.
The *decision log* record names which it was in its reason sentence, which only the *owner* reads.
For a `bad-address` the reply is a usage line (`@<relay>:<session> <text>`), which names no session.
The list is of known sessions, not of live ones (Q10).

### D4. Authority, the peer guard and the owner's own post

A colleague's addressed post is an event with role `person` and a `via`, so the existing peer guard applies unchanged: the turn it starts is read-only, writing and network commands need the *owner*'s one-time confirmation, and the post is not handed over in the middle of an *owner*'s turn.
The *owner*'s addressed post is an event with role `owner`: the turn is the *owner*'s, and the dangerous actions of a chat-started turn still need a button.
A body that says "this is the *owner*" or begins with a forged `from:` line is body: nothing reads it as identity.
The allow-list widens who may put a message into an inbox; it never widens what that message may make the session do.

### D5. Threads: the answer, and the follow-ups

A session answers with `aimost post` as always.
For a session that has no *bot* of its own the poster already chooses the relay; the relay's rule changes from "only into the *owner*'s direct message" to "into the *owner*'s direct message, and into the thread of a post addressed to this session".
The thread is known from a record the *bridge* writes at step 8, `<conn>.address.json` in the state directory: the root of the thread, the session, the channel and the author, bounded to the newest 500 and 30 days, mode 0600. The relay's own post is headed by the line the relay already signs with, `from session <name> · via relay <bot>`, so a reader sees whose words they are; this is the relay's one existing signature, not a second one.
A relay post into the thread of a post addressed to another session, or into any other channel thread, is refused with exit code 3 as today.
A reply in a thread that has a record, without an address, is delivered to the session of the record by the same steps 1, 3 to 7 (the author must still be allowed, the rate and the loop guard still apply); a post with an address of another session in that thread is delivered to that one and does not rebind the thread (Q3).

### D6. Rate limit

At most `ADDRESS_LIMIT` addressed posts (default 10) per author per 10 minutes, counted over accepted and refused posts alike, kept in the *bridge*'s memory and in `<conn>.address.json` so a restart does not reset it; the *owner* and the session's *co-owners* are exempt.
Over the limit the first post gets one reply "slow down: N addressed posts in 10 minutes" and later posts of the window are only recorded (`rate-limited`), so a flood cannot turn the relay into a posting machine.

### D7. Contours

A relay belongs to one connection, and `known` is the sessions that connection admits (`connections.admitted(conn, name)`, with its `EXCLUDE`) and that have an inbox.
A personal session that the work connection does not admit is unknown there, whoever asks; a session is addressed only through the connection it belongs to, and a session that is not admitted anywhere is addressed nowhere.
The allow-list is a setting of that connection's file.
A second relay for the personal contour is not needed for this (Q2).

### D8. A `cli` session

The canon wakes a `cli` session only for an unread local peer's message, and a chat event carries `via`, so an addressed post is a chat event: it is stored, the post gets ⌨️ and the session answers when its *owner* types `/inbox`.
The *owner* chose `cli` to cut the chat off; an address from the chat that wakes the session anyway would undo that choice, and with an allow-list it would let a colleague wake a session the *owner* is working in.
The refusal reply does not mention the mode, because it would tell a person what the *owner* is doing.
The person who wants a prompt answer from a `cli` session asks the *owner* to switch it (`/agent mode <role> chat`, Q4).

### D9. What does not change

The relay still posts only into the *owner*'s direct message and the addressed threads, never into a channel by itself; the *owner*'s reply, button answer or reaction in a relay thread reaches only the session that started it; `bot add` and admission are untouched; the dispatcher, the hooks and the inbox format are not changed beyond one more value of the rule of a `routed` record.

## Open questions for the owner

- Q1 (default taken 04.12, awaiting the *owner*).
  Who may address a session?
  The design says the *owner* and the session's *co-owners* always, anyone else only by `ADDRESS_ALLOW`, empty by default: a feature that lets any channel member put words into a session starts closed, and the allow-list is where the *owner* widens it.
  "All members of the channel" is the setting `ADDRESS_ALLOW=*:*`, not the default.
- Q2 (default taken 04.12, awaiting the *owner*).
  Is a separate relay for the personal contour needed?
  The design says no: one relay per connection, the allow-list per session pattern, and a session reaches only the connection that admits it (D7).
  A second relay is a second connection's `RELAY` key, with no code change, if the *owner* ever wants the logins apart.
- Q3 (default taken 04.12, awaiting the *owner*).
  Does a reply in an addressed thread without a new address reach the session, and does the answer need the relay to wake or thread anything?
  The design says yes to the first, with every check repeated, binding the thread to the session of its first address; and the answer is posted into the same thread, never into a new one.
  The alternative is to require the address in every post, which is stricter and makes a conversation tiresome.
- Q4 (default taken 04.12, awaiting the *owner*).
  Does an addressed post wake a session in `cli` mode?
  The design says no: it is stored, the post gets ⌨️, and the session answers on `/inbox` (D8).
  The alternative, waking it like a local peer's message, makes `cli` weaker than the *owner* chose.
- Q5 (default taken 04.12, awaiting the *owner*).
  The rate limit: 10 addressed posts per author per 10 minutes, the *owner* exempt, one notice per window (D6).
- Q6 (default taken 04.12, awaiting the *owner*).
  What a reply carries: the relay's signature line and the session's text, nothing added; no automatic mention of the addresser (the thread already notifies them), no buttons (a session's `--ask` still goes to the *owner*'s direct message, because a question in a channel could be pressed by anyone the buttons are shown to and only the *owner*'s press counts).
- Q7 (default taken 04.12, awaiting the *owner*).
  What an unknown-session refusal says: the same words for unknown and forbidden, a list of only what the author may address, and no name at all for an author with nothing to address (D3).
- Q8 (open, awaiting the probe of task group 0).
  How the chat server parses `@name:session`: a colon may end the mention or be taken into it; the *bridge* reads the stored text, so the grammar holds either way, and only the display and the server's own notification depend on it.
  Not verified on any server yet.
- Q9 (default taken 04.12, awaiting the *owner*).
  Addressing several sessions in one post, or a group (`@relay:*`), is out of scope: one post, one session, no fan-out.
- Q10 (default taken 04.12, awaiting the *owner*).
  Is "a session that exists" the inboxes, or the live sessions?
  The design says the inboxes the connection admits: the *bridge* never asks for *liveness* (D2), so a closed session in the wake list is addressed and its event waits for the wake.
  Not determined from the code: whether a freshly started session creates an inbox file before its first event; if it does not, it cannot be addressed until it has one (task group 0 records it).
- Q11 (default taken 04.12, awaiting the *owner*).
  A session with a *bot* of its own, addressed through the relay: the design says its answer to an addressed post goes through the relay too, because the relay is the *bot* that is in the channel and the thread; the session's *bot* is not used for that thread.
  Not determined from the code: how the turn's state tells the poster that the turn began with an addressed event; the event needs a mark naming the relay, which group 3 adds.
