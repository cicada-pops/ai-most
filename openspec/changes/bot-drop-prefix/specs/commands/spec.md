## MODIFIED Requirements

### Requirement: A claimed bot prefix replaces the login in future bot names
When the caller of `/bot add` holds a confirmed [bot prefix](../../../../../docs/glossary.md#bot-prefix) claim, the bot SHALL be named `<prefix>-<role>` — the prefix being the caller's latest confirmed claim — and the recording answer SHALL echo the full name the bot will get; with no claim the name stays `<caller login>-<role>`.
A claim or a later re-claim MUST NOT by itself change the name of any live bot.
The owner's live bots move to a new prefix only by the prefix rename (status spec, "The owner moves all their bots to a new prefix in one operation"; admin spec, `bot-prefix-rename`) — every bot of the owner under the old prefix by one operation, never one by one; no other command renames bots across prefixes — the one other change of a login is `aimost bot rename <role> --drop-prefix` (status spec), which removes a prefix from one bot and renames it to no prefix.
Once the last of them moved, the old prefix SHALL be held by nobody at once — no hold period — even though mentions of the old logins may then reach a bot of whoever claims it next.

#### Scenario: the handle is what was promised
- **WHEN** a person whose `ep` claim is confirmed calls `/bot add review "code review help"`
- **THEN** the card and the creation create `@ep-review`, and the ephemeral recording answer already named that full name
Test: `tests/test_commands.py` (BotPrefix, name resolution)

#### Scenario: rebranding moves forward, never sideways
- **WHEN** the holder of `ep` claims `pn` and orders `pn-review` while `ep-review` is still alive
- **THEN** only `pn-review` gets the new name, `@ep-review` is untouched, and `ep` stays held while that bot lives
Test: `tests/test_commands.py` (BotPrefix, name resolution and holding)

#### Scenario: the owner moves the rest, and the old prefix is free
- **WHEN** the holder of `ep` claimed `pn` and moved all their bots by the prefix rename, so no live bot of theirs is named `ep-…`
- **THEN** `ep` is held by nobody at once, with no hold period, and another person's `/bot prefix ep` right after proceeds like any first claim, while the mover's next `/bot add` still names `@pn-<role>`
Test: `tests/test_commands.py` (BotPrefix.test_free_after_prefix_rename)

#### Scenario: the owner drops the prefix of the last bot, and the prefix is free
- **WHEN** the holder of `ep` has one live bot @ep-review and drops its prefix, so no live bot of theirs is named `ep-…`
- **THEN** `ep` is held by nobody at once, and another person's `/bot prefix ep` right after proceeds like any first claim
Test: `tests/test_admin.py` (BotRename.test_drop_last_bot_frees_the_claim)
