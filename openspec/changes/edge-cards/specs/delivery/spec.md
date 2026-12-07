## ADDED Requirements

### Requirement: An edge card is read as its requester's own post
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL read a post of the *[edge account](../../../../../docs/glossary.md#edge-account)* that carries `aimost_card` with a `requester` among its own *bots* as that *[bot](../../../../../docs/glossary.md#bot)*'s own question or confirmation post — for answers, cancellations, redraws and the registry — and MUST NOT route it as a message to any role.
A post of the *edge account* with `aimost_card` naming another *bot* SHALL be ignored, and a post of any other author that carries `aimost_card` SHALL be an ordinary post.

#### Scenario: the edge's card in the owner's direct message
- **WHEN** the *[edge](../../../../../docs/glossary.md#edge)* publishes a question *[card](../../../../../docs/glossary.md#card)* for the role's *bot* in the *[owner](../../../../../docs/glossary.md#owner)*'s direct message with that *bot*
- **THEN** no inbox gets a `message` for it, and a press on it reaches the role as an `answer`
Test: NEW — `tests/test_link.py` (EdgeCards.test_an_edge_card_is_not_a_message, EdgeCards.test_an_edge_card_of_another_bot_is_ignored)
