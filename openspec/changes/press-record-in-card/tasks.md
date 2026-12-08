# Tasks — a press record in the card

## 1. Red tests first
- [x] `tests/test_edge.py`: `PressRecords.test_a_record_in_the_card_when_posts_are_off`, `PressRecords.test_a_pin_press_is_posted_with_posts_off`.
- [x] `tests/test_attest.py`: `Records.test_a_press_list_on_a_bot_post_is_not_a_record`.
- [x] `tests/test_confirm.py`: `RequestAttested.test_a_record_in_the_card_confirms`.
- [x] `tests/test_edge_it.py`: `RealEdge.test_a_press_without_a_record_post` on the disposable server.
- Verify: the new tests fail on main.

## 2. The edge
- [x] `EDGE_PRESS_POSTS` read at start; `record_press` writes the entry into `aimost_presses` in the patch that shows the choice; the pin's presses keep the post.
- [x] concurrent presses on one card do not lose an entry: the edge serves one request at a time (`HTTPServer`, no threading mixin), and every write to a card goes through that server, so no lock is needed; the props are read fresh at each press.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_edge` — green.

## 3. The bridge
- [x] `attest.records` / `presses`: the entries of an edge card's own list beside the record posts, with ids `<card>:<n>`.
- [x] `link.py`: a new entry in a card is handled as a record post is today (the "❓" question included); `confirm.py`: record ids of both shapes.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green; `AIMOST_IT=1` the edge suite green.

## 4. Documents
- [x] `docs/authority.md`: where a press record lives, the setting and its order of rollout (bridge and edge first, then `off`).
- [x] the edge's settings list (the docstring of `src/aimost/edge.py`): `EDGE_PRESS_POSTS`.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary` — green.
