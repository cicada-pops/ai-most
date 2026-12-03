## ADDED Requirements

### Requirement: Renaming a bot keeps its account
`bot-rename` SHALL change the login of the asker's own bot in place — `PUT /bots/{id}` with the new `username`, and the new `display_name` only when the display name equals the old login — so that the bot keeps its user id, owner, tokens, posts, threads and channel memberships; `description` MUST NOT be sent.
The target SHALL be `{"username", "new_username"}`; ownership, [origin](../../../../../docs/glossary.md#origin) and the press SHALL follow `bot-delete`: "own" is checked against the server and never taken from the request, an origin `*` acts only on the asker's own bot, a person named in the list may also rename a bot of the edge owner, and the press SHALL count only by the bot's owner.
The dry run SHALL refuse, with a `refused` [journal](../../../../../docs/glossary.md#journal) line and no buttons: a person's account, a bot owned by someone else, a disabled bot ("enable it first"), a new name equal to the old one, a new name outside the server's username rule (1 to 64 of `a-z0-9._-`, not `all`, `channel`, `matterbot` or `system`), a new name any user or bot already holds, and a new name that does not start with the same `<p>-` as the old one, where `<p>` is the owner's login or a [bot prefix](../../../../../docs/glossary.md#bot-prefix) the owner holds; a bot whose name carries no such prefix SHALL be refused ("rename it with an admin token").
The dry run SHALL list the old and the new login, whether the display name changes, what stays (id, tokens, posts, threads, channels, owner), that old posts keep the text `@<old>`, and the [edge](../../../../../docs/glossary.md#edge)'s own settings that name the old login as residue for its admin.
After the patch the edge SHALL read again and record `done` only when `GET /users/{id}` answers the new login and `GET /users/username/<old>` answers 404 — not found.
A rollback within 24 h, once, SHALL rename the bot back to the old login and display name from the copy, and SHALL be refused, writing nothing, when the old login is held by anyone by then; the rollback post SHALL say that the owner's local state is moved back by `aimost bot rename <new> <old>`. Test: `tests/test_admin.py` (BotRename), `tests/test_admin_it.py` (BotRename, on the disposable Mattermost) — NEW

#### Scenario: rename the asker's own bot
- **WHEN** ann asks to rename her bot @ann-ext-ai, display name `ann-ext-ai`, to @ann-ai-delegate, and presses ✅
- **THEN** the dry run lists both logins and "id, tokens, posts, threads, channels — stay"; after the press `GET /users/{id}` answers `ann-ai-delegate` with display name `ann-ai-delegate`, `GET /users/username/ann-ext-ai` answers 404, the description is unchanged, and the post reads "done 1 of 1"
Test: `tests/test_admin.py` (BotRename.test_rename_own) — NEW

#### Scenario: a display name the owner chose
- **WHEN** the bot's display name is `Delegate` and it is renamed
- **THEN** the patch carries no `display_name` and the display name stays `Delegate`
Test: `tests/test_admin.py` (BotRename.test_display_name_kept) — NEW

#### Scenario: refusals before the dry run
- **WHEN** a request renames bob's bot from ann, or a person's account, or a disabled bot, or to the same name, or to `channel`, or to a name a person holds, or from @ann-ext-ai to @bob-ext-ai, or a bot whose name carries no prefix of its owner
- **THEN** each is refused naming its reason, no buttons, a `refused` journal line, nothing patched
Test: `tests/test_admin.py` (BotRename.test_refusals) — NEW

#### Scenario: on a real server
- **WHEN** on the disposable Mattermost a bot with a live token, a post mentioning it and a channel membership is renamed through the edge
- **THEN** the same token answers `GET /users/me` with the new login, the bot is still a member of the channel, its post is unchanged, and whether a system post appeared is recorded
Test: `tests/test_admin_it.py` (BotRename.test_rename_on_a_real_server) — NEW

#### Scenario: roll back
- **WHEN** the owner asks for a rollback of the rename within 24 h
- **THEN** the bot answers its old login again; when the old login was taken meanwhile, the rollback is refused naming its holder and nothing is patched
Test: `tests/test_admin.py` (BotRename.test_rollback, BotRename.test_rollback_name_taken) — NEW

## MODIFIED Requirements

### Requirement: A closed action list and an API path list
The edge SHALL execute only `posts-delete`, `system-messages-delete`, `sidebar-category`, `channel-member-add`, `channel-member-remove`, `bot-create`, `bot-enable`, `bot-delete`, `bot-rename` and rollbacks of their results.
Anything else, a post in a DM or group message, adding someone to a private channel (`channel-member-add`, the channels of `bot-create` — "ask a member of that channel"), enabling, retiring or renaming a bot whose owner is neither the person who asks nor — for a person named in the list — the edge owner (`EDGE_OWNER`; the owner field of a request does not count), a request whose origin is a bot, SHALL end in a refusal with a journal line and no write.
A request outside the list of API methods and paths SHALL be refused before sending; `permanent=true` only for the two delete actions; `PUT /bots/{id}` only for `bot-create`, its rollback, `bot-rename` and its rollback.
Who may ask for what — `EDGE_ADMIN_ORIGINS` (`<action>=<origin>|…;…`, `*` for all), by default the edge owner only.
An origin `*` SHALL mean any person; asked through it, `bot-create` SHALL create a bot only with the asker as its owner, and `bot-enable`, `bot-delete` and `bot-rename` SHALL act only on the asker's own bot.

#### Scenario: a request to grant roles
- **WHEN** a request has `action: role-grant`
- **THEN** "is not in the list", no buttons, a `refused` journal line
Test: `tests/test_admin.py` (Refusals.test_closed_list_and_form, Refusals.test_dm_private_channels_and_foreign_bots, Refusals.test_api_paths, Refusals.test_origins_setting)

#### Scenario: every person asks for their own bot
- **WHEN** `EDGE_ADMIN_ORIGINS=*=ann|carol;bot-create=*;bot-enable=*;bot-delete=*;bot-rename=*`, and a request from bob asks to retire or rename bob's bot
- **THEN** the confirmation post comes; a request from bob for a bot of ann — `bot-create`, `bot-enable`, `bot-delete` or `bot-rename` — is refused
Test: `tests/test_admin.py` (AnyPerson.test_retire_own_and_foreign, AnyPerson.test_rename_own_and_foreign) — NEW

#### Scenario: a bot patch outside the bot actions
- **WHEN** `bot-delete`, `channel-member-remove` or `sidebar-category` sends `PUT /bots/{id}`
- **THEN** refused before sending: "outside the list"
Test: `tests/test_admin.py` (Refusals.test_api_paths) — NEW
