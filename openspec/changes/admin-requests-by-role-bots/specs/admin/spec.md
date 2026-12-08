## MODIFIED Requirements

### Requirement: The edge executes, the owner's machine only asks
Admin actions SHALL be executed only by the *[edge](../../../../../docs/glossary.md#edge)* with its own account.
The chat address, the *[confirmers](../../../../../docs/glossary.md#confirmer)* and the admin button secret SHALL come from the *edge*'s environment (`EDGE_ADMIN_SECRET`, `EDGE_ADMIN_CONFIRMERS`), never from the caller's settings.
`aimost admin request --spec <file>|-` SHALL check the form by the same rules as the *edge*, post the request with props `<prefix>_admin` {action, target, why} as the asking role's *[bot](../../../../../docs/glossary.md#bot)* in the role's channel and thread, and call `/agent admin <post id>` with that *bot*; no *bot* of its own and no token beyond the role's are needed.
The *edge* SHALL serve `/agent admin` only when the caller is a *bot*, wrote the request post, and the post is in the channel the command was called in, at most 60 seconds old and not served before; it SHALL take the *[origin](../../../../../docs/glossary.md#origin)* from the server — the login of the person who owns the calling *bot* — and refuse a *bot* that belongs to no person; a request's own `origin` field SHALL NOT be read.
`/admin` SHALL answer only with the line that admin requests go through `/agent admin`, and execute nothing.

#### Scenario: a request from the owner's machine
- **WHEN** the role `ops`, whose *bot* the *[owner](../../../../../docs/glossary.md#owner)* `ann` owns, posts a request and calls `/agent admin`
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
The *[request card](../../../../../docs/glossary.md#request-card)* — the *edge*'s *[card](../../../../../docs/glossary.md#card)* of an admin action — SHALL show the plan first (channels and people by name, counts, the first targets), then the rollback or **irreversible**, the fingerprint (sha256 of the normalized target and what it resolved to), who asks and why (one line in code).
Its buttons SHALL be signed with `EDGE_ADMIN_SECRET`, which MUST differ from every other *edge* key.
Execution SHALL happen only on a press by a *confirmer*, on that very post (its fingerprint and nonce equal the button's), within 15 minutes, once, and only if a second dry run gives the same fingerprint.
A press after the window SHALL be refused with a journal line, and the post SHALL say so in the thread: the buttons come off, "⌛ the deadline has passed" is appended.
The *edge* SHALL post the request and its *request card* into the private log channel (`EDGE_ADMIN_LOG_CHANNEL`) as its own account, delete the request post, answer the command with the *request card*'s id, and post into the request's thread one line with the *request card*'s link and props `<prefix>_admin_status` {*card*, result}, which it SHALL edit to `done`, `partial N of M`, `declined`, `expired` or `error` when the action ends.

#### Scenario: the request changed after the post
- **WHEN** the targets changed after the dry run, then the *confirmer* presses
- **THEN** "the fingerprint does not match", nothing is touched
#### Scenario: a press after the window
- **WHEN** the *confirmer* presses 16 minutes after the post
- **THEN** an ephemeral refusal, a `refused` journal line, and the post loses its buttons with "⌛ the deadline has passed"; the line in the request's thread says `expired`
#### Scenario: the thread learns the outcome
- **WHEN** a role's *bot* asks for `posts-delete` in its thread, and the *confirmer* presses ✅ in the log channel
- **THEN** the request post is gone, the thread holds one line of the *edge* linking the *request card*, and after the delete that line says `done 3 of 3`
Test: `tests/test_admin.py` (Refusals.test_press_checks, Refusals.test_who_calls_and_where, Refusals.test_old_press_and_no, Refusals.test_secret_must_be_its_own, TwoStep.test_expired_press, Flow.test_status_line_in_the_thread) — NEW

### Requirement: Role bots through the edge
Without an admin token, `aimost bot add` SHALL ask for `bot-create` (*owner* — `--owner` or the connection's `OWNER`) or, with `--enable`, for `bot-enable`, as the asking role's *bot*; for a person's *bot* (`--owner`) nobody issues a token — they take it with `/bot-token`, put it into the token file (0600) and run `aimost bot add <role> --admit`.
`--enable --owner` SHALL be refused.
With `--wait` the same command SHALL, after the request is served, poll the status line in the request's thread until it says the action was executed or refused (`--timeout`, default the confirmation window); on an executed own `bot-create` it SHALL claim the held token with `/agent admin claim <request card id>` as the same *bot* — the *edge* hands it only to the *bot* that asked — write the token file (0600), admit the role to `SESSIONS`, restart the *[bridge](../../../../../docs/glossary.md#bridge)* and answer with the checked *bot*'s login; on a refusal or an expiry nothing is written.
Without `--wait` the command SHALL post the request and exit as before.
A machine without any *bot* SHALL be told to order its first one in the chat with `/bot add`.

#### Scenario: the role's bot is disabled
- **WHEN** `aimost bot add <role> --enable` and the *confirmer* presses
- **THEN** its live tokens are revoked first, the *bot* is enabled; then `/bot-token` and `--admit`

#### Scenario: one command end to end
- **WHEN** the session `dev` runs `aimost bot add janitor --desc "…" --wait`, the *confirmer* presses ✅, and the *bot* of `dev` claims
- **THEN** the token file exists 0600, the role is in `SESSIONS`, the *bridge* restarted, the token answers `/users/me`
#### Scenario: another bot claims
- **WHEN** a *bot* other than the one that asked calls `/agent admin claim` for that *request card*
- **THEN** refused with a journal line; the token stays held for the asking *bot*
Test: `tests/test_admin.py` (Flow.test_bot_create_and_enable, Requester.test_bot_add_without_an_admin_token_asks, Requester.test_wait_claims_and_self_configures, Requester.test_wait_expired_writes_nothing, Refusals.test_claim_only_by_the_asking_bot), `tests/test_botadmin.py` — NEW
