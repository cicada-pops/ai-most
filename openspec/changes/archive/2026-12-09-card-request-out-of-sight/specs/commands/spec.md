## MODIFIED Requirements

### Requirement: `/agent card` carries a bot's card request to the edge
The registry SHALL have `/agent card <request post id>`, an `edge` command open to `peer` only, so that a *[person](../../../../../docs/glossary.md#person)*'s `/agent help` does not list it; its handler is the *[card](../../../../../docs/glossary.md#card)* request of the *[edge](../../../../../docs/glossary.md#edge)* spec.
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL write the request post into the direct message of the role's *[bot](../../../../../docs/glossary.md#bot)* with the *[edge account](../../../../../docs/glossary.md#edge-account)*, with the place of the *card* in it, call the command there with that *bot* through the chat server's command API, naming the team, read the *card*'s id from the command's answer, and delete the request post.
No slash command is registered anew: the subcommand belongs to the existing `/agent`.

#### Scenario: a person calls it
- **WHEN** a person calls `/agent card <some post id>`
- **THEN** refused as not open to them, no *card*
Test: `tests/test_commands.py` (Registry.test_agent_card_is_for_bots_only)

#### Scenario: a bot asks from its direct message with the edge account
- **WHEN** a role's *bot* writes a request with the place of its direct message with the *[owner](../../../../../docs/glossary.md#owner)* into its direct message with the *edge account* and calls `/agent card <id>` there, naming the team
- **THEN** the chat server calls the *edge*, the *card* appears in the direct message with the *owner*, and the *bot* gets `card <post id>` back
Test: `tests/test_edge_it.py` (EdgeCardsOnTheServer.test_a_bot_asks_and_the_edge_publishes)
