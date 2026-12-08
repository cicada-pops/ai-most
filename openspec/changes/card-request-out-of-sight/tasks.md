# Tasks — the card request is written out of people's sight

## 1. Red tests first
- [ ] `tests/test_edge.py` (EdgeCards): a request from the bot's direct message with the edge account is published in `place`; a place the bot is not a member of, a root of another channel and a missing place are refused; a request in the place itself is still served.
- [ ] a new `tests/test_cardreq.py`: `ask` writes the request into the direct message with the edge account with `place`, calls `/agent card` there, deletes the request; `change` does the same without `place`.
- [ ] `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_the_request_notifies_nobody): on the disposable server a question to the owner raises the owner's mention count of that direct message by exactly one.
- Verify: the new cases fail on the current code.

## 2. The edge
- [ ] `edgecards._serve`: the place from the request when the call comes from the caller's direct message with the edge account; membership of the caller and the root's channel checked with the edge's own reads; the old form unchanged.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green.

## 3. The bridge
- [ ] `cardreq.ask` and `cardreq.change`: the direct message with the edge account (created once, remembered per connection), `place` in the request.
- Verify: `AIMOST_IT=1 python3 -m unittest tests.test_edge_it` — green; then on the owner's server one question by `aimost post --ask`: one notification, for the card.

## 4. Documents
- [ ] none: no document describes where the request post is written; the specs carry it, and `docs/authority.md` names only the card.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary` — green.
