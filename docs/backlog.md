# Backlog — deferred ideas

One dated line per idea.
An idea becomes a change only through its own proposal; rejected ideas are not kept here (git and the openspec archives remember them).

- 2026-12-02 — `/bot enable`, `/bot remove`: the existing executor actions (`bot-enable`/`bot-delete`) behind the `/bot add` entry point once it ships — next change, `bot-lifecycle-commands`.
- 2026-12-02 — setup after creation as its own commands (`bot-setup-commands`): the reversible parameters of an existing bot, channels first, filling in from what first-bot owners actually ask for (the name prefix claim left this line 02.12 — it became the `bot-prefix-claim` change).
- 2026-12-02 — a personal-access-token surface to drive `/bot add` from a plugin (ordering from a CLI as the person themselves) — set aside while the chat command needs no credential at all; revisit only on a shown need.
- 2026-12-03 — per-adapter owner settings (`~/.config/aimost/adapters.toml`, sections keyed by the adapter `NAME`, read by the adapters themselves — never by the dispatcher): defaults live in the module, a documented example section is the rendered defaults kept honest by a test; the first tenant is `[claude] bin`, retiring the `AIMOST_CLAUDE_BIN` env bag — the file arrives with that first setting, not before.
- 2026-12-03 — the words that name the owner by the `OWNER` login (`confirm.py` confirmers and the owner's direct messages, `post.py` relay direct messages, `waiting.py` owner's open questions) keep using a stale `OWNER` between the login change and the press of the prefix suggestion: they should take the current login by the remembered owner id (`linkctx.remembered_owner`), so a freed login taken by someone else never gets a confirmation or a direct message.
- 2026-12-03 — two connections of one owner on one machine each post a suggestion card: the run is single (a lock per old prefix, one unit per old prefix) but the second card remains until its connection's `OWNER` follows; one mark per owner across connections would end it.
