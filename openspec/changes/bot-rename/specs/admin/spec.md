## ADDED Requirements

### Requirement: Renaming a bot keeps its account
`bot-rename` SHALL change the login of the asker's own bot in place — `PUT /bots/{id}` with the new `username`, and the new `display_name` only when the display name equals the old login — so that the bot keeps its user id, owner, tokens, posts, threads and channel memberships; `description` MUST NOT be sent.
The target SHALL be `{"username", "new_username"}`; ownership, [origin](../../../../../docs/glossary.md#origin) and the press SHALL follow `bot-delete`: "own" is checked against the server and never taken from the request, an origin `*` acts only on the asker's own bot, a person named in the list may also rename a bot of the edge owner, and the press SHALL count only by the bot's owner: a confirmer who is not the owner, pressing ✅ or ❌, is refused and spends neither the card's nonce nor the card, so the owner's press still works (the owner's own ❌ ends the card).
The dry run SHALL refuse, with a `refused` [journal](../../../../../docs/glossary.md#journal) line and no buttons: a person's account, a bot owned by someone else, a disabled bot ("enable it first"), a new name equal to the old one, a new name outside the server's username rule (1 to 64 of `a-z0-9._-`, not `all`, `channel`, `matterbot` or `system`), a new name any user or bot already holds, and a new name that does not start with the same `<p>-` as the old one, where `<p>` is the owner's login or a [bot prefix](../../../../../docs/glossary.md#bot-prefix) the owner holds; a bot whose name carries no such prefix SHALL be refused ("rename it with an admin token").
The only route of a bot to another prefix is `bot-prefix-rename` below, for all of the owner's bots under the old prefix at once; `bot-rename` never changes a prefix.
The dry run SHALL list the old and the new login, whether the display name changes, what stays (id, tokens, posts, threads, channels, owner), that old posts keep the text `@<old>`, and the [edge](../../../../../docs/glossary.md#edge)'s own settings that name the old login as residue for its admin.
After the patch the edge SHALL read again and record `done` only when `GET /users/{id}` answers the new login and `GET /users/username/<old>` answers 404 — not found.
A rollback within 24 h, once, SHALL rename the bot back to the old login and display name from the copy, and SHALL be refused, writing nothing, when the old login is held by anyone by then; the rollback post SHALL say that the owner's local state is moved back by `aimost bot rename <new> <old>`.
The rollback's press SHALL count only by the bot's owner, as the rename's press does. Test: `tests/test_admin.py` (BotRename), `tests/test_admin_it.py` (BotRename, on the disposable Mattermost) — NEW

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
Test: `tests/test_admin.py` (BotRename.test_rollback, BotRename.test_rollback_name_taken, BotRename.test_only_the_owner_presses_a_rollback) — NEW

### Requirement: A prefix rename moves all of an owner's bots by one press
`bot-prefix-rename` SHALL take `{"owner", "prefix", "new_prefix"}` and rename, by the patch and the read-back of `bot-rename`, every bot of the batch from `<prefix>-<rest>` to `<new_prefix>-<rest>`; the owner SHALL be the asker, or the edge owner for a person named in the list, and the press SHALL count only by that owner.
The edge SHALL derive the batch from the server and never take it from the request: every bot, enabled or disabled, whose owner id is the owner's and whose login starts with `<prefix>-`, except one under a longer prefix the owner holds, read by `GET /bots?include_deleted=true` page by page; a person's account, a bot of another owner and a shared bot MUST NOT be in it.
A disabled bot of the batch SHALL be renamed like an enabled one and stay disabled, and its pair SHALL carry the marker "disabled" on the card and in the journal line.
`new_prefix` SHALL be the owner's login, or a prefix whose holder (`prefix_holder`) is the owner, or the owner's latest executed claim not displaced (`active_prefix`), and SHALL NOT equal `prefix`; `prefix` itself needs no check, since only the owner's own bots move away from it.
The dry run SHALL refuse the whole batch, with a `refused` journal line, no buttons and no write, when it is empty, when `new_prefix` fails its check, or when any target login fails the server's username rule or is held by any user or bot other than the same bot; otherwise one [request card](../../../../../docs/glossary.md#request-card) with one ✅ SHALL list every `@<prefix>-<rest> → @<new_prefix>-<rest>` pair, the bots that stay and why, and the edge's own settings that name an old login as residue, and its fingerprint SHALL bind the pairs with the bot ids, so a batch changed between the card and the press is refused at the press.
The edge SHALL patch the pairs in the order of the old logins and write one journal line for the batch — `done n of n`, or `partial` with `done k of n` naming the pair that failed — with the pairs and ids in its data; a later request for the same prefixes SHALL name a pair whose bot already answers the new login with the same id as renamed earlier and rename the rest.
After the last pair the old prefix SHALL be held by nobody at once by the existing rule — a prefix is held while its claimant owns a live bot carrying it — with no hold period, and nothing SHALL be written for it; a later claim of it by any person SHALL proceed like a first claim.
A rollback within 24 h, once, SHALL rename every renamed pair back in the reverse order, and SHALL be refused as a whole, writing nothing, when any old login is held by anyone by then; the rollback post SHALL name `aimost bot rename --all <new_prefix> <prefix> --local --apply` for the owner's local state.
The rollback's press SHALL count only by the owner of the batch. Test: `tests/test_admin.py` (BotPrefixRename), `tests/test_admin_it.py` (BotPrefixRename, on the disposable Mattermost) — NEW

#### Scenario: one card for the whole batch
- **WHEN** ann, who claimed `pn`, asks to move her bots from `ep` to `pn`, owning @ep-review and @ep-deploy, and presses ✅
- **THEN** one card lists both pairs with one ✅; after the press both bots answer their new logins with their old ids, the journal holds one line "done 2 of 2", and ann's `ep` is held by nobody
Test: `tests/test_admin.py` (BotPrefixRename.test_one_card_whole_batch) — NEW

#### Scenario: a disabled bot moves with the batch
- **WHEN** ann owns @ep-review and a disabled @ep-old, and asks to move her bots from `ep` to `pn`
- **THEN** the batch is read with `include_deleted=true`; the card lists @ep-old → @pn-old marked "disabled" next to @ep-review → @pn-review; after the press @pn-old answers with its old id and is still disabled, the journal line says "done 2 of 2" with the marker, and no login under `ep-` is left to ann
Test: `tests/test_admin.py` (BotPrefixRename.test_disabled_bot_included) — NEW

#### Scenario: the old prefix is released at once
- **WHEN** ann's batch from `ep` to `pn` is done and bob calls `/bot prefix ep` a minute later
- **THEN** `prefix_holder("ep")` answers nobody and bob's claim proceeds like a first claim; no hold record exists for `ep`
Test: `tests/test_admin.py` (BotPrefixRename.test_old_prefix_released_at_once) — NEW

#### Scenario: refused as a whole
- **WHEN** @pn-review is a person's login, or `pn` is held by bob, or ann owns no bot under `ep-`, or the request moves bob's @ep-x
- **THEN** each is refused naming its reason, no buttons, a `refused` journal line, no bot patched; bob's @ep-x is never in ann's batch
Test: `tests/test_admin.py` (BotPrefixRename.test_refusals) — NEW

#### Scenario: a partial batch, asked again
- **WHEN** the patch of @ep-review failed after @ep-deploy was renamed, and ann asks again
- **THEN** the first journal line is `partial` "done 1 of 2"; the second card names @pn-deploy as renamed earlier and lists only @ep-review → @pn-review
Test: `tests/test_admin.py` (BotPrefixRename.test_partial_then_rest) — NEW

#### Scenario: the batch changed before the press
- **WHEN** ann creates @ep-new between the card and the press
- **THEN** the press is refused because the pairs no longer match the card, and nothing is patched
Test: `tests/test_admin.py` (BotPrefixRename.test_changed_before_press) — NEW

#### Scenario: roll back the batch
- **WHEN** ann asks for a rollback within 24 h
- **THEN** both bots answer their `ep-` logins again; when a person took @ep-deploy meanwhile, the rollback is refused naming them and neither bot is patched
Test: `tests/test_admin.py` (BotPrefixRename.test_rollback, BotPrefixRename.test_rollback_name_taken, BotPrefixRename.test_only_the_owner_presses_a_rollback) — NEW

## MODIFIED Requirements

### Requirement: A closed action list and an API path list
The edge SHALL execute only `posts-delete`, `system-messages-delete`, `sidebar-category`, `channel-member-add`, `channel-member-remove`, `bot-create`, `bot-enable`, `bot-delete`, `bot-rename`, `bot-prefix-rename` and rollbacks of their results.
Anything else, a post in a DM or group message, adding someone to a private channel (`channel-member-add`, the channels of `bot-create` — "ask a member of that channel"), enabling, retiring or renaming a bot whose owner is neither the person who asks nor — for a person named in the list — the edge owner (`EDGE_OWNER`; the owner field of a request does not count), a request whose origin is a bot, SHALL end in a refusal with a journal line and no write.
A request outside the list of API methods and paths SHALL be refused before sending; `permanent=true` only for the two delete actions; `PUT /bots/{id}` only for `bot-create`, `bot-rename`, `bot-prefix-rename` and their rollbacks; `GET /bots` with `include_deleted` only for `bot-prefix-rename` and its rollback.
`GET /bots/{id}` with `include_deleted` is also open to `bot-rename`, `bot-prefix-rename` and their rollbacks, to read the owner of the holder of a login.
Who may ask for what — `EDGE_ADMIN_ORIGINS` (`<action>=<origin>|…;…`, `*` for all), by default the edge owner only.
An origin `*` SHALL mean any person; asked through it, `bot-create` SHALL create a bot only with the asker as its owner, `bot-enable`, `bot-delete` and `bot-rename` SHALL act only on the asker's own bot, and `bot-prefix-rename` only on the asker's own bots.

#### Scenario: a request to grant roles
- **WHEN** a request has `action: role-grant`
- **THEN** "is not in the list", no buttons, a `refused` journal line
Test: `tests/test_admin.py` (Refusals.test_closed_list_and_form, Refusals.test_dm_private_channels_and_foreign_bots, Refusals.test_api_paths, Refusals.test_origins_setting)

#### Scenario: every person asks for their own bot
- **WHEN** `EDGE_ADMIN_ORIGINS=*=ann|carol;bot-create=*;bot-enable=*;bot-delete=*;bot-rename=*;bot-prefix-rename=*`, and a request from bob asks to retire or rename bob's bot or move bob's bots to bob's other prefix
- **THEN** the confirmation post comes; a request from bob for a bot of ann — `bot-create`, `bot-enable`, `bot-delete`, `bot-rename` or `bot-prefix-rename` with ann as the owner — is refused
Test: `tests/test_admin.py` (AnyPerson.test_retire_own_and_foreign, AnyPerson.test_rename_own_and_foreign, AnyPerson.test_prefix_rename_own_and_foreign) — NEW

#### Scenario: a bot patch outside the bot actions
- **WHEN** `bot-delete`, `channel-member-remove` or `sidebar-category` sends `PUT /bots/{id}`, or `bot-create` reads `GET /bots?include_deleted=true`
- **THEN** refused before sending: "outside the list"
Test: `tests/test_admin.py` (Refusals.test_api_paths) — NEW
