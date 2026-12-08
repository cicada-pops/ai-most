# A press record can live in the card itself

## Why

Every press on a *[card](../../../docs/glossary.md#card)* leaves a separate post of the *[edge account](../../../docs/glossary.md#edge-account)* in the *card*'s thread: "🔒 press recorded: @l17 · answer".
The *[bridge](../../../docs/glossary.md#bridge)* needs that record — it is the server's proof of who pressed — but a person does not: the *card* already shows the choice.
In a direct message every press adds a line, a reply to the thread and an unread mark, so the *[owner](../../../docs/glossary.md#owner)* reads a log of their own clicks.
Since 0.2.0 a *card* is a post of the *edge account* that no role's *[bot](../../../docs/glossary.md#bot)* can change, so the *card* itself can carry the record with the same trust as a post of that account.

## What changes

- A setting of the *[edge](../../../docs/glossary.md#edge)*, `EDGE_PRESS_POSTS` (`on` by default, `off` to switch the posts off).
- With `off`, a press on a *card* adds its record to the *card*'s own properties (`aimost_presses`, a list) in the same write that shows the choice, and no post is made.
  The record is the same: the pressed *card*, the kind, the presser's user id from the server's callback, the text's hash, the requester, for a confirmation the command block and the rule line; its id is `<card post id>:<n>` and its time the *edge*'s clock.
- The presses of the pin "Waiting for you" are on a *bot*'s post, which a *bot* can change, so they keep a separate record post with either setting.
- The *bridge* reads the records of a *card* from both places — the record posts of the thread and the *card*'s own list — and checks them the same way; a list on a post of any other author is not a record.
- A record left in a *card* wakes the *bridge* as a record post does today: the change of the *card* is read, and the event goes to the session.
- With `on` (the default) nothing changes.

## Impact

- Affected specs: `edge` (the requirement "The *edge* records presses next to the server" modified), `authority` (the requirement "The *owner*'s word comes only from what the chat server attests" modified).
- Affected code: `src/aimost/edge.py` (`record_press`), `src/aimost/edgecards.py`, `src/aimost/attest.py` (`records`, `presses`), `src/aimost/link.py` (a record in a *card*), `src/aimost/confirm.py` (record ids), `tests/test_edge.py`, `tests/test_attest.py`, `tests/test_confirm.py`, `tests/test_link.py`, `tests/test_edge_it.py`.
- Deployment: the *edge* and the *bridge* of a server must both run the release before the setting is turned off; a *bridge* of an older release does not see records in a *card* and takes the presses as missing.
