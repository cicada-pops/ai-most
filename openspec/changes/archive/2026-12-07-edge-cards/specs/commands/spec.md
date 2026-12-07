## ADDED Requirements

### Requirement: `/agent card` carries a bot's card request to the edge
The registry SHALL have `/agent card <request post id>`, an `edge` command open to `peer` only, so that a *[person](../../../../../docs/glossary.md#person)*'s `/agent help` does not list it; its handler is the *[card](../../../../../docs/glossary.md#card)* request of the *[edge](../../../../../docs/glossary.md#edge)* spec.
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL call it with the role's *[bot](../../../../../docs/glossary.md#bot)* through the chat server's command API, naming the team, in the channel of the request post, and SHALL read the *card*'s id from the command's answer.
No slash command is registered anew: the subcommand belongs to the existing `/agent`.

#### Scenario: a person calls it
- **WHEN** a person calls `/agent card <some post id>`
- **THEN** refused as not open to them, no *card*
Test: NEW — `tests/test_commands.py` (Registry.test_agent_card_is_for_bots_only)

#### Scenario: a bot calls it from its direct message
- **WHEN** a role's *bot* calls `/agent card <id>` in its direct message with the *[owner](../../../../../docs/glossary.md#owner)*, naming the team
- **THEN** the chat server calls the *edge*, and the *bot* gets `card <post id>` back
Test: NEW — `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_a_bot_asks_and_the_edge_publishes)
