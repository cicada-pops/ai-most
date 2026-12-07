# The bridge trusts only what the chat server attests, never what a bot can write

## Why

An outside contributor showed on 0.1.29 that a session holding its own bot's token can pass for the owner.
It edits its own confirmation or question post so that the recorded press names the owner's user id; it writes a command post of its own, signed with a secret it can read, whose `caller` is the owner; it writes a confirmation record into the state directory by hand.
All three have one cause: the bridge reads as proof things a bot can write — post properties, signatures made with keys in the connection's environment, files.
The owner's decision (05.12) is that bots and the owner are separated so that a bot cannot act on the owner's behalf in chat at all.

## What changes

- One rule, stated in the `authority` spec: the owner's word is accepted only when the chat server attests who gave it, as a post authored by the owner's human account, a reaction by the owner's account, or a post authored by the edge account, named by the connection and identified by id, that relays a button press.
  Post properties, signatures with secrets readable by the session, state files and the session's own inbox are never proof.
- A confirmation or an answer counts only through such an attested record; the properties the edge writes into a bot's post stay as display and as a pointer, and the bridge re-reads the record from the server.
- A command post is accepted only if its author is the edge account; a command post authored by any bot is refused with a record in the decision log.
- A confirmation mark names its attested record, and `spend` checks that record against the server; a hand-written mark has no such record and is refused.
- A confirmation covers each listed command once; what has run is kept per command in the bridge's state.
  A dangerous command with the chat server unreachable is refused.
  A `done` mark on an answer counts only after the plugin that wrote it confirms over the server.
- The authority spec also states the threat model: a role session is trusted but steerable; sharing the bridge's operating-system user it can still skip the hooks and write its own inbox, so what the rule closes is forging the owner's word through chat, not a session that sets out to defeat its own machine; real isolation by a separate operating-system user is a backlog direction.
  The target is an installation where the chat server is a separate host; a same-machine installation under the session's reach is a consciously accepted exception, and `aimost setup --check` warns about it.
- `SECURITY.md` (private reporting, the threat model in short), the glossary (the terms `owner`, `bot` and `edge account`, the bridge's secrets line) and two backlog lines.

## Impact

- Affected specs: `authority` (the rule, the threat model), `commands` (the author of a command post), `edge` (how a press is recorded), `delivery` (reasons in the decision log).
- Affected code: `src/aimost/confirm.py` (`request`, `spend`), `src/aimost/waiting.py` (answers), `src/aimost/link.py` (`on_command` and the readers of presses), `src/aimost/prefixsuggest.py`, `src/aimost/looparb.py` (readers of presses), `src/aimost/edge.py` (the press record), the connection configuration (the edge account).
- Affected docs: `SECURITY.md` (NEW), `docs/authority.md`, `docs/glossary.md`, `docs/backlog.md`.
- Tests: `tests/test_link.py`, `tests/test_confirm.py`, `tests/test_waiting.py`, `tests/test_edge.py` (NEW cases first, red).

## Upgrade note

This change breaks three things together, and the bridge and the edge must be updated at the same time.
- Each connection needs `EDGE_ACCOUNT=<login>` (the account the edge runs as); `aimost setup` resolves it once to an id.
  Without it no press and no command post is accepted.
- The edge posts a record for every press, so an edge of an older version and a bridge of this one (or the other way round) see no confirmation and no answer.
- Confirmations and questions open at the upgrade expire as unanswered: their presses have no record, and the 15-minute window makes this short.
  A confirmation that an earlier version saved is refused too: a mark has to name its record.
