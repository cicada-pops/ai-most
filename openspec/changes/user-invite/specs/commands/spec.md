## ADDED Requirements

### Requirement: `/user invite` is an edge command that forms an admin request
`/user invite <login> --email <address> --role member --channel <channel> [--channel …]` SHALL be an `edge` [command kind](../../../../../docs/glossary.md#command-kind) of the [trigger](../../../../../docs/glossary.md#trigger) `user`, open to `owner` and `person`, whose handler forms a `user-invite` admin request itself: the origin is the user the callback carried, the team is the team of the channel the command was typed in, and the answer to the caller says "recorded", the request's post id and that a confirmer has 15 minutes.
Every flag SHALL be required except `--channel`; a flag given twice other than `--channel`, an unknown flag and a missing value SHALL be answered with the usage line and record nothing.
`status`, `claim` and `help` as the first word followed by flags SHALL be answered that they are words of the command and not a login, and record nothing.
A well-formed command the executor refuses (a guest role, an address that is not one address, a reserved login, more than 10 channels) SHALL be answered with the reason and leave a `refused` journal line of the asker, which `/user invite status` lists.
A caller who is a bot SHALL be refused; a caller the origins list does not name SHALL be answered that inviting is not open to them.
Without the admin plugin the command SHALL answer that inviting is not set up on this server.
`/user invite status` SHALL list the caller's own requests (admin spec); `/user invite claim <request post id>` SHALL deliver the held [one-time password](../../../../../docs/glossary.md#one-time-password) to the confirmer who pressed, once (admin spec).
`/user help` and `/user invite help` SHALL list the subcommands the caller may use.

#### Scenario: a colleague asks for a person
- **WHEN** alice, named for `user-invite` in `EDGE_ADMIN_ORIGINS`, types `/user invite bob --email bob@example.org --role member --channel town-square` in a channel of team `it`
- **THEN** an ephemeral "recorded — request <id>", a card in the log channel naming alice as the asker, and nothing created yet
Test: `tests/test_commands.py` (UserInvite.test_the_command_forms_the_request) — NEW

#### Scenario: a malformed command
- **WHEN** a caller types `/user invite bob --role member` (no `--email`), or `--role admin`
- **THEN** the usage line, no request recorded, no journal line of an order; for `--role guest` the answer says guest accounts are not offered on this server
Test: `tests/test_commands.py` (UserInvite.test_usage_and_refusals, UserInvite.test_every_refusal_of_the_command_is_a_journal_line, UserInvite.test_the_words_of_the_command_are_not_logins), `tests/test_admin_it.py` (UserInvite.test_probe_the_login_rule) — NEW

#### Scenario: a bot types the command
- **WHEN** a bot calls `/user invite …` through the slash command endpoint
- **THEN** refused: a request comes from a person; no card
Test: `tests/test_commands.py` (UserInvite.test_a_bot_cannot_ask) — NEW

#### Scenario: no session is needed
- **WHEN** no bridge or session of any machine is running and a person walks `/user invite` from the call to the press and the claim
- **THEN** every answer to the asker and the confirmer is posted by the edge's code
Test: `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server, with no bridge process) — NEW
