## ADDED Requirements

### Requirement: `/user invite` is an edge command that forms an admin request
`/user invite <login> --email <address> --role member|guest --channel <channel> [--channel …]` SHALL be an `edge` [command kind](../../../../../docs/glossary.md#command-kind) of the [trigger](../../../../../docs/glossary.md#trigger) `user`, open to `owner` and `person`, whose handler forms a `user-invite` admin request itself: the origin is the user the callback carried, the team is the team of the channel the command was typed in, and the answer to the caller says "recorded", the request's post id and that a confirmer has 15 minutes.
Every flag SHALL be required except `--channel` for a member; a flag given twice other than `--channel`, an unknown flag and a missing value SHALL be answered with the usage line and record nothing.
A caller who is a bot SHALL be refused; a caller the origins list does not name SHALL be answered that inviting is not open to them.
Without the admin plugin the command SHALL answer that inviting is not set up on this server.
`/user invite status` SHALL list the caller's own requests (admin spec); `/user invite claim <request post id>` SHALL deliver the held one-time password to the confirmer who pressed, once (admin spec).
`/user help` and `/user invite help` SHALL list the subcommands the caller may use.

#### Scenario: a colleague asks for a person
- **WHEN** alice, named for `user-invite` in `EDGE_ADMIN_ORIGINS`, types `/user invite bob --email bob@example.org --role guest --channel town-square` in a channel of team `it`
- **THEN** an ephemeral "recorded — request <id>", a card in the log channel naming alice as the asker, and nothing created yet
Test: `tests/test_commands.py` (UserInvite.test_the_command_forms_the_request) — NEW

#### Scenario: a malformed command
- **WHEN** a caller types `/user invite bob --role member` (no `--email`), or `--role admin`
- **THEN** the usage line, no request recorded, no journal line of an order
Test: `tests/test_commands.py` (UserInvite.test_usage_and_refusals) — NEW

#### Scenario: a bot types the command
- **WHEN** a bot calls `/user invite …` through the slash command endpoint
- **THEN** refused: a request comes from a person; no card
Test: `tests/test_commands.py` (UserInvite.test_a_bot_cannot_ask) — NEW

#### Scenario: no session is needed
- **WHEN** no bridge or session of any machine is running and a person walks `/user invite` from the call to the press and the claim
- **THEN** every answer to the asker and the confirmer is posted by the edge's code
Test: `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server, with no bridge process) — NEW
