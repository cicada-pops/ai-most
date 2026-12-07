# Address a session through the relay in chat, by code: `session-address`

## Why

A session without a *[bot](../../../docs/glossary.md#bot)* of its own can speak to the *[owner](../../../docs/glossary.md#owner)* only: the relay *bot* carries its questions and posts into the *owner*'s direct message, and reads nothing else there but the *owner*'s replies in those threads.
So a person who is in a channel, or a colleague who is not the *owner*, cannot hand such a session a task or a question from the chat, and the *owner* cannot do it from a channel either.
A *bot* per session is the other way, and it costs an admin request each; many sessions are short-lived and do not deserve one.

The wish is an address in the post: `@<relay>:<session> <text>`, with a fallback `@<relay> <session> <text>` that does not depend on the colon.
The address must be read by code, not by a model: a model that reads the post and decides whom to forward it to can be talked into forwarding anywhere, with anyone's name on it.
Code reads one word, checks it against the sessions that exist, and puts the body into that session's inbox under the real author of the post, so everything that already guards an inbox event keeps guarding this one: the peer guard, the loop guard, the working hours, the receipts and the *[decision log](../../../docs/glossary.md#decision-log)*.

## What changes

- A new capability `address`: a post that starts with the relay's mention followed by a session name is an address.
  The grammar is one pure function: the relay's mention at the start of the post, then a colon or whitespace, then the session name, then the body; the colon is optional, so a mention completed by the client with a space works as it is.
- The *[bridge](../../../docs/glossary.md#bridge)* puts the body into the named session's inbox as a `message` event whose `from` is the chat login of the post's author and whose role is computed from that identity, never from the text, with `via`, the channel, the thread and the post as for any chat event.
- An allow-list setting `ADDRESS_ALLOW=<session pattern>:<login>[+<login>],…` says who besides the *owner* may address which sessions; empty means the *owner* only.
- A session that is unknown to the *bridge*, or that the author may not address, is refused in the same thread, in one reply that is the same for both cases and names, for an author who may address some session, only the sessions that author may address; an author who may address none gets a reply without any name.
- Receipts as for any chat post: 📬 delivered, ⌨️ when the session is in `cli` mode, 👀 when the session has read the event, ⚠️ on a refusal.
  An addressed post does not wake a `cli` session: it carries `via`, so it is not a local peer's message.
- The session's answer goes into the same thread through the relay, headed by the relay's existing line `from session <name> · via relay <bot>`; the relay may post only into the thread of a post addressed to that session, and into the *owner*'s direct message as before.
- A reply in an addressed thread without a new address reaches the session the thread is bound to, by the same checks.
- A per-author rate limit on addressed posts, the loop guard on the thread, and *decision log* records for the new decisions (`routed` by the rule `address`; `not-routed` with `unknown-session`, `not-allowed`, `bad-address`, `rate-limited`).
- The relay requirement of `delivery` loses its sentence "a mention of the relay outside its threads reaches nobody", which becomes "unless it is an address".
- A probe of how the chat server parses `@name:session` on the disposable stand comes first; the design does not depend on its result.

## Impact

- Affected specs: new `address`; `delivery` (the relay requirement and the *decision log* requirement modified).
- Affected code: new `src/aimost/address.py` (grammar, allow-list, rate limit, thread record, the list of known sessions); `src/aimost/link.py` (`on_relay`, the reactions target of the relay); `src/aimost/post.py` (the relay's thread rule); `src/aimost/connections.py` (the two keys and their documentation); `src/aimost/inbox.py` (the names of the inboxes); `src/aimost/trace.py` (reason words).
- Affected tests: new `tests/test_address.py`, `tests/test_address_it.py` (the stand); `tests/test_link.py` (Trace, Relay), `tests/test_post.py` (Relay), `tests/test_dispatch.py` (CliPeerWake), `tests/test_hooks.py` (PeerGuard).
- Deployment: the relay *bot* must be a member of every channel where people are to address sessions (a chat admin step, as for any *bot*), `ADDRESS_ALLOW` in the connection file if anyone but the *owner* may address, and a restart of the *bridge*; renaming the relay *bot* to a neutral name is a chat administration step outside this change.
- Needs the *owner*'s answers to Q1, Q3 and Q4 before group 2 starts (`design.md`).
- Out of scope: addressing several sessions in one post, and the sessions that have a *bot* of their own being addressed by their own *bot*'s mention (that is the existing route).
