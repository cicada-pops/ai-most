# Tasks — session-address

## 0. Probe the chat server and the inboxes (before any code)

- [ ] On the disposable stand, as a person, post `@relay:probe hello`, `@relay: probe hello`, `@relay probe hello`, `@relay:probe.v2 hello` and `@relay:probe, hello` into a channel the relay is a member of and into a direct message with it; read each stored `message` back and record whether it is stored verbatim, whether the server marks the mention (a `mentions` field, a notification), whether it asks the person "not in channel", and what the autocomplete inserts.
- [ ] Record the result in `design.md` D1 and answer Q8; if the colon form is mangled, the fallback form is the documented one and the colon form stays accepted only where the stored text keeps it.
- [ ] Record which files a started session leaves in the inbox directory before its first event (`.jsonl`, `.cursor`, `.mode`), to settle what "a known session" means (Q10).

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_address_it.Probe -v` — the check must catch: a stored message that differs from the typed one, a probe that passes without the relay being a channel member, and a recorded result that the stand does not give.

## 1. The grammar (red first)

- [ ] Write the failing tests first: `tests/test_address.py` (Grammar: both forms, the optional colon, the name charset, a name followed by punctuation, an empty body, the mention not at the start, a mention of another handle that starts with the relay's, upper and lower case of the handle, a quoted or fenced address, a multi-line body).
- [ ] `src/aimost/address.py`: `parse(text, handle)` as a pure function returning the session name and the body, or a reason (`none`, `bad-address`, `empty`); the text of the post is the only input, and the author never comes from it.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_address.Grammar -v` — the check must catch: an address in the middle of a post taken as one, a body that still carries the address, a session name cut at a dot or a dash, and `@relay2 x` taken as an address of the relay.

## 2. The bridge routes an address (red first)

- [ ] Write the failing tests first: `tests/test_address.py` (Route: the owner addresses a known session; a colleague on the allow-list; a colleague off it; an unknown session; a known but not allowed one gets the unknown reply; the list in the refusal is the author's own; `from` is the author's login whatever the body says; the event is written when the session is not live; a held post outside the hours; a bot author; an edit of an addressed post; a co-owner of the session).
- [ ] `address.known(conn, names)`: the sessions the connection admits that have an inbox; `address.allowed(conn, login, role, session)` from `ADDRESS_ALLOW` and the owner rule; the keys documented in `connections.py`.
- [ ] `link.on_relay`: recognise an address first, then the old DM-thread route; the checks in the order of `design.md` D2; `Inbox.put` through `Link.put` before any receipt; the thread record `<conn>.address.json`.
- [ ] The rate limit (`ADDRESS_LIMIT`) and the one notice per window; the owner is exempt.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_address.Route tests.test_link -v` — the check must catch: a `from` taken from the text, a refusal that lists a session the author may not address, a post lost because the session is not live, a colleague's post delivered with the owner's role, and a refusal that differs between an unknown and a forbidden session.

## 3. The answer goes through the relay into the same thread (red first)

- [ ] Write the failing tests first: `tests/test_post.py` (Relay: a session posts into the thread of a post addressed to it; into the thread addressed to another session — refused with exit 3; into a channel outside an addressed thread — refused; the header line; the owner's direct message as before) and `tests/test_link.py` (Relay: a reply in an addressed thread without an address goes to the bound session; the same thread addressed to another session delivers that post to the other one and does not rebind).
- [ ] `post.Poster.resolve`: the relay rule reads the thread record for its session; `_own` and the edit and cancel rules stay as they are.
- [ ] The reactions target and the 👀 receipt of an addressed event name the relay bot that took the post.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_post.Relay tests.test_link.Relay -v` — the check must catch: a relay post into a channel thread nobody addressed to that session, a header that names another session, and a reply bound to the wrong session.

## 4. Authority, anti-loop, `cli` and the decision log (red first)

- [ ] Write the failing tests first: `tests/test_hooks.py` (PeerGuard: a turn started from a colleague's addressed post is read-only, one from the owner's is not), `tests/test_dispatch.py` (CliPeerWake: an addressed event to a `cli` session wakes nobody and the decision log says `mode-cli`), `tests/test_link.py` (Trace: `routed` by `address`, the four `not-routed` reasons; the loop guard stops the seventh agent post of an addressed thread).
- [ ] The reason words in `src/aimost/trace.py`; ⌨️ through `receipt(to)`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_hooks.PeerGuard tests.test_dispatch.CliPeerWake tests.test_link.Trace -v` — the check must catch: a colleague's addressed turn that may write, an addressed post that wakes a `cli` session, an addressed post that leaves no record, and a loop of two addressers and one session that never stops.

## 5. The stand, docs and the spec gates

- [ ] `tests/test_address_it.py` (Stand): the owner, a colleague and an outsider address a started fake session through the real relay bot of the stand; the refusals, the receipts and the answer in the thread are read back from the server.
- [ ] A page `docs/address.md` for people, linked from the README: how to address a session, the two forms, the allow-list, what a refusal looks like; the lines in `docs/backlog.md` for anything set aside.
- [ ] The glossary entry for the address, when the spec is applied (the glossary test needs a `Defined in` target in the canon).
- [ ] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_address_it -v` and `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: an address that reaches a session the author may not address on the real server, a refusal that names a hidden session, and a requirement without its `Test:` line.
