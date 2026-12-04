## ADDED Requirements

### Requirement: A person is created only by an approved request the edge formed itself
`user-invite` SHALL create one account in one team: the target is `{"team", "login", "email", "role", "channels"}`, `role` is `member` (the only role of the first version) and `channels` are public channels of that team.
The [edge](../../../../../docs/glossary.md#edge) SHALL accept `user-invite` only from a request it formed itself from a slash command: the [origin](../../../../../docs/glossary.md#origin) is the user the callback carried, and the request post MUST be authored by the edge's own bot.
A request that arrives through `aimost admin request`, from any other bot, from a session or from a file SHALL be refused with a `refused` [journal](../../../../../docs/glossary.md#journal) line and no card — so a turn started by a peer's post, which may only read, cannot create a person.
The execution SHALL happen only on a press by a [confirmer](../../../../../docs/glossary.md#confirmer) on that card, within the window, once, under the fingerprint rules of every admin action; the fingerprint covers the address, the login, the role and the channels.
The card SHALL show who asks, the login, the address, the role, the channels, that the account is created at once with a [one-time password](../../../../../docs/glossary.md#one-time-password) handed to the one who presses and that the person is asked in words to change it at the first sign-in (the server cannot force it), that **no rollback exists**, and who can press.
A press by the origin itself SHALL be refused, without spending the card, unless the origin is the edge owner (`EDGE_OWNER`).

#### Scenario: a request from a session is not a card
- **WHEN** a session of the admin role posts a `user-invite` request and calls `/admin <post id>`
- **THEN** "refused — a person is invited from `/user invite` in the chat", a `refused` journal line, no buttons
Test: `tests/test_admin.py` (UserInvite.test_only_the_edge_forms_it), `tests/test_hooks.py` (PeerGuard: `aimost admin request` in a peer turn) — NEW

#### Scenario: the asker's own press
- **WHEN** carol asks and is a confirmer but not the edge owner, and presses ✅ on her own card
- **THEN** an ephemeral refusal, the card stays alive, nothing is created; another confirmer's press executes
Test: `tests/test_admin.py` (UserInvite.test_the_asker_does_not_approve_themselves) — NEW

#### Scenario: a confirmed request
- **WHEN** alice asks `/user invite bob --email bob@example.org --role member --channel town-square`, and a confirmer presses ✅
- **THEN** the account `bob` exists, is in the team and the channel, the journal holds `ordered` (alice), `started` (the confirmer) and `done` (the login, the role, the channels), and the card says "no rollback"
Test: `tests/test_admin.py` (UserInvite.test_member_end_to_end) — NEW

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
Test: `tests/test_admin.py` (UserInvite.test_password_goes_to_the_approver_once, UserInvite.test_password_is_in_no_post_journal_or_log) — NEW

#### Scenario: a stranger claims
- **WHEN** the asker, or another confirmer, or a late caller calls `/user invite claim <request post id>`
- **THEN** a refusal in the response, a journal line naming the request, the hold unchanged
Test: `tests/test_admin.py` (UserInvite.test_claim_is_for_the_approver_only) — NEW

#### Scenario: the person never signs in
- **WHEN** 24 hours pass and the account's audit record holds no `completed` line of the person's own password change after the account's creation
- **THEN** the temporary password is replaced by a random one, the journal says `burned`, the log channel has one line; the account is still there
Test: `tests/test_admin.py` (UserInvite.test_unchanged_password_is_burned, UserInvite.test_changed_password_is_recorded, UserInvite.test_a_server_error_never_burns_and_never_crashes) — NEW

#### Scenario: the person changes the password through `me`
- **WHEN** the person changes the password through `PUT /users/me/password`, or right after the pass's first read and before the burn
- **THEN** the journal says `changed` and nothing is overwritten
Test: `tests/test_admin.py` (UserInvite.test_a_change_through_users_me_is_recorded, UserInvite.test_a_line_about_another_account_is_not_a_change, UserInvite.test_a_change_between_the_read_and_the_burn_is_not_overwritten), `tests/test_admin_it.py` (UserInvite.test_probe_a_change_through_users_me, UserInvite.test_the_watch_on_a_real_server) — NEW

#### Scenario: the watch cannot read an account
- **WHEN** the audit read of one account answers 403 on six passes in a row
- **THEN** one line in the log channel names the account and the answer; nothing is burned; later passes post nothing more
Test: `tests/test_admin.py` (UserInvite.test_a_watch_that_keeps_failing_tells_the_owner_once, UserInvite.test_the_failure_count_is_for_consecutive_passes_and_the_threshold_is_a_setting) — NEW

#### Scenario: the sweep is switched off or set to nonsense
- **WHEN** `EDGE_INVITE_SWEEP_S` is `0`, `inf`, `nan` or text, and a hold is past its window
- **THEN** the edge log says the default 600 is used, the first pass at the start removes the hold, and the watch goes on
Test: `tests/test_admin.py` (UserInvite.test_a_sweep_that_is_switched_off_still_removes_a_held_password, UserInvite.test_the_sweep_interval_is_validated, UserInvite.test_a_failing_sleep_does_not_end_the_loop) — NEW

### Requirement: The first version creates members only
A `member` SHALL be a team member, with no channel required, created by `POST /users` and added by `POST /teams/{id}/members`.
`--role` SHALL be given; `guest` SHALL be refused before any card with the message that guest accounts need a licensed server edition and are not offered, and any other value SHALL be refused naming `member` as the only role.
The channels SHALL be public channels of the command's team that exist at the dry run; a private channel, a channel of another team and more than 10 distinct channels (a channel named twice counts once) SHALL be refused ("ask a member of that channel" for a private one).
When the team step fails after the account was created, the password SHALL NOT be handed out, SHALL be replaced by a random one at once, and the result SHALL be `error` naming the account that exists without a team, for an operator to remove; a failure only at a channel SHALL be `partial N of M`, the password handed out as usual.

#### Scenario: a guest is refused
- **WHEN** a request has `--role guest`
- **THEN** refused before the card: "guest accounts are not offered on this server — `--role member`", nothing recorded but a `refused` journal line
Test: `tests/test_admin.py` (UserInvite.test_guest_is_refused_clearly, UserInvite.test_channels_are_public_and_few, UserInvite.test_channels_are_deduplicated_before_they_are_counted), `tests/test_commands.py` (UserInvite.test_usage_and_refusals) — NEW

#### Scenario: the team step fails
- **WHEN** adding the new account to the team answers an error after the account was created
- **THEN** the account is in no team and no channel, its password is replaced, nothing is handed out, the result is `error` naming the account
Test: `tests/test_admin.py` (UserInvite.test_a_failed_team_step_leaves_no_reach) — NEW

### Requirement: A person who is already in the chat is not created again
The dry run SHALL read the address and the login with the edge's own rights and refuse when either belongs to an account, active or deactivated, naming the way out: `channel-member-add` for a person already in the chat, an operator for a deactivated one.
The answer to the asker SHALL be the same for a taken address and for a taken login ("that address or login is already in use"), so a request cannot be used to learn which addresses have accounts; the journal keeps the precise reason.
The login SHALL be one `NAME` login and not a reserved one; the address SHALL be one address as in "The address is personal data".

#### Scenario: the address has an account
- **WHEN** alice asks for `bob@example.org` and the server already has a user with that address
- **THEN** the asker's answer is the common one; the journal line names "address in use"; no card
Test: `tests/test_admin.py` (UserInvite.test_existing_person_is_refused_the_same_way, UserInvite.test_a_taken_plus_address_is_refused), `tests/test_admin_it.py` (UserInvite.test_probe_a_plus_address) — NEW

### Requirement: Creating people is rate-limited
`user-invite` SHALL refuse the request when its asker already has `EDGE_INVITE_OPEN_MAX` (default 3) cards not yet pressed or expired, or when `EDGE_INVITE_DAILY_MAX` (default 10) accounts have been created in the last 24 hours on this server, each time with a `refused` journal line naming the limit.
`user-invite` SHALL also refuse the request, with the answer "too many invitation requests today" (the same for a taken and a free address) and a `refused` journal line naming the limit, when its asker already has `EDGE_INVITE_REFUSED_MAX` (default 10) `refused` journal lines of the dry run (`stage: dry-run`) in the last 24 hours.
The dry run SHALL run before the request post is written: a request it refuses MUST leave no request post, so the address does not accumulate in the log channel, and no card.
A refused request MUST NOT post a card, and the limits MUST be counted from the journal, so a restart does not reset them.

#### Scenario: a fourth open card
- **WHEN** alice has three unpressed cards and asks again
- **THEN** refused: the limit of open requests; no fourth card
Test: `tests/test_admin.py` (UserInvite.test_limits_are_counted_from_the_journal) — NEW

#### Scenario: probing addresses
- **WHEN** alice asks eleven times for addresses that already have accounts
- **THEN** the first ten are answered "already in use" with no request post and no card, each with a `refused` journal line of the dry run; the eleventh and every later one, for a taken or a free address, is answered "too many invitation requests today"
Test: `tests/test_admin.py` (UserInvite.test_a_refusal_of_the_dry_run_leaves_no_request_post_and_no_address, UserInvite.test_refusals_are_limited_per_asker, UserInvite.test_only_refusals_that_tell_something_count, UserInvite.test_the_refusal_limit_defaults_to_ten) — NEW

### Requirement: The address is personal data and is masked outside the card
The address SHALL be checked as one address (one `@`, no whitespace, control or invisible characters, at most 254 characters, lower-cased) and SHALL appear in full only on the request card and the request post, which live in the private log channel.
The journal, the edge log, the answers to the asker and every error text carried from the chat server SHALL show it only masked (`b***@example.org`) with a digest of the lower-cased address (the first 12 hex characters of its sha256) to correlate lines.

#### Scenario: a failing server echoes the address
- **WHEN** the chat server answers the account creation with an error whose text contains the full address
- **THEN** the journal, the edge log and the answer to the asker carry the masked form and the digest, never the address
Test: `tests/test_admin.py` (UserInvite.test_address_is_masked_in_journal_log_and_errors) — NEW

### Requirement: The journal says who asked, who approved and what was made
For one request the journal SHALL hold `ordered` (the asker), `started` (the confirmer, the fingerprint), the result (`done` / `partial` / `error`, the user id, the login, the role, the channels, the digest and the masked address), and later `changed` or `burned`, never the password.
`/user invite status` SHALL answer from these lines, to the asker, for the asker's own requests only: the state in plain words (recorded, confirmed, created, password changed, password burned, refused) and the masked address.

#### Scenario: the asker looks at their requests
- **WHEN** alice calls `/user invite status` after one confirmed and one refused request
- **THEN** two lines, "created — `b***@example.org`" (or "password changed") and "refused — <reason>"; carol's requests are not listed
Test: `tests/test_admin.py` (UserInvite.test_status_lists_only_the_askers_own) — NEW

### Requirement: An invitation touches only its own paths
The API paths open to `user-invite` SHALL be `GET /config` (the password rule), `GET /users/email/<address>`, `GET /users/username/<login>`, `POST /users`, `PUT /users/{id}/password`, `POST /teams/{id}/members`, `POST /channels/{id}/members`, `GET /users/{id}`, `GET /users/{id}/audits` (read-only), and the reads the plan already uses; deactivating or deleting a person, a role change, `PUT /users/{id}` and any password path for another action MUST NOT be open to it.
`PUT /users/{id}/password` and `GET /users/{id}/audits` SHALL be sent only for an account this edge created and recorded as having a temporary password; an account whose password was changed or replaced is no longer open to them.

#### Scenario: the edge cannot touch an old account
- **WHEN** a request would set a password for an account the edge did not create
- **THEN** refused before sending
Test: `tests/test_admin.py` (UserInvite.test_calls_stay_on_the_invitation_paths, UserInvite.test_a_password_is_set_only_for_its_own_account, UserInvite.test_audit_reads_are_for_recorded_accounts_only, Refusals.test_api_paths) — NEW

### Requirement: Creating a person is proven over a real server
The whole chain SHALL be run against the disposable Mattermost: the command, the card, the press as the chat server makes it, the account made, a sign-in with the delivered password, the team and channel membership, the burn of an unchanged password, and the journal.
What a fake cannot say — whether the admin-created account may sign in, the answer for an existing address, the effect of `PUT /users/{id}/password` on the person's sessions — SHALL be recorded by a probe in the same file.

#### Scenario: the person signs in and the password is burned
- **WHEN** on the disposable server a member is created, the delivered password signs in, and a second account's password goes unchanged past the term
- **THEN** the first signs in and is in the team and the channel; the second's old password no longer signs in
Test: `tests/test_admin_it.py` (UserInvite.test_creation_on_a_real_server, UserInvite.test_probe) — NEW

## MODIFIED Requirements

### Requirement: A closed action list and an API path list
The edge SHALL execute only `posts-delete`, `system-messages-delete`, `sidebar-category`, `channel-member-add`, `channel-member-remove`, `bot-create`, `bot-enable`, `bot-delete`, `user-invite` and rollbacks of their results (`user-invite` has none).
Anything else, a post in a DM or group message, adding someone to a private channel (`channel-member-add`, the channels of `bot-create` — "ask a member of that channel"), enabling or retiring a bot whose owner is neither the person who asks nor — for a person named in the list — the edge owner (`EDGE_OWNER`; the owner field of a request does not count), a request whose origin is a bot, SHALL end in a refusal with a journal line and no write.
A request outside the list of API methods and paths SHALL be refused before sending; `permanent=true` only for the two delete actions; `POST /users` also for `user-invite`, and the paths of an invitation only for `user-invite` ("An invitation touches only its own paths").
Who may ask for what — `EDGE_ADMIN_ORIGINS` (`<action>=<origin>|…;…`, `*` for all), by default the edge owner only.
An origin `*` SHALL mean any person, except for `user-invite`, which refuses it; asked through it, `bot-create` SHALL create a bot only with the asker as its owner, and `bot-enable` and `bot-delete` SHALL act only on the asker's own bot.

#### Scenario: a request to grant roles
- **WHEN** a request has `action: role-grant`
- **THEN** "is not in the list", no buttons, a `refused` journal line
Test: `tests/test_admin.py` (Refusals.test_closed_list_and_form, Refusals.test_dm_private_channels_and_foreign_bots, Refusals.test_api_paths, Refusals.test_origins_setting)

#### Scenario: every person asks for their own bot
- **WHEN** `EDGE_ADMIN_ORIGINS=*=l17|sam_daniel;bot-create=*;bot-enable=*;bot-delete=*`, and a request from bob asks to retire bob's bot
- **THEN** the confirmation post comes; a request from bob for a bot of ann — `bot-create`, `bot-enable` or `bot-delete` — is refused
NEW. Test: `tests/test_admin.py` (AnyPerson.test_retire_own_and_foreign)

#### Scenario: an invitation asked for through the any-person origin
- **WHEN** `EDGE_ADMIN_ORIGINS=*=alice;user-invite=*` is set and a request for `user-invite` is formed
- **THEN** the edge answers that `user-invite` does not accept the origin `*`, and no card is posted
Test: `tests/test_admin.py` (UserInvite.test_any_person_origin_is_refused) — NEW

