## MODIFIED Requirements

### Requirement: Renaming a bot keeps its account
`bot-rename` SHALL change the login of the asker's own bot in place — `PUT /bots/{id}` with the new `username`, and the new `display_name` only when the display name equals the old login — so that the bot keeps its user id, owner, tokens, posts, threads and channel memberships; `description` MUST NOT be sent.
The target SHALL be `{"username", "new_username"}` and MAY carry `"drop_prefix": true`; ownership, [origin](../../../../../docs/glossary.md#origin) and the press SHALL follow `bot-delete`: "own" is checked against the server and never taken from the request, an origin `*` acts only on the asker's own bot, a person named in the list may also rename a bot of the edge owner, and the press SHALL count only by the bot's owner: a confirmer who is not the owner, pressing ✅ or ❌, is refused and spends neither the card's nonce nor the card, so the owner's press still works (the owner's own ❌ ends the card).
The dry run SHALL refuse, with a `refused` [journal](../../../../../docs/glossary.md#journal) line and no buttons: a person's account, a bot owned by someone else, a disabled bot ("enable it first"), a new name equal to the old one, a new name outside the server's username rule (1 to 64 of `a-z0-9._-`, not `all`, `channel`, `matterbot` or `system`), a new name any user or bot already holds, and, without `drop_prefix`, a new name that does not start with the same `<p>-` as the old one, where `<p>` is the owner's login or a [bot prefix](../../../../../docs/glossary.md#bot-prefix) the owner holds; without `drop_prefix` a bot whose name carries no such prefix SHALL be refused ("rename it with an admin token").
Without `drop_prefix`, `bot-rename` never changes a prefix; the routes of a bot to another prefix are `bot-prefix-rename` below, for all of the owner's bots under the old prefix at once, and `drop_prefix`, which removes the prefix.
With `drop_prefix` the new name SHALL be exactly the old name without `<p>-`, where `<p>` is the longest such prefix of the old name that the owner's login or a prefix the owner holds supplies, and nothing else; a bot whose name carries no such prefix SHALL be refused with the reason "has no prefix to drop", which the requester reports with the exit code 10. The dry run of a drop SHALL also say that a mention of the old login reaches nobody afterwards, that the directory shows the bot as "shared" until it is built another way, and, when it is the owner's last live bot under a claimed prefix, that the claim is released at once; it SHALL name the count of live bots that keep the prefix.
The dry run SHALL list the old and the new login, whether the display name changes, what stays (id, tokens, posts, threads, channels, owner), that old posts keep the text `@<old>`, and the [edge](../../../../../docs/glossary.md#edge)'s own settings that name the old login as residue for its admin.
After the patch the edge SHALL read again and record `done` only when `GET /users/{id}` answers the new login and `GET /users/username/<old>` answers 404 — not found.
A rollback within 24 h, once, SHALL rename the bot back to the old login and display name from the copy, and SHALL be refused, writing nothing, when the old login is held by anyone by then; the rollback post SHALL say that the owner's local state is moved back by `aimost bot rename <new> <old>`, and for a drop that the bridge must be restarted to learn the login back and that `BOT_SERVICE`, if it names the login, is changed by hand.
The rollback's press SHALL count only by the bot's owner, as the rename's press does. Test: `tests/test_admin.py` (BotRename), `tests/test_admin_it.py` (BotRename, on the disposable Mattermost)

#### Scenario: rename the asker's own bot
- **WHEN** ann asks to rename her bot @ann-ext-ai, display name `ann-ext-ai`, to @ann-ai-delegate, and presses ✅
- **THEN** the dry run lists both logins and "id, tokens, posts, threads, channels — stay"; after the press `GET /users/{id}` answers `ann-ai-delegate` with display name `ann-ai-delegate`, `GET /users/username/ann-ext-ai` answers 404, the description is unchanged, and the post reads "done 1 of 1"
Test: `tests/test_admin.py` (BotRename.test_rename_own)

#### Scenario: a display name the owner chose
- **WHEN** the bot's display name is `Delegate` and it is renamed
- **THEN** the patch carries no `display_name` and the display name stays `Delegate`
Test: `tests/test_admin.py` (BotRename.test_display_name_kept)

#### Scenario: refusals before the dry run
- **WHEN** a request renames bob's bot from ann, or a person's account, or a disabled bot, or to the same name, or to `channel`, or to a name a person holds, or from @ann-ext-ai to @bob-ext-ai, or a bot whose name carries no prefix of its owner
- **THEN** each is refused naming its reason, no buttons, a `refused` journal line, nothing patched
Test: `tests/test_admin.py` (BotRename.test_refusals)

#### Scenario: on a real server
- **WHEN** on the disposable Mattermost a bot with a live token, a post mentioning it and a channel membership is renamed through the edge
- **THEN** the same token answers `GET /users/me` with the new login, the bot is still a member of the channel, its post is unchanged, and whether a system post appeared is recorded
Test: `tests/test_admin_it.py` (BotRename.test_rename_on_a_real_server)

#### Scenario: roll back
- **WHEN** the owner asks for a rollback of the rename within 24 h
- **THEN** the bot answers its old login again; when the old login was taken meanwhile, the rollback is refused naming its holder and nothing is patched
Test: `tests/test_admin.py` (BotRename.test_rollback, BotRename.test_rollback_name_taken, BotRename.test_only_the_owner_presses_a_rollback)

#### Scenario: drop the prefix of the asker's own bot
- **WHEN** ann asks with `drop_prefix` to rename her bot @ann-ai-most to @ai-most and presses ✅
- **THEN** the same id answers `ai-most`, `GET /users/username/ann-ai-most` answers 404, the token still answers `GET /users/me`, and the journal says `done`
Test: `tests/test_admin.py` (BotRename.test_drop_prefix)

#### Scenario: a drop takes the prefix off and nothing else
- **WHEN** a request with `drop_prefix` renames @ann-ai-most to @ann-ai-delegate or to `ai-most-2`, or a bot whose name carries no prefix of its owner, or to a bare name any user or bot holds, or an edge that does not know the field gets the same target
- **THEN** each is refused naming its reason, the bot with no prefix with "has no prefix to drop", no buttons, a `refused` journal line, nothing patched
Test: `tests/test_admin.py` (BotRename.test_drop_prefix_refusals)

#### Scenario: a drop of the last bot under a claimed prefix
- **WHEN** ann holds the claimed prefix `ep` with the one live bot @ep-review, and the drop of @ep-review is pressed
- **THEN** the dry run named the released claim, and afterwards another person's claim of `ep` proceeds like a first claim
Test: `tests/test_admin.py` (BotRename.test_drop_last_bot_frees_the_claim)

#### Scenario: roll back a drop
- **WHEN** the owner asks for a rollback of a drop within 24 h
- **THEN** the bot answers its prefixed login again and the post names the bridge restart
Test: `tests/test_admin.py` (BotRename.test_drop_prefix_rollback)

#### Scenario: a drop on a real server
- **WHEN** on the disposable Mattermost a bot with a live token and a channel membership drops its prefix through the edge
- **THEN** the same token answers the bare login and the membership stays
Test: `tests/test_admin_it.py` (BotRename.test_drop_prefix_on_a_real_server)
