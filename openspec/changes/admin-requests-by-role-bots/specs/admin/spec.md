## MODIFIED Requirements

### Requirement: The edge executes, the owner's machine only asks
*[Admin actions](../../../../../docs/glossary.md#admin-action)* SHALL be executed only by the *[edge](../../../../../docs/glossary.md#edge)* with its own account.
The chat address, the *[confirmers](../../../../../docs/glossary.md#confirmer)* and the admin button secret SHALL come from the *edge*'s environment (`EDGE_ADMIN_SECRET`, `EDGE_ADMIN_CONFIRMERS`), never from the caller's settings.
`aimost admin request --spec <file>|-` SHALL check the form by the same rules as the *edge*, post the request with props `<prefix>_admin` {action, target, why} as the asking role's *[bot](../../../../../docs/glossary.md#bot)* into its direct message with the *[edge account](../../../../../docs/glossary.md#edge-account)*, with `place` = {`channel_id`, `root_id`?} naming the role's channel and thread, and call `/agent admin <post id>` there with that *bot*, which deletes its request post once the *edge* has answered; no *bot* of its own and no token beyond the role's are needed.
The *edge* SHALL serve `/agent admin` only when the caller is a *bot*, wrote the request post, and the post is in the channel the command was called in, which is the caller's direct message with the *edge account*, at most 60 seconds old and not served before, and the caller is a member of `place.channel_id`, whose post `place.root_id` is, when given; a request without such a `place` SHALL be refused; it SHALL take the *[origin](../../../../../docs/glossary.md#origin)* from the server — the login of the person who owns the calling *bot* — and refuse a *bot* that belongs to no person; a request's own `origin` field SHALL NOT be read.
`/admin` SHALL answer only with the line that admin requests go through `/agent admin`, and execute nothing.

#### Scenario: a request from the owner's machine
- **WHEN** the role `ops`, whose *bot* belongs to `ann` — `ann` is its *[bot owner](../../../../../docs/glossary.md#bot-owner)* and the *[owner](../../../../../docs/glossary.md#owner)* of the machine — posts a request and calls `/agent admin`
- **THEN** the *edge* posts a dry run with buttons into the log channel with the *origin* `ann`; nothing is executed on the *owner*'s machine
Test: `tests/test_admin.py` (Flow, Requester.test_form_and_send) — NEW

#### Scenario: a client-sent origin is not believed
- **WHEN** a *bot* owned by `bob` posts a request whose props carry `origin: ann`, and `EDGE_ADMIN_ORIGINS` lets only `ann` ask for `bot-delete`
- **THEN** the *origin* is `bob`, the request is refused with a journal line, nothing is posted with buttons
Test: `tests/test_admin.py` (Refusals.test_origin_is_the_bots_owner) — NEW

#### Scenario: the old command
- **WHEN** any account calls `/admin <post id>`
- **THEN** the answer names `/agent admin`, and the post is not read
Test: `tests/test_admin.py` (Refusals.test_old_command_names_the_new_one) — NEW

### Requirement: The confirmer's press on its own post decides
The *[request card](../../../../../docs/glossary.md#request-card)* SHALL show the plan first (channels and people by name, counts, the first targets), then the rollback or **irreversible**, the fingerprint (sha256 of the normalized target and what it resolved to), who asks and why (one line in code).
Its buttons SHALL be signed with `EDGE_ADMIN_SECRET`, which MUST differ from every other *edge* key.
Execution SHALL happen only on a press by a *confirmer*, on that very post (its fingerprint and nonce equal the button's), within 15 minutes, once, and only if a second dry run gives the same fingerprint.
A press after the window SHALL be refused with a journal line, and the post SHALL say so in the thread: the buttons come off, "⌛ the deadline has passed" is appended.
The *edge* SHALL post the request and its *request card* into the private log channel (`EDGE_ADMIN_LOG_CHANNEL`) as its own account, answer the command with the *request card*'s id, and post into the request's thread one line with the *request card*'s link, the end of the confirmation window as a clock time, and props `<prefix>_admin_status` (`{card, result, until}`); it SHALL edit that line to `done`, `partial N of M`, `declined` or `error` when the action ends, and to `expired` on a press after the window.
A line still waiting after its `until` reads as expired: nothing is executed after the window, and `aimost bot add --wait` stops at its own timeout.

#### Scenario: the request changed after the post
- **WHEN** the targets changed after the dry run, then the *confirmer* presses
- **THEN** "the fingerprint does not match", nothing is touched
#### Scenario: a press after the window
- **WHEN** the *confirmer* presses 16 minutes after the post
- **THEN** an ephemeral refusal, a `refused` journal line, and the post loses its buttons with "⌛ the deadline has passed"; the line in the request's thread says `expired`
#### Scenario: the thread learns the outcome
- **WHEN** a role's *bot* asks for `posts-delete` in its thread, and the *confirmer* presses ✅ in the log channel
- **THEN** the request post is gone (its *bot* deleted it), the thread holds one line of the *edge* linking the *request card*, and after the delete that line says `done 3 of 3`
Test: `tests/test_admin.py` (Refusals.test_press_checks, Refusals.test_who_calls_and_where, Refusals.test_old_press_and_no, Refusals.test_secret_must_be_its_own, TwoStep.test_expired_press, Flow.test_status_line_in_the_thread) — NEW

### Requirement: Role bots through the edge
Without an admin token, `aimost bot add` SHALL ask for `bot-create` (*bot owner* — `--owner` or the connection's `OWNER`) or, with `--enable`, for `bot-enable`, as the asking role's *bot*; for a person's *bot* (`--owner`) nobody issues a token — they take it with `/bot-token`, put it into the token file (0600) and run `aimost bot add <role> --admit`.
`--enable --owner` SHALL be refused.
With `--wait` the same command SHALL, after the request is served, poll the status line in the request's thread until it says the action was executed or refused (`--timeout`, default the confirmation window); on an executed own `bot-create` it SHALL claim the held token with `/agent admin claim <request card id>` as the same *bot* — the *edge* hands it only to the *bot* that asked — write the token file (0600), admit the role to `SESSIONS`, restart the *[bridge](../../../../../docs/glossary.md#bridge)* and answer with the checked *bot*'s login; on a refusal or an expiry nothing is written.
Without `--wait` the command SHALL post the request and exit as before.
`aimost setup --check` SHALL name a leftover token file of the `admin` *bot* or an `ADMIN_BOT` line of a connection as unused, with the command that removes it.

#### Scenario: the role's bot is disabled
- **WHEN** `aimost bot add <role> --enable` and the *confirmer* presses
- **THEN** its live tokens are revoked first, the *bot* is enabled; then `/bot-token` and `--admit`

#### Scenario: one command end to end
- **WHEN** the session `dev` runs `aimost bot add janitor --desc "…" --wait`, the *confirmer* presses ✅, and the *bot* of `dev` claims
- **THEN** the token file exists 0600, the role is in `SESSIONS`, the *bridge* restarted, the token answers `/users/me`
#### Scenario: a leftover admin bot on the machine
- **WHEN** `<config>/bots/<connection>/admin` exists after the update
- **THEN** `aimost setup --check` names it as unused and how to remove it; nothing asks through it
#### Scenario: another bot claims
- **WHEN** a *bot* other than the one that asked calls `/agent admin claim` for that *request card*
- **THEN** refused with a journal line; the token stays held for the asking *bot*
Test: `tests/test_admin.py` (Flow.test_bot_create_and_enable, Requester.test_bot_add_without_an_admin_token_asks, Requester.test_wait_claims_and_self_configures, Requester.test_wait_expired_writes_nothing, Refusals.test_claim_only_by_the_asking_bot), `tests/test_botadmin.py`, `tests/test_setup.py` (AdminLeftover) — NEW

### Requirement: A confirmed self-create holds its token for the requester once
After a confirmed `bot-create` that creates a new *bot* whose *bot owner* is the request's *origin* (a self-request; not `--owner`), the *edge* SHALL issue the *bot*'s token and hold it once for the requester in its own state (0600): the value SHALL appear in no journal line and in no chat post.
The holder SHALL be delivered only by `/agent admin claim <request card id>`, only to the *bot* that called `/agent admin` for that request, only once, and only within the hold time `EDGE_ADMIN_HOLD_S` (by default the confirmation window); a second claim, a foreign caller or a late one SHALL be refused with a journal line naming the request, never the value.
When the hold time passes unclaimed the held token SHALL be revoked and removed; `/bot-token` stays the person's way afterwards.

#### Scenario: the requester claims its token
- **WHEN** a `bot-create` request from the *bot* of the role `dev` was confirmed and that *bot* calls `/agent admin claim <request card id>`
- **THEN** the command response (visible to that caller only) carries the token once; a second claim is refused

#### Scenario: a person cannot claim
- **WHEN** a human types the claim command, or the caller is not the *bot* that asked
- **THEN** a refusal in the response text; the token stays held, no post appears

#### Scenario: nobody claims in time
- **WHEN** the hold time passes after a confirmed create with no claim
- **THEN** the held token is revoked and removed; a later claim says "expired", `/bot-token` still works
Test: `tests/test_admin.py` (Claim.test_held_once_for_the_requester, Claim.test_claim_once_and_author), `tests/test_admin_it.py` (the same chain over the disposable real Mattermost) — NEW

### Requirement: A command-formed request carries the server's caller
When the *edge* forms an admin request itself from a slash command, the request's *origin* SHALL be the user the command callback carried — never a field sent by a client.
The `EDGE_ADMIN_ORIGINS` check, the *confirmers*, the fingerprint and the window SHALL apply to such a request unchanged.
A request a role's *bot* sends through `/agent admin` SHALL take its *origin* from the *bot owner* of that *bot*, as the first requirement says; `aimost admin request` and `aimost bot add` on a machine without a *bot* of the asking role SHALL exit 2 and name `/bot add` in the chat as the way to the first *bot*.

#### Scenario: the asker cannot be chosen
- **WHEN** a `/bot add` request reaches the executor
- **THEN** the *origin* and the *bot owner* are the same server-verified login and the «only for the person who asks» check passes by construction; nothing in the request body was taken from a client file
Test: `tests/test_commands.py` (BotAdd asserts the executor sees origin == caller)

#### Scenario: a machine without a bot
- **WHEN** `aimost bot add janitor --wait` runs in a session whose role has no *bot* on the connection
- **THEN** exit 2, the output names `/bot add` in the chat, nothing is posted
Test: `tests/test_admin.py` (Requester.test_no_bot_names_bot_add) — NEW

## ADDED Requirements

### Requirement: A rollback is asked through `/agent admin rollback`
A rollback of an executed action SHALL be asked with `/agent admin rollback <result post id>` by a role's *[bot](../../../../../docs/glossary.md#bot)*, where the result post is the *[edge](../../../../../docs/glossary.md#edge)*'s own post with the action's result in the log channel.
The *[origin](../../../../../docs/glossary.md#origin)* SHALL be the *[bot owner](../../../../../docs/glossary.md#bot-owner)* of the calling *bot*, read from the server, and SHALL be the person who asked for the action or the *[edge owner](../../../../../docs/glossary.md#edge-owner)*; a result of an action that was not executed, a post that is not such a result, and any other caller SHALL be refused with a journal line.
The rollback SHALL then go as the canon says: its own *[request card](../../../../../docs/glossary.md#request-card)* and a *[confirmer](../../../../../docs/glossary.md#confirmer)*'s press, within 24 hours, once.

#### Scenario: another person's bot asks for the rollback
- **WHEN** bob's *bot* calls `/agent admin rollback` with the result post of an action ann asked for
- **THEN** refused, "a rollback is asked by the *bot* of the person who asked for the action", no *request card* for the rollback; ann's *bot* asking the same gets the rollback's *request card*
Test: `tests/test_admin.py` (Flow.test_a_rollback_is_asked_by_the_askers_bot_only, Flow.test_category_and_its_rollback)
