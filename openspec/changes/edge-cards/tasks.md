# Tasks — the edge account publishes confirmation and question cards

## 1. The maintainer's answers
- [x] Q1 (whose name stands on a card), Q2 (a question with the edge down), Q3 (where the "❓" button is switched on), Q4 (which cards get it) answered and written into the design; "🚫 Decline" added (design D6a).
- Verify: the design's questions each carry "Decided 07.12"; `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_prose_lines` — green.

## 2. Red tests first
- [ ] `tests/test_edge.py` (EdgeCards): a bot's request becomes an edge card with "✅ Confirm" and "❌ Cancel" and `aimost_card.requester` the bot; a request of another author, a reused one, one older than 60 seconds, one from a person, one whose spec fails the bridge's checks are refused; a press on a bot-drawn card is not recorded; "❌ Cancel" on the edge's card records `no`; a card edited after the edge's last write takes no press; `close` and `redraw` act only on the edge's own card of that requester; "🚫 Decline" closes a question card for an addressee and not for anyone else; "❓" records a `question` and leaves the card open.
- [ ] `tests/test_confirm.py` (EdgeCard): `request` sends a request and takes only an edge card naming its request and its bot; a record on a bot-drawn card does not confirm and is not spent; the edge down gives exit code 3 and deletes the request post.
- [ ] `tests/test_post.py` (Asks), `tests/test_waiting.py` (EdgeCard): a question goes through the edge and its card id is in the registry; a bot-drawn question card is not answered; two parts are redrawn by the edge; the "❓" button follows `ASK_BUTTON`; `--cancel` and the deadline go to the edge; the edge down refuses a question with code 3 and posts nothing; "🚫 Decline" closes the question with one `answer` event marked `declined` and no option, and the pin and the reminder take it as closed.
- [ ] `tests/test_link.py` (EdgeCards): an edge card of an own bot is not a message and its press reaches the role; one naming another bot is ignored.
- [ ] `tests/test_setup.py` (CardRights): default roles pass; a bot with `edit_others_posts` or `delete_others_posts` from a system, team or channel role fails, named.
- [ ] `tests/test_commands.py`: `/agent card` is open to `peer` only and absent from a person's help.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_edge tests.test_confirm tests.test_post tests.test_waiting tests.test_link tests.test_setup tests.test_commands -v` — the new cases fail on the current code, the existing ones stay green.

## 3. The edge publishes cards
- [ ] `/agent card` in the registry (design D1); `EDGE_CARD_SECRET` documented next to `EDGE_MASTER`; the request checks, the served-requests file, drawing with the existing templates and an edge-only button key, `aimost_card`, the answer `card <post id>` (design D2, D3).
- [ ] Presses only on its own card with the `edit_at` it wrote last; every edit of a card through the posts API, its `edit_at` kept (design D4).
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_edge tests.test_commands -v` — green.

## 4. The bridge asks for cards
- [ ] `confirm.request` and `verify` (design D3); `Poster.ask`, `cancel`, the waiting expiry and redraw through requests (design D5); a question refused with the edge down (Q2); the first line naming the role (Q1).
- [ ] `link.py` reads an edge card of an own bot as the bot's own post (delivery delta).
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_confirm tests.test_post tests.test_waiting tests.test_link tests.test_hooks -v` — green.

## 5. The "❓" and "🚫 Decline" buttons
- [ ] "🚫 Decline" on every question card: the record, the redraw, the `declined` answer event, closed in the registry (design D6a).
- [ ] `ASK_BUTTON=on` per connection, "❓" on both kinds of card; the dialog, the `question` record, the `question` event with the presser's weight; no reader of presses counts it (design D6).
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_edge tests.test_post tests.test_waiting -v` — green.

## 6. The setup check
- [ ] `aimost setup --check` reads every bot's system, team and channel roles and fails on `edit_others_posts` or `delete_others_posts` (design D4).
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_setup -v` — green.

## 7. On the disposable server
- [ ] `tests/test_edge_it.py` (EdgeCardsOnTheServer): a bot asks from its direct message and from a channel and the edge publishes; "❌ Cancel" records `no`; the bot's patch, update and delete of the card are refused (403); `ConfirmThroughEdge.test_owner_confirms` on the edge's card.
- Verify: `tests/integration/up.sh && AIMOST_IT=1 python3 -m unittest tests.test_edge_it -v` — green; `tests/integration/down.sh`.

## 8. Documents
- [ ] `SECURITY.md` and `docs/authority.md` section 7: the swapped-context hole and the option-number hole are closed; `docs/authority.md` section 4 and its sequence diagram show the card by the edge; the backlog line of 2026-12-07 about edge cards goes.
- [ ] At archive the deltas move into the canon; the version note says to update the bridge and the edge together.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary tests.test_prose_lines` — green.

## 9. Whole suite
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green.
