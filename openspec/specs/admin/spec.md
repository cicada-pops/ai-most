# admin Specification

## Purpose
[Admin actions](../../../docs/glossary.md#admin-action) in the chat — deleting posts, system messages, sidebar categories for people, channel members, role bots — without an admin password or token on any owner's machine.
A role only ASKS for an action; the edge on the chat server (already a system admin) makes a dry run, posts the plan with buttons, and executes only after a confirmer's press on that post.
It is the optional built-in plugin `aimost_admin` (off unless `AIMOST_PLUGINS=admin` / `PLUGINS=admin`).

Upstream: the working version's `chat-admin` role (after the D8 freeze point), ported with its company-specific parts as settings (D18).

## Requirements

### Requirement: The edge executes, the owner's machine only asks
Admin actions SHALL be executed only by the edge with its own bot.
The chat address, the confirmers and the admin button secret SHALL come from the edge's environment (`EDGE_ADMIN_SECRET`, `EDGE_ADMIN_CONFIRMERS`), never from the caller's settings.
`aimost admin request --spec <file>|-` SHALL check the form by the same rules as the edge, post the request with props `<prefix>_admin` {action, target, why, origin} as the admin role's bot into the log channel, and call `/<command> <post id>` with that bot (`AIMOST_ADMIN_COMMAND`, default `admin`).

#### Scenario: a request from the owner's machine
- **WHEN** the admin role posts a request and calls the command
- **THEN** the edge posts a dry run with buttons; nothing is executed on the owner's machine
Test: `tests/test_admin.py` (Flow, Requester.test_form_and_send)

### Requirement: The confirmer's press on its own post decides
The confirmation post SHALL show the plan first (channels and people by name, counts, the first targets), then the rollback or **irreversible**, the fingerprint (sha256 of the normalized target and what it resolved to), who asks and why (one line in code).
Its buttons SHALL be signed with `EDGE_ADMIN_SECRET`, which MUST differ from every other edge key.
Execution SHALL happen only on a press by a confirmer, on that very post (its fingerprint and nonce equal the button's), within 15 minutes, once, and only if a second dry run gives the same fingerprint.
A press after the window SHALL be refused with a journal line, and the post SHALL say so in the thread: the buttons come off, "⌛ the deadline has passed" is appended.
Only the admin role's bot (`EDGE_ADMIN_REQUESTER`) calls the command, with the command token (`EDGE_ADMIN_CMD_TOKEN`); the request and the confirmation live in the private log channel (`EDGE_ADMIN_LOG_CHANNEL`).

#### Scenario: the request changed after the post
- **WHEN** the targets changed after the dry run, then the confirmer presses
- **THEN** "the fingerprint does not match", nothing is touched
#### Scenario: a press after the window
- **WHEN** the confirmer presses 16 minutes after the post
- **THEN** an ephemeral refusal, a `refused` journal line, and the post loses its buttons with "⌛ the deadline has passed"

Test: `tests/test_admin.py` (Refusals.test_press_checks, Refusals.test_who_calls_and_where, Refusals.test_old_press_and_no, Refusals.test_secret_must_be_its_own, TwoStep.test_expired_press)

### Requirement: A copy before, a check after, a rollback
Before writing, the edge SHALL save what changes into its state (`EDGE_ADMIN_STATE`); deleting posts — the copy first, no copy — no delete, permanently afterwards, no rollback ("irreversible"); the posts of the log channel and of the edge are never deleted.
After writing it SHALL check by reading again and record `done` / `partial N of M` / `error` in the post, the journal and the log channel.
A rollback SHALL go the same way, within 24 h, once, never into a private channel, and remove only what the edge added (a person's own categories and channels stay).
A failure midway SHALL still record the result and the rollback data of what was done; without the `started` journal line nothing starts.

A failed delete SHALL carry the first API error (status, error id, message; the status alone when the body is not JSON) into the `partial` line and the edge log.
The dry run of a permanent delete SHALL be refused while `ServiceSettings.EnableAPIPostDeletion` is off (the server would answer 501 to every delete), and SHALL say so in the confirmation post when the setting could not be read.

Test: `tests/test_admin.py` (DeletionRefusal)

#### Scenario: delete 3 posts
- **WHEN** a request to delete a root (with a reply) and another post, the confirmer presses
- **THEN** the post says **irreversible** before the press; the copy of 3 posts is in the state; all 3 are gone; "done 3 of 3"
Test: `tests/test_admin.py` (Flow, Refusals.test_rollback_limits, Refusals.test_audit_posts_are_not_deleted)

### Requirement: Role bots through the edge
Without an admin token, `aimost bot add` SHALL ask for `bot-create` (bot owner — `--owner` or the connection's `OWNER`) or, with `--enable`, for `bot-enable`; for a person's bot (`--owner`) nobody issues a token — they take it with `/bot-token`, put it into the token file (0600) and run `aimost bot add <role> --admit`.
`--enable --owner` SHALL be refused.
With `--wait` the same command SHALL, after posting the request, poll the edge's confirmation post until the edge marks it executed or refused (`--timeout`, default the confirmation window); on an executed own `bot-create` it SHALL claim the held token, write the token file (0600), admit the role to `SESSIONS`, restart the bridge and answer with the checked bot's login; on a refusal or an expiry nothing is written.
Without `--wait` the command SHALL post the request and exit as before.

#### Scenario: the role's bot is disabled
- **WHEN** `aimost bot add <role> --enable` and the confirmer presses
- **THEN** its live tokens are revoked first, the bot is enabled; then `/bot-token` and `--admit`

#### Scenario: one command end to end
- **WHEN** `aimost bot add janitor --desc "…" --wait`, the confirmer presses ✅, and the requester claims
- **THEN** the token file exists 0600, the role is in `SESSIONS`, the bridge restarted, the token answers `/users/me`
Test: `tests/test_admin.py` (Flow.test_bot_create_and_enable, Requester.test_bot_add_without_an_admin_token_asks, Requester.test_wait_claims_and_self_configures, Requester.test_wait_expired_writes_nothing), `tests/test_botadmin.py`

### Requirement: A closed action list and an API path list
The edge SHALL execute only `posts-delete`, `system-messages-delete`, `sidebar-category`, `channel-member-add`, `channel-member-remove`, `bot-create`, `bot-enable`, `bot-delete`, `bot-rename`, `bot-prefix-rename`, `user-invite` and rollbacks of their results (`user-invite` has none).
Anything else, a post in a DM or group message, adding someone to a private channel (`channel-member-add`, the channels of `bot-create` — "ask a member of that channel"), enabling, retiring or renaming a bot whose bot owner is neither the person who asks nor — for a person named in the list — the [edge owner](../../../docs/glossary.md#edge-owner) (`EDGE_OWNER`; the `owner` field of a request does not count), a request whose origin is a bot, SHALL end in a refusal with a journal line and no write.
A request outside the list of API methods and paths SHALL be refused before sending; `permanent=true` only for the two delete actions; `PUT /bots/{id}` only for `bot-create`, `bot-rename`, `bot-prefix-rename` and their rollbacks; `GET /bots` with `include_deleted` only for `bot-prefix-rename` and its rollback; `POST /users` also for `user-invite`, and the paths of an invitation only for `user-invite` ("An invitation touches only its own paths").
`GET /bots/{id}` with `include_deleted` is also open to `bot-rename`, `bot-prefix-rename` and their rollbacks, to read the owner of the holder of a login.
Who may ask for what — `EDGE_ADMIN_ORIGINS` (`<action>=<origin>|…;…`, `*` for all), by default the edge owner only.
An origin `*` SHALL mean any person, except for `user-invite`, which refuses it; asked through it, `bot-create` SHALL create a bot only with the asker as its bot owner, `bot-enable`, `bot-delete` and `bot-rename` SHALL act only on the asker's own bot, and `bot-prefix-rename` only on the asker's own bots.

#### Scenario: a request to grant roles
- **WHEN** a request has `action: role-grant`
- **THEN** "is not in the list", no buttons, a `refused` journal line
Test: `tests/test_admin.py` (Refusals.test_closed_list_and_form, Refusals.test_dm_private_channels_and_foreign_bots, Refusals.test_api_paths, Refusals.test_origins_setting)

#### Scenario: every person asks for their own bot
- **WHEN** `EDGE_ADMIN_ORIGINS=*=ann|carol;bot-create=*;bot-enable=*;bot-delete=*;bot-rename=*;bot-prefix-rename=*`, and a request from bob asks to retire or rename bob's bot or move bob's bots to bob's other prefix
- **THEN** the confirmation post comes; a request from bob for a bot of ann — `bot-create`, `bot-enable`, `bot-delete`, `bot-rename` or `bot-prefix-rename` with ann as the owner — is refused
Test: `tests/test_admin.py` (AnyPerson.test_retire_own_and_foreign, AnyPerson.test_rename_own_and_foreign, AnyPerson.test_prefix_rename_own_and_foreign)

#### Scenario: a bot patch outside the bot actions
- **WHEN** `bot-delete`, `channel-member-remove` or `sidebar-category` sends `PUT /bots/{id}`, or `bot-create` reads `GET /bots?include_deleted=true`
- **THEN** refused before sending: "outside the list"
Test: `tests/test_admin.py` (Refusals.test_api_paths)

#### Scenario: an invitation asked for through the any-person origin
- **WHEN** `EDGE_ADMIN_ORIGINS=*=alice;user-invite=*` is set and a request for `user-invite` is formed
- **THEN** the edge answers that `user-invite` does not accept the origin `*`, and no card is posted
Test: `tests/test_admin.py` (UserInvite.test_any_person_origin_is_refused)

### Requirement: Retiring a bot revokes its tokens first
`bot-delete` SHALL retire the asker's own bot as the server itself deletes bots — `POST /bots/{id}/disable` (Mattermost 12 has no delete endpoint over REST): the bot's live tokens SHALL be revoked before disabling and re-checked, since the server leaves them active and they would work again after an enable.
The account and its posts SHALL stay.
A rollback SHALL enable the bot back within 24 h but MUST NOT bring the tokens back — the bot owner takes a new one with `/bot-token`; the confirmation post and the rollback post SHALL say so.
The press SHALL count only by the bot owner, as with `bot-enable`.

#### Scenario: retire and roll back
- **WHEN** a request retires ann's bot with two live tokens, the owner presses, and later asks for a rollback
- **THEN** the dry run lists the bot, "Live tokens: 2 — revoked", the press revokes both and disables the bot (`include_deleted` shows `delete_at`), the posts of the bot are untouched; the rollback enables the bot, the tokens stay revoked and the post says the owner takes a new one with `/bot-token`
NEW. Test: `tests/test_admin.py` (BotDelete.test_retire_and_rollback)

#### Scenario: a retired bot is not retired twice
- **WHEN** a request retires a bot that is already disabled
- **THEN** "already retired", no buttons
NEW. Test: `tests/test_admin.py` (BotDelete.test_already_retired)

### Requirement: A confirmed self-create holds its token for the requester once
After a confirmed `bot-create` that creates a new bot whose bot owner is the request's origin (a self-request; not `--owner`), the edge SHALL issue the bot's token and hold it once for the requester in its own state (0600): the value SHALL appear in no journal line and in no chat post.
The holder SHALL be delivered only by the `/admin claim` command, only to the bot that sent that request post, only once, and only within the confirmation window; a second claim, a foreign caller or a late one SHALL be refused with a journal line naming the request, never the value.
When the window passes unclaimed the held token SHALL be revoked and removed; `/bot-token` stays the person's way afterwards.

#### Scenario: the requester claims its token
- **WHEN** a `bot-create` request from the `admin` bot was confirmed and that bot calls `/admin claim <request post id>`
- **THEN** the command response (visible to that caller only) carries the token once; a second claim is refused

#### Scenario: a person cannot claim
- **WHEN** a human types the claim command, or the caller is not the requester's bot
- **THEN** a refusal in the response text; the token stays held, no post appears

#### Scenario: nobody claims in time
- **WHEN** the confirmation window passes after a confirmed create with no claim
- **THEN** the held token is revoked and removed; a later claim says "expired", `/bot-token` still works
Test: `tests/test_admin.py` (Claim.test_held_once_for_the_requester, Claim.test_claim_once_and_author), `tests/test_admin_it.py` (the same chain over the disposable real Mattermost)

### Requirement: bot-create makes a bot through a throwaway account
`bot-create` SHALL create the login as an ordinary account (`POST /users`: the login, e-mail `<login>@bots.<host of ServiceSettings.SiteURL>`, fallback `bots.invalid`, a generated password used once and never stored, `disable_welcome_email`), convert it to a bot (`POST /users/<id>/convert_to_bot`), then set the display name and description (`PUT /bots/<id>`) and assign, team and channels as before.
`POST /bots` is not called and not in the path list: Mattermost refuses it for a bot session regardless of roles, and the edge is a bot session.
The plan and the fingerprint cover the e-mail; the confirmation post shows it.

#### Scenario: a confirmed create makes a bot without POST /bots
- **WHEN** the confirmer presses the confirmation of a `bot-create`
- **THEN** the login exists as a bot with that owner, name and channels, and the calls contain no `POST /bots`
Test: `tests/test_admin.py` (TwoStep.test_create_is_two_step)

#### Scenario: a failure before the conversion rolls the user back
- **WHEN** the conversion to a bot fails midway
- **THEN** the result says "failure midway", the undo data names the half-made user, and the rollback removes that user instead of disabling a bot
Test: `tests/test_admin.py` (TwoStep.test_half_made_rollback)

### Requirement: The edge proves its admin rights at start
With the admin plugin enabled, the edge SHALL check its token against an endpoint that needs `manage_system` (`GET /config`) before it listens; a refusal stops the start with that reason (`aimost edge check` prints the same).

#### Scenario: the token cannot manage the system
- **WHEN** `GET /config` answers 403
- **THEN** the edge does not start: "…no rights to manage the system…"
Test: `tests/test_admin.py` (TwoStep.test_startup_check)

### Requirement: A command-formed request carries the server's caller
When the [edge](../../../docs/glossary.md#edge) forms an admin request itself from a slash command, the request's [origin](../../../docs/glossary.md#origin) SHALL be the user the command callback carried — never a field sent by a client.
The `EDGE_ADMIN_ORIGINS` check, the [confirmers](../../../docs/glossary.md#confirmer), the fingerprint and the window SHALL apply to such a request unchanged.
A client-sent request keeps today's rules; its exit-2 path (no bot of the admin role on the machine) SHALL name `/bot add` as the way for a person without a bot.

#### Scenario: the asker cannot be chosen
- **WHEN** a `/bot add` request reaches the executor
- **THEN** origin and owner are the same server-verified login and the «only for the person who asks» check passes by construction; nothing in the request body was taken from a client file
Test: `tests/test_commands.py` (BotAdd asserts the executor sees origin == caller)

### Requirement: A created bot is announced to its owner by the edge
After executing a `bot-create` that was formed from `/bot add`, the edge SHALL open a direct message to the new bot's bot owner from its own bot: the bot exists, the person is its bot owner, `/bot-token <name>` gives the key, and one line says how they add the bot to a channel (the bot joins none by itself).
The post MUST NOT carry the token or any secret.
The [journal](../../../docs/glossary.md#journal) line stays as for any executed action; a failed DM is logged and does not undo the creation.

#### Scenario: the person learns the fact from code
- **WHEN** the confirmer's ✅ executed a command-formed `bot-create`
- **THEN** the owner's DM arrives from the edge naming `/bot-token <name>`, with no session turn anywhere after the press
Test: `tests/test_admin.py`, `tests/integration/`

### Requirement: A bot prefix claim is a command-formed request bound in the journal
A confirmed bot prefix claim SHALL be recorded in the edge journal with the claimant's user id, the token and the state transitions (recorded, confirmed, claimed, refused), and it SHALL carry the caller's id from the command callback — never a client-declared field.
The card for a claim SHALL name the claimant and the token, travel the same window, fingerprint and confirmer checks as any admin request, and every answer to the claimant on this path SHALL be posted by the [edge](../../../docs/glossary.md#edge)'s code.

#### Scenario: every bridge is down
- **WHEN** no bridge or session of any machine is running, the edge is up, and a person walks `/bot prefix` from the call to a confirmed claim and then orders a bot under it
- **THEN** recording, confirmation, the claim answer and the order's recording answer all arrive — no session turn was needed
Test: `tests/test_admin.py` (the chain with no bridge process, BotPrefix); `tests/integration/` (disposable server, bridge never started)
### Requirement: Renaming a bot keeps its account
`bot-rename` SHALL change the login of the asker's own bot in place — `PUT /bots/{id}` with the new `username`, and the new `display_name` only when the display name equals the old login — so that the bot keeps its user id, bot owner, tokens, posts, threads and channel memberships; `description` MUST NOT be sent.
The target SHALL be `{"username", "new_username"}` and MAY carry `"drop_prefix": true`; ownership, [origin](../../../docs/glossary.md#origin) and the press SHALL follow `bot-delete`: "own" is checked against the server and never taken from the request, an origin `*` acts only on the asker's own bot, a person named in the list may also rename a bot of the edge owner, and the press SHALL count only by the bot owner: a confirmer who is not the bot owner, pressing ✅ or ❌, is refused and spends neither the card's nonce nor the card, so the bot owner's press still works (the bot owner's own ❌ ends the card).
The dry run SHALL refuse, with a `refused` [journal](../../../docs/glossary.md#journal) line and no buttons: a person's account, a bot owned by someone else, a disabled bot ("enable it first"), a new name equal to the old one, a new name outside the server's username rule (1 to 64 of `a-z0-9._-`, not `all`, `channel`, `matterbot` or `system`), a new name any user or bot already holds, and, without `drop_prefix`, a new name that does not start with the same `<p>-` as the old one, where `<p>` is the bot owner's login or a [bot prefix](../../../docs/glossary.md#bot-prefix) the bot owner holds; without `drop_prefix` a bot whose name carries no such prefix SHALL be refused ("rename it with an admin token").
Without `drop_prefix`, `bot-rename` never changes a prefix; the routes of a bot to another prefix are `bot-prefix-rename` below, for all of the bot owner's bots under the old prefix at once, and `drop_prefix`, which removes the prefix.
With `drop_prefix` the new name SHALL be exactly the old name without `<p>-`, where `<p>` is the longest such prefix of the old name that the bot owner's login or a prefix the bot owner holds supplies, and nothing else; a bot whose name carries no such prefix SHALL be refused with the reason "has no prefix to drop", which the requester reports with the exit code 10. The dry run of a drop SHALL also say that a mention of the old login reaches nobody afterwards, that the directory shows the bot as "shared" until it is built another way, and, when it is the bot owner's last live bot under a claimed prefix, that the claim is released at once; it SHALL name the count of live bots that keep the prefix.
The dry run SHALL list the old and the new login, whether the display name changes, what stays (id, tokens, posts, threads, channels, bot owner), that old posts keep the text `@<old>`, and the [edge](../../../docs/glossary.md#edge)'s own settings that name the old login as residue for its admin.
After the patch the edge SHALL read again and record `done` only when `GET /users/{id}` answers the new login and `GET /users/username/<old>` answers 404 — not found.
A rollback within 24 h, once, SHALL rename the bot back to the old login and display name from the copy, and SHALL be refused, writing nothing, when the old login is held by anyone by then; the rollback post SHALL say that the bot owner's local state is moved back by `aimost bot rename <new> <old>`, and for a drop that the bridge must be restarted to learn the login back and that `BOT_SERVICE`, if it names the login, is changed by hand.
The rollback's press SHALL count only by the bot owner, as the rename's press does. Test: `tests/test_admin.py` (BotRename), `tests/test_admin_it.py` (BotRename, on the disposable Mattermost)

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
- **WHEN** a request with `drop_prefix` renames @ann-ai-most to @ann-ai-delegate or to `ai-most-2`, or a bot whose name carries no prefix of its bot owner, or to a bare name any user or bot holds, or an edge that does not know the field gets the same target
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

### Requirement: A prefix rename moves all of an owner's bots by one press
`bot-prefix-rename` SHALL take `{"owner", "prefix", "new_prefix"}` and rename, by the patch and the read-back of `bot-rename`, every bot of the batch from `<prefix>-<rest>` to `<new_prefix>-<rest>`; the target's `owner` — the bot owner of the batch — SHALL be the asker, or the edge owner for a person named in the list, and the press SHALL count only by that person.
The edge SHALL derive the batch from the server and never take it from the request: every bot, enabled or disabled, whose `owner_id` is that bot owner's and whose login starts with `<prefix>-`, except one under a longer prefix that bot owner holds, read by `GET /bots?include_deleted=true` page by page; a person's account, a bot of another bot owner and a shared bot MUST NOT be in it.
A disabled bot of the batch SHALL be renamed like an enabled one and stay disabled, and its pair SHALL carry the marker "disabled" on the card and in the journal line.
`new_prefix` SHALL be the bot owner's login, or a prefix whose holder (`prefix_holder`) is the bot owner, or the bot owner's latest executed claim not displaced (`active_prefix`), and SHALL NOT equal `prefix`; `prefix` itself needs no check, since only the bot owner's own bots move away from it.
The dry run SHALL refuse the whole batch, with a `refused` journal line, no buttons and no write, when it is empty, when `new_prefix` fails its check, or when any target login fails the server's username rule or is held by any user or bot other than the same bot; otherwise one [request card](../../../docs/glossary.md#request-card) with one ✅ SHALL list every `@<prefix>-<rest> → @<new_prefix>-<rest>` pair, the bots that stay and why, and the edge's own settings that name an old login as residue, and its fingerprint SHALL bind the pairs with the bot ids, so a batch changed between the card and the press is refused at the press.
The edge SHALL patch the pairs in the order of the old logins and write one journal line for the batch — `done n of n`, or `partial` with `done k of n` naming the pair that failed — with the pairs and ids in its data; a later request for the same prefixes SHALL name a pair whose bot already answers the new login with the same id as renamed earlier and rename the rest.
After the last pair the old prefix SHALL be held by nobody at once by the existing rule — a prefix is held while its claimant owns a live bot carrying it — with no hold period, and nothing SHALL be written for it; a later claim of it by any person SHALL proceed like a first claim.
A rollback within 24 h, once, SHALL rename every renamed pair back in the reverse order, and SHALL be refused as a whole, writing nothing, when any old login is held by anyone by then; the rollback post SHALL name `aimost bot rename --all <new_prefix> <prefix> --local --apply` for the owner's local state.
The rollback's press SHALL count only by the owner of the batch. Test: `tests/test_admin.py` (BotPrefixRename), `tests/test_admin_it.py` (BotPrefixRename, on the disposable Mattermost)

#### Scenario: one card for the whole batch
- **WHEN** ann, who claimed `pn`, asks to move her bots from `ep` to `pn`, owning @ep-review and @ep-deploy, and presses ✅
- **THEN** one card lists both pairs with one ✅; after the press both bots answer their new logins with their old ids, the journal holds one line "done 2 of 2", and ann's `ep` is held by nobody
Test: `tests/test_admin.py` (BotPrefixRename.test_one_card_whole_batch)

#### Scenario: a disabled bot moves with the batch
- **WHEN** ann owns @ep-review and a disabled @ep-old, and asks to move her bots from `ep` to `pn`
- **THEN** the batch is read with `include_deleted=true`; the card lists @ep-old → @pn-old marked "disabled" next to @ep-review → @pn-review; after the press @pn-old answers with its old id and is still disabled, the journal line says "done 2 of 2" with the marker, and no login under `ep-` is left to ann
Test: `tests/test_admin.py` (BotPrefixRename.test_disabled_bot_included)

#### Scenario: the old prefix is released at once
- **WHEN** ann's batch from `ep` to `pn` is done and bob calls `/bot prefix ep` a minute later
- **THEN** `prefix_holder("ep")` answers nobody and bob's claim proceeds like a first claim; no hold record exists for `ep`
Test: `tests/test_admin.py` (BotPrefixRename.test_old_prefix_released_at_once)

#### Scenario: refused as a whole
- **WHEN** @pn-review is a person's login, or `pn` is held by bob, or ann owns no bot under `ep-`, or the request moves bob's @ep-x
- **THEN** each is refused naming its reason, no buttons, a `refused` journal line, no bot patched; bob's @ep-x is never in ann's batch
Test: `tests/test_admin.py` (BotPrefixRename.test_refusals)

#### Scenario: a partial batch, asked again
- **WHEN** the patch of @ep-review failed after @ep-deploy was renamed, and ann asks again
- **THEN** the first journal line is `partial` "done 1 of 2"; the second card names @pn-deploy as renamed earlier and lists only @ep-review → @pn-review
Test: `tests/test_admin.py` (BotPrefixRename.test_partial_then_rest)

#### Scenario: the batch changed before the press
- **WHEN** ann creates @ep-new between the card and the press
- **THEN** the press is refused because the pairs no longer match the card, and nothing is patched
Test: `tests/test_admin.py` (BotPrefixRename.test_changed_before_press)

#### Scenario: roll back the batch
- **WHEN** ann asks for a rollback within 24 h
- **THEN** both bots answer their `ep-` logins again; when a person took @ep-deploy meanwhile, the rollback is refused naming them and neither bot is patched
Test: `tests/test_admin.py` (BotPrefixRename.test_rollback, BotPrefixRename.test_rollback_name_taken, BotPrefixRename.test_only_the_owner_presses_a_rollback)
### Requirement: A person is created only by an approved request the edge formed itself
`user-invite` SHALL create one account in one team: the target is `{"team", "login", "email", "role", "channels"}`, `role` is `member` (the only role of the first version) and `channels` are public channels of that team.
The [edge](../../../docs/glossary.md#edge) SHALL accept `user-invite` only from a request it formed itself from a slash command: the [origin](../../../docs/glossary.md#origin) is the user the callback carried, and the request post MUST be authored by the edge's own bot.
A request that arrives through `aimost admin request`, from any other bot, from a session or from a file SHALL be refused with a `refused` [journal](../../../docs/glossary.md#journal) line and no card — so a turn started by a peer's post, which may only read, cannot create a person.
The execution SHALL happen only on a press by a [confirmer](../../../docs/glossary.md#confirmer) on that card, within the window, once, under the fingerprint rules of every admin action; the fingerprint covers the address, the login, the role and the channels.
The card SHALL show who asks, the login, the address, the role, the channels, that the account is created at once with a [one-time password](../../../docs/glossary.md#one-time-password) handed to the one who presses and that the person is asked in words to change it at the first sign-in (the server cannot force it), that **no rollback exists**, and who can press.
A press by the origin itself SHALL be refused, without spending the card, unless the origin is the edge owner (`EDGE_OWNER`).

#### Scenario: a request from a session is not a card
- **WHEN** a session of the admin role posts a `user-invite` request and calls `/admin <post id>`
- **THEN** "refused — a person is invited from `/user invite` in the chat", a `refused` journal line, no buttons
Test: `tests/test_admin.py` (UserInvite.test_only_the_edge_forms_it), `tests/test_hooks.py` (PeerGuard: `aimost admin request` in a peer turn)

#### Scenario: the asker's own press
- **WHEN** carol asks and is a confirmer but not the edge owner, and presses ✅ on her own card
- **THEN** an ephemeral refusal, the card stays alive, nothing is created; another confirmer's press executes
Test: `tests/test_admin.py` (UserInvite.test_the_asker_does_not_approve_themselves)

#### Scenario: a confirmed request
- **WHEN** alice asks `/user invite bob --email bob@example.org --role member --channel town-square`, and a confirmer presses ✅
- **THEN** the account `bob` exists, is in the team and the channel, the journal holds `ordered` (alice), `started` (the confirmer) and `done` (the login, the role, the channels), and the card says "no rollback"
Test: `tests/test_admin.py` (UserInvite.test_member_end_to_end)

### Requirement: The account gets a one-time password that only the approver sees
The edge SHALL create the account by `POST /users` with the login, the address, a generated password that satisfies the server's `PasswordSettings` (read by `GET /config`; the dry run is refused naming the setting when it cannot be read) and no welcome mail, then add it to the team and the channels.
The password SHALL be delivered once, in the answer to the press — an ephemeral text only the presser sees — and, in case it was missed, held in the edge's state (0600) for one `/user invite claim <request post id>` by the same confirmer within `EDGE_INVITE_HOLD_S` (default 900), after which the held value is removed.
The password MUST NOT appear in any post, journal line, edge log, error text or answer to the asker; a second claim, a claim by anyone else and a late claim SHALL be refused with a journal line naming the request, never the value.
The approver tells the person the password outside the chat and asks them to change it at the first sign-in, because the server has no way to force a change; the card and the answer to the press say both.
The generated password SHALL be at least 12 characters and satisfy `PasswordSettings`, whose minimum length the chat host sets to 8 with no other rule.
After `done` the edge SHALL keep the account in its state as having a temporary password (the login, the user id, the time) and SHALL watch it.
The person's own change is the line `/api/v4/users/{id}/password` (or `/api/v4/users/me/password`, the path as the client sent it) with `completed` in the account's audit record (`GET /users/{id}/audits`, read with the edge's own token) dated after the account's creation: when it is found, the journal gets `changed`.
When `EDGE_INVITE_TTL_H` (default 24) passes without such a line, the edge SHALL replace the password with a random one nobody sees (`PUT /users/{id}/password`), record `burned`, and post one line in the log channel — the account stays, and an operator gives the person a new start.
A server error while reading the record SHALL leave the account for the next pass: an account whose state is unknown is never burned.
The audit record SHALL be read again right before the burn's `PUT`, and a `completed` line found then SHALL record `changed` and skip the burn.
After `EDGE_INVITE_WATCH_FAILS` (default 6) passes in a row that failed for one account the edge SHALL post one line in the log channel naming the account (the login and the masked address) and the last answer, once per account, and SHALL still not burn it.
The watch SHALL pass once when the edge starts, which also removes every hold past `EDGE_INVITE_HOLD_S`, and then every `EDGE_INVITE_SWEEP_S` seconds (default 600; a value that is not a finite number from 1 to 86400, `0` included, is the default with a line in the edge log, so the watch is never off); a pass or a pause that fails SHALL be a log line and SHALL NOT end the watch.

#### Scenario: the approver takes the password once
- **WHEN** a confirmer presses ✅ and later calls `/user invite claim <request post id>` within 15 minutes, twice
- **THEN** the press answer carries the password to the presser only; the first claim answers it once; the second is refused; no post, journal line or log holds it
Test: `tests/test_admin.py` (UserInvite.test_password_goes_to_the_approver_once, UserInvite.test_password_is_in_no_post_journal_or_log)

#### Scenario: a stranger claims
- **WHEN** the asker, or another confirmer, or a late caller calls `/user invite claim <request post id>`
- **THEN** a refusal in the response, a journal line naming the request, the hold unchanged
Test: `tests/test_admin.py` (UserInvite.test_claim_is_for_the_approver_only)

#### Scenario: the person never signs in
- **WHEN** 24 hours pass and the account's audit record holds no `completed` line of the person's own password change after the account's creation
- **THEN** the temporary password is replaced by a random one, the journal says `burned`, the log channel has one line; the account is still there
Test: `tests/test_admin.py` (UserInvite.test_unchanged_password_is_burned, UserInvite.test_changed_password_is_recorded, UserInvite.test_a_server_error_never_burns_and_never_crashes)

#### Scenario: the person changes the password through `me`
- **WHEN** the person changes the password through `PUT /users/me/password`, or right after the pass's first read and before the burn
- **THEN** the journal says `changed` and nothing is overwritten
Test: `tests/test_admin.py` (UserInvite.test_a_change_through_users_me_is_recorded, UserInvite.test_a_line_about_another_account_is_not_a_change, UserInvite.test_a_change_between_the_read_and_the_burn_is_not_overwritten), `tests/test_admin_it.py` (UserInvite.test_probe_a_change_through_users_me, UserInvite.test_the_watch_on_a_real_server)

#### Scenario: the watch cannot read an account
- **WHEN** the audit read of one account answers 403 on six passes in a row
- **THEN** one line in the log channel names the account and the answer; nothing is burned; later passes post nothing more
Test: `tests/test_admin.py` (UserInvite.test_a_watch_that_keeps_failing_tells_the_owner_once, UserInvite.test_the_failure_count_is_for_consecutive_passes_and_the_threshold_is_a_setting)

#### Scenario: the sweep is switched off or set to nonsense
- **WHEN** `EDGE_INVITE_SWEEP_S` is `0`, `inf`, `nan` or text, and a hold is past its window
- **THEN** the edge log says the default 600 is used, the first pass at the start removes the hold, and the watch goes on
Test: `tests/test_admin.py` (UserInvite.test_a_sweep_that_is_switched_off_still_removes_a_held_password, UserInvite.test_the_sweep_interval_is_validated, UserInvite.test_a_failing_sleep_does_not_end_the_loop)

### Requirement: The first version creates members only
A `member` SHALL be a team member, with no channel required, created by `POST /users` and added by `POST /teams/{id}/members`.
`--role` SHALL be given; `guest` SHALL be refused before any card with the message that guest accounts need a licensed server edition and are not offered, and any other value SHALL be refused naming `member` as the only role.
The channels SHALL be public channels of the command's team that exist at the dry run; a private channel, a channel of another team and more than 10 distinct channels (a channel named twice counts once) SHALL be refused ("ask a member of that channel" for a private one).
When the team step fails after the account was created, the password SHALL NOT be handed out, SHALL be replaced by a random one at once, and the result SHALL be `error` naming the account that exists without a team, for an operator to remove; a failure only at a channel SHALL be `partial N of M`, the password handed out as usual.

#### Scenario: a guest is refused
- **WHEN** a request has `--role guest`
- **THEN** refused before the card: "guest accounts are not offered on this server — `--role member`", nothing recorded but a `refused` journal line
Test: `tests/test_admin.py` (UserInvite.test_guest_is_refused_clearly, UserInvite.test_channels_are_public_and_few, UserInvite.test_channels_are_deduplicated_before_they_are_counted), `tests/test_commands.py` (UserInvite.test_usage_and_refusals)

#### Scenario: the team step fails
- **WHEN** adding the new account to the team answers an error after the account was created
- **THEN** the account is in no team and no channel, its password is replaced, nothing is handed out, the result is `error` naming the account
Test: `tests/test_admin.py` (UserInvite.test_a_failed_team_step_leaves_no_reach)

### Requirement: A person who is already in the chat is not created again
The dry run SHALL read the address and the login with the edge's own rights and refuse when either belongs to an account, active or deactivated, naming the way out: `channel-member-add` for a person already in the chat, an operator for a deactivated one.
The answer to the asker SHALL be the same for a taken address and for a taken login ("that address or login is already in use"), so a request cannot be used to learn which addresses have accounts; the journal keeps the precise reason.
The login SHALL be one `NAME` login and not a reserved one; the address SHALL be one address as in "The address is personal data".

#### Scenario: the address has an account
- **WHEN** alice asks for `bob@example.org` and the server already has a user with that address
- **THEN** the asker's answer is the common one; the journal line names "address in use"; no card
Test: `tests/test_admin.py` (UserInvite.test_existing_person_is_refused_the_same_way, UserInvite.test_a_taken_plus_address_is_refused), `tests/test_admin_it.py` (UserInvite.test_probe_a_plus_address)

### Requirement: Creating people is rate-limited
`user-invite` SHALL refuse the request when its asker already has `EDGE_INVITE_OPEN_MAX` (default 3) cards not yet pressed or expired, or when `EDGE_INVITE_DAILY_MAX` (default 10) accounts have been created in the last 24 hours on this server, each time with a `refused` journal line naming the limit.
`user-invite` SHALL also refuse the request, with the answer "too many invitation requests today" (the same for a taken and a free address) and a `refused` journal line naming the limit, when its asker already has `EDGE_INVITE_REFUSED_MAX` (default 10) `refused` journal lines of the dry run (`stage: dry-run`) in the last 24 hours.
The dry run SHALL run before the request post is written: a request it refuses MUST leave no request post, so the address does not accumulate in the log channel, and no card.
A refused request MUST NOT post a card, and the limits MUST be counted from the journal, so a restart does not reset them.

#### Scenario: a fourth open card
- **WHEN** alice has three unpressed cards and asks again
- **THEN** refused: the limit of open requests; no fourth card
Test: `tests/test_admin.py` (UserInvite.test_limits_are_counted_from_the_journal)

#### Scenario: probing addresses
- **WHEN** alice asks eleven times for addresses that already have accounts
- **THEN** the first ten are answered "already in use" with no request post and no card, each with a `refused` journal line of the dry run; the eleventh and every later one, for a taken or a free address, is answered "too many invitation requests today"
Test: `tests/test_admin.py` (UserInvite.test_a_refusal_of_the_dry_run_leaves_no_request_post_and_no_address, UserInvite.test_refusals_are_limited_per_asker, UserInvite.test_only_refusals_that_tell_something_count, UserInvite.test_the_refusal_limit_defaults_to_ten)

### Requirement: The address is personal data and is masked outside the card
The address SHALL be checked as one address (one `@`, no whitespace, control or invisible characters, at most 254 characters, lower-cased) and SHALL appear in full only on the request card and the request post, which live in the private log channel.
The journal, the edge log, the answers to the asker and every error text carried from the chat server SHALL show it only masked (`b***@example.org`) with a digest of the lower-cased address (the first 12 hex characters of its sha256) to correlate lines.

#### Scenario: a failing server echoes the address
- **WHEN** the chat server answers the account creation with an error whose text contains the full address
- **THEN** the journal, the edge log and the answer to the asker carry the masked form and the digest, never the address
Test: `tests/test_admin.py` (UserInvite.test_address_is_masked_in_journal_log_and_errors)

### Requirement: The journal says who asked, who approved and what was made
For one request the journal SHALL hold `ordered` (the asker), `started` (the confirmer, the fingerprint), the result (`done` / `partial` / `error`, the user id, the login, the role, the channels, the digest and the masked address), and later `changed` or `burned`, never the password.
`/user invite status` SHALL answer from these lines, to the asker, for the asker's own requests only: the state in plain words (recorded, confirmed, created, password changed, password burned, refused) and the masked address.

#### Scenario: the asker looks at their requests
- **WHEN** alice calls `/user invite status` after one confirmed and one refused request
- **THEN** two lines, "created — `b***@example.org`" (or "password changed") and "refused — <reason>"; carol's requests are not listed
Test: `tests/test_admin.py` (UserInvite.test_status_lists_only_the_askers_own)

### Requirement: An invitation touches only its own paths
The API paths open to `user-invite` SHALL be `GET /config` (the password rule), `GET /users/email/<address>`, `GET /users/username/<login>`, `POST /users`, `PUT /users/{id}/password`, `POST /teams/{id}/members`, `POST /channels/{id}/members`, `GET /users/{id}`, `GET /users/{id}/audits` (read-only), and the reads the plan already uses; deactivating or deleting a person, a role change, `PUT /users/{id}` and any password path for another action MUST NOT be open to it.
`PUT /users/{id}/password` and `GET /users/{id}/audits` SHALL be sent only for an account this edge created and recorded as having a temporary password; an account whose password was changed or replaced is no longer open to them.

#### Scenario: the edge cannot touch an old account
- **WHEN** a request would set a password for an account the edge did not create
- **THEN** refused before sending
Test: `tests/test_admin.py` (UserInvite.test_calls_stay_on_the_invitation_paths, UserInvite.test_a_password_is_set_only_for_its_own_account, UserInvite.test_audit_reads_are_for_recorded_accounts_only, Refusals.test_api_paths)

### Requirement: Creating a person is proven over a real server
The whole chain SHALL be run against the disposable Mattermost: the command, the card, the press as the chat server makes it, the account made, a sign-in with the delivered password, the team and channel membership, the burn of an unchanged password, and the journal.
What a fake cannot say — whether the admin-created account may sign in, the answer for an existing address, the effect of `PUT /users/{id}/password` on the person's sessions — SHALL be recorded by a probe in the same file.

#### Scenario: the person signs in and the password is burned
- **WHEN** on the disposable server a member is created, the delivered password signs in, and a second account's password goes unchanged past the term
- **THEN** the first signs in and is in the team and the channel; the second's old password no longer signs in
Test: `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server, UserInvite.test_probe)
