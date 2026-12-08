# The card request is written out of people's sight: `card-request-out-of-sight`

## In plain words

To ask a question with buttons or a confirmation, a role's *[bot](../../../docs/glossary.md#bot)* writes a request post where the *[card](../../../docs/glossary.md#card)* is to appear — the direct message with the *[owner](../../../docs/glossary.md#owner)*, or a thread — and calls `/agent card`; the *[edge](../../../docs/glossary.md#edge)* draws the *card*, and the *bot* deletes its request a second later.
A post in a direct message notifies the person, so every question and every confirmation sends the *owner* a notification that leads to a deleted post: the web app answers "Permalink belongs to a deleted message or to a channel to which you do not have access", and an unread badge stays.
After this change the *bot* writes the request into its own direct message with the *[edge account](../../../docs/glossary.md#edge-account)*, where no person reads, and names in it where the *card* goes; the *edge* publishes the *card* there, as before.
Example: the session `ai-most` asks l17 a question → @ai-most writes the request into its direct message with the *edge account*, with the place "the direct message with l17" → the *edge* publishes the *card* in the direct message with l17 → l17 gets one notification, for the *card*.

## Why

The *owner* noticed notifications that led to an error and suspected a channel they had no access to; on 8 December the disposable server showed it: a request post in the direct message with the *owner*, deleted after one second, raised the *owner*'s mention count from 0 to 1, and the post answered 404. Every *card* the *bridge* asks for does this today.

## What changes

- The *[bridge](../../../docs/glossary.md#bridge)* writes a *card* request into the direct message of the role's *bot* with the *edge account*, with `place` = {`channel_id`, `root_id`?} for a new *card*, calls `/agent card` there, and deletes the request as before.
- The *edge* publishes the *card* in `place`, where the calling *bot* must be a member and whose thread root must belong to that channel; all other checks of a request stay.
- A request written in the *card*'s own channel, by a *bridge* older than this change, is still served there, so the *edge* and the *bridges* of a server can be updated in any order.

## Impact

- Affected specs: `edge` ("The *edge* publishes a *card* on its *bot*'s request"), `commands` ("`/agent card` carries a *bot*'s *card* request to the *edge*").
- Affected code: `src/aimost/cardreq.py` (`ask`, `change`), `src/aimost/edgecards.py` (`_serve`, `_publish`), `tests/test_edge.py`, `tests/test_edge_it.py`, a new `tests/test_cardreq.py`.
- Deployment: the *edge* is updated before or after the *bridges*, in any order; the old form is served until a later change removes it.
