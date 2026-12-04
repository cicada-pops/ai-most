## ADDED Requirements

### Requirement: The owner renames a role's bot in place
`aimost bot rename <old> <new>` SHALL rename the role's own bot on the server without creating a new one — the same user id, tokens, posts, threads, channels and owner (admin spec, "Renaming a bot keeps its account") — and move the role's local state from `<old>` to `<new>`; both logins SHALL be built by the rule of `aimost bot add` with the same `--shared` and `--prefix`, so the new login keeps the old one's prefix.
The one exception is the prefix rename `aimost bot rename --all <old prefix> <new prefix>` (requirement "The owner moves all their bots to a new prefix in one operation"): it changes the prefix and keeps each role's part, and only for every bot of the owner under the old prefix at once; the single form never changes a prefix.
Without `--apply` it SHALL print the plan — both logins, the server step, each local item with "present" or "not there", the role's open questions and unconsumed confirmations by count with the advice to settle them first, and the residue — and write nothing and send nothing.
With `--apply` and an admin token the CLI SHALL patch the bot and check by reading again that the new login answers with the same id and the old one answers 404, then move the local state; with `--apply` and no admin token it SHALL send a `bot-rename` request of the admin plugin (admin spec) and say that after the press `aimost bot rename <old> <new> --local --apply` moves the local state.
`--local` SHALL touch nothing on the server and SHALL be refused unless the role's own token answers `GET /users/me` with the new login, and when the chat cannot be asked.
The rename MUST NOT happen, before any write, for: a name outside the role rule or a bot login outside the server's username rule, or the same name (exit code 2); an old login that is a person's account (exit code 4); a bot owned by someone else (exit code 7); a live session named `<old>` or `<new>` in the [bridge](../../../../../docs/glossary.md#bridge)'s live-session view, an active `services` unit of the role, or a view that does not answer (exit code 8, naming what to end first); a new login any user or bot holds, or local state under the new name that no unfinished rename explains (exit code 9, naming it); an old bot that is not in the chat or is disabled while no unfinished rename of it is recorded (exit code 10).
The result SHALL end with the manual residue, each with its exact command: give the role's session the new name (`/rename <new>` in the resumed session, or `claude -n <new>`), the lines naming the role in the routes file and in `<config>/services`, pattern entries of the connection file, a bot description that names the old role, the edge's settings that name the old login, and `aimost agents publish` for the directory; executed on a machine without the role's local state, it SHALL name `--local --apply` on the [owner](../../../../../docs/glossary.md#owner)'s machine. Test: `tests/test_botadmin.py` (Rename), `tests/test_admin.py` (Requester.test_bot_rename_asks) — NEW

#### Scenario: the plan first
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate` with no `--apply`
- **THEN** the plan names @owner-ext-ai → @owner-ai-delegate, each local item with its state, "open questions: 1 — answers to them go to the old name, settle them first", and the residue; no file changed, no request posted, no API write sent
Test: `tests/test_botadmin.py` (Rename.test_plan_writes_nothing) — NEW

#### Scenario: rename with an admin token
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate --apply` and holds an admin token
- **THEN** `GET /users/{id}` answers `owner-ai-delegate` with the old id, the token file is `bots/<connection>/ai-delegate` and answers `GET /users/me`, `ai-delegate` stands in `SESSIONS` where `ext-ai` stood, every local item is under the new name, and the result ends with the residue
Test: `tests/test_botadmin.py` (Rename.test_with_admin_token), `tests/test_botadmin.py` (Real, on the disposable Mattermost) — NEW

#### Scenario: rename through the admin plugin
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate --apply` without an admin token
- **THEN** a `bot-rename` request in the admin log channel and the hint to run `--local --apply` after the press; that command run before the press is refused because the role's token still answers `owner-ext-ai`, and run after it moves the local state
Test: `tests/test_admin.py` (Requester.test_bot_rename_asks), `tests/test_botadmin.py` (Rename.test_local_waits_for_the_server) — NEW

#### Scenario: refusals
- **WHEN** the new name is `ai_delegate!`, or equals the old one, or @owner-ai-delegate is a person's account, or the bot belongs to someone else, or the session named ext-ai is open, or `claude agents --json` does not answer
- **THEN** exit codes 2, 2, 9, 7, 8 and 8; nothing written on the server or on disk
Test: `tests/test_botadmin.py` (Rename.test_refusals) — NEW

### Requirement: A rename moves the role's local state in a fixed order and resumes
The local half of a rename SHALL, with the units `aimost-link.service` and `aimost-dispatch.service` that were active stopped for its duration and started again afterwards (also when a step fails), move in this order: the token file and the connection file's entries naming the role exactly (`SESSIONS`, `EXCLUDE`, `RELAY`, `ADMIN_BOT`, `CO_OWNERS`, `CONFIRMERS`, `HOURS`, `CHANNEL_OWNERS`, `BOT_SHARED`, `THREAD_ROUTE`, and the login in `BOT_SERVICE`), rewritten in place; the wake registry entry through `aimost wake show`, `add` and `rm`, the new entry added before the old one is removed; under the inbox directory `<old>.jsonl`, `.cursor`, `.mode`, `.mute`, `.follow`, `.held` and the role's keys in `wake-failures.json`; under the marks directory `<old>.chat`, `.peer`, `.owner-words`, `.owner-at` and the directory `<old>/`; under the state directory `activity/<old>.json` with its `name` field, the role's keys in `activity/status.json` and `activity/waiting.json`, `hours/<old>.json`, `asks/<old>.jsonl` and `link/<connection>.<old>.json`.
Entries of the connection file that are patterns SHALL be named, not rewritten; on a bridge without the registry writer the wake list SHALL be named, not touched.
A rename record under the state directory SHALL exist from before the first write until after the last, so a run stopped anywhere — the server renamed and nothing local moved included — finishes on the next run of the same command.
Each step SHALL check presence first and report "moved" or "not there"; a rerun that finds the record SHALL finish the rename and say what was moved and what was not there, and a rerun of a finished rename without its record SHALL be refused with exit 10 ("not in the chat") and write nothing, because the new role's own token proves nothing about connection entries and shared-file keys that name a role no longer on this machine.
An event log appended under the old name after the move SHALL be appended to the new one by the next run; any other old-name file found next to its new-name file SHALL be named and left.
Files of other roles and the keys of other roles in the shared files MUST NOT change. Test: `tests/test_botadmin.py` (RenameLocal) — NEW

#### Scenario: stopped after the server, run again
- **WHEN** the first run patched the bot and failed before moving the token file, and the owner runs the same command again
- **THEN** the second run reports the server step done ("@owner-ai-delegate already, same id"), moves every local item, starts the units it stopped and exits 0; a third run, the record gone, is refused with exit 10 and writes nothing
Test: `tests/test_botadmin.py` (RenameLocal.test_resume_and_twice) — NEW

#### Scenario: the units are stopped meanwhile
- **WHEN** the bridge and the dispatcher are active and a step of the local half fails
- **THEN** both were stopped before the first local move and are active again after the run
Test: `tests/test_botadmin.py` (RenameLocal.test_units_restarted_on_failure) — NEW

#### Scenario: a neighbour role is untouched
- **WHEN** roles ext-ai and review share the inbox, marks and activity directories and the `CONFIRMERS` key, and ext-ai is renamed
- **THEN** every file of review and its keys and entries are byte-identical before and after, and `CONFIRMERS=ext-ai:ann,review:bob` becomes `CONFIRMERS=ai-delegate:ann,review:bob`
Test: `tests/test_botadmin.py` (RenameLocal.test_neighbour_untouched) — NEW

#### Scenario: a stray old-name event
- **WHEN** after a finished rename another session appends an event to `ext-ai` and the owner runs the command again
- **THEN** the event is appended to `ai-delegate.jsonl` after its last line, `ext-ai.jsonl` is gone, and the cursor is unchanged
Test: `tests/test_botadmin.py` (RenameLocal.test_stray_event_merged) — NEW

### Requirement: The owner moves all their bots to a new prefix in one operation
When the owner's [bot prefix](../../../../../docs/glossary.md#bot-prefix) changes — their login changed on the server, or they claimed another prefix with `/bot prefix` — `aimost bot rename --all <old> <new> [--via C]` SHALL rename every bot of the batch from `<old>-<rest>` to `<new>-<rest>` by one operation; `--all` SHALL NOT go with `--shared` or `--prefix`.
The batch SHALL be every bot, enabled or disabled, the server lists with the owner as its owner (`GET /bots?include_deleted=true`) whose login starts with `<old>-`, except a login that starts with a longer prefix the owner also holds; it MUST NOT include a person's account, a bot of another owner even when its login starts with `<old>-`, or a shared bot (no prefix).
A disabled bot SHALL be renamed and stay disabled, and its pair SHALL carry the marker "disabled" in the dry run and the result.
The owner SHALL be the person the connection's `OWNER` names; when `OWNER` no longer answers on the server (the login change), the person `<new>` names, and the batch is still only the bots the server lists with that person's user id as their owner.
`<new>` SHALL be the owner's current login, or a prefix the owner holds or last claimed (admin spec, the prefix check of `bot-prefix-rename`); with an admin token the CLI SHALL refuse a `<new>` that is another person's login or under which a live bot of another owner exists.
Without `--apply` it SHALL print the dry run — every `@<old>-<rest> → @<new>-<rest>` pair, a disabled bot's pair marked "disabled", the bots that stay and why, every target login already held with its holder, the local items per role and the residue — and write and send nothing.
Validation SHALL be all or nothing: an invalid target login, a target held by any user or bot other than the same bot, an empty batch, or a live session of a role whose name changes SHALL refuse the whole batch before any write, with the exit codes of the single form (2, 9, 10, 8), and 7 for a `<new>` that is someone else's.
With `--apply` the CLI SHALL write the batch record `<state>/rename/prefix-<old>.json` (the pairs with bot ids) before the first write, rename on the server pair by pair in the order of the old logins, each patched and read back as in the single form, and only after the last pair run one local half; with no admin token it SHALL send one `bot-prefix-rename` request (admin spec) and say that after the press `aimost bot rename --all <old> <new> --local --apply` moves the local state, refused while any role's own token still answers its old login.
A rerun of the same command SHALL take its pairs from the record, recognise a pair whose bot already answers the new login with the same id as renamed earlier, rename the rest and finish the local half; the record SHALL be removed after the last step, and a finished batch rerun SHALL be a no-op that says so.
Every run with `--apply`, `--local` included, SHALL hold one lock per old prefix on the machine; a second run SHALL be refused with exit 1 and write nothing.
The local half SHALL be the one of "A rename moves the role's local state in a fixed order and resumes", run once with the units stopped once: a role whose name starts with `<old>-` (named with its prefix) SHALL be renamed to `<new>-<rest>` by it, a role whose name carries no prefix SHALL keep its name and its files; in the connection file the logins in `BOT_SERVICE`, the `<old>:` entries of `BOT_OWNERS`, and `OWNER` when it is `<old>` and no longer answers SHALL be rewritten to `<new>`.
The result SHALL list per role what its running session needs: nothing for a role whose name stayed (it posts with the same token, and the bridge restart gives it the new login), and the residue of the single form for a role whose name changed.
After the last pair the old prefix SHALL be free at once, with no hold period.
The reverse is the batch `aimost bot rename --all <new> <old>`, accepted once `<old>` is the owner's again (their login, or claimed again with `/bot prefix <old>`). Test: `tests/test_botadmin.py` (RenameAll) — NEW

#### Scenario: the dry run lists every pair
- **WHEN** ann holds `ep` and claimed `pn`, owns @ep-review, @ep-deploy and a disabled @ep-old, bob owns @ep-x, and ann runs `aimost bot rename --all ep pn`
- **THEN** the dry run lists @ep-deploy → @pn-deploy, @ep-old → @pn-old marked "disabled" and @ep-review → @pn-review, @ep-x as not hers and staying, the local items of roles review and deploy (names unchanged, nothing to move) and the residue; no file changed, no request posted, no API write sent
Test: `tests/test_botadmin.py` (RenameAll.test_dry_run_lists_every_pair) — NEW

#### Scenario: a disabled bot is renamed and stays disabled
- **WHEN** ann owns @ep-review and a disabled @ep-old and runs `aimost bot rename --all ep pn --apply` with an admin token
- **THEN** the bots are read with `include_deleted=true`; @ep-old becomes @pn-old with the same id and is still disabled, the result marks it "disabled", and `GET /users/username/ep-old` answers 404
Test: `tests/test_botadmin.py` (RenameAll.test_disabled_bot_included) — NEW

#### Scenario: one taken target refuses the batch
- **WHEN** a person already holds the login @pn-review and ann runs `aimost bot rename --all ep pn --apply`
- **THEN** exit code 9 naming @pn-review and its holder; @ep-deploy is not renamed either, no batch record is written, nothing changed on disk
Test: `tests/test_botadmin.py` (RenameAll.test_one_taken_target_refuses_all) — NEW

#### Scenario: stopped midway, run again
- **WHEN** the first `--apply` renamed @ep-deploy and failed on @ep-review, and ann runs the same command again
- **THEN** the second run reports @pn-deploy as renamed earlier (same id), renames @ep-review, runs the local half once and exits 0; a third run says the batch is finished and exits 0
Test: `tests/test_botadmin.py` (RenameAll.test_resume_after_partial) — NEW

#### Scenario: the owner's login changed
- **WHEN** the server renamed the person ann to anna, the connection still says `OWNER=ann` and `BOT_OWNERS=ann:ann`, and the owner runs `aimost bot rename --all ann anna --apply` with an admin token
- **THEN** @ann-review becomes @anna-review with the same id, the role review keeps its token file, the connection says `OWNER=anna` and `BOT_OWNERS=anna:anna`, and the result says for review "name unchanged — nothing to restart"
Test: `tests/test_botadmin.py` (RenameAll.test_login_change) — NEW

#### Scenario: a role named with its prefix
- **WHEN** the role `ep-review` (its token file `bots/<connection>/ep-review`) is in the batch and its session is live
- **THEN** exit code 8 naming the session, nothing renamed; once the session ended, the run renames the bot and moves the role's local state to `pn-review` as the single rename does, and the result names `/rename pn-review` for its session
Test: `tests/test_botadmin.py` (RenameAll.test_role_named_with_prefix) — NEW

### Requirement: The bridge suggests the prefix rename after the owner's login changed
The [bridge](../../../../../docs/glossary.md#bridge) SHALL check, at its start and then once an hour per connection, whether the owner's login changed.
The owner id is the id `OWNER` answered the first time it named a person, remembered in `<state>/link/<connection>.owner.json`.
Without that memory the person `OWNER` answers as is the owner and is remembered from then on; the bots' owner as the admin token of this machine reads it (`GET /bots/{id}`) never takes the place away, so an earlier admin's ownership of the bots, or bots made before the account existed, do not make that admin the owner.
One stop remains: when the admin token's own holder made every bot named under `OWNER`, is another person than the one `OWNER` answers as, and that person's account is younger than the earliest of those bots (`create_at` of both), the bridge stops, naming `OWNER` and the one action that helps — set `OWNER` to the holder's login, or write the owner's id into the memory file.
Where `OWNER` answers nobody, the one id other than the admin token's holder that owns those bots is the owner; where there is none, the bridge stops as before.
Accepted: a stranger who took the stale login passes as the owner when there is no memory and the stop does not apply — no admin token on the machine, bots made by another account than the holder's, or a stranger older than the bots.
The login changed when `GET /users/{owner id}` answers a login other than `OWNER` — `OWNER` answering 404 or naming another person's id included.
When it changed, the bridge SHALL resolve the owner by that id, count only that id's words as the owner's, and serve as usual instead of stopping; when `OWNER` answers nobody and neither a memory nor the admin token names the owner it SHALL stop as before, naming `OWNER`.
It SHALL then post one card, to the owner alone, in the direct messages between the owner and the connection's service bot (`BOT_SERVICE`), or the first bot of the batch by login order when there is none: "Your login changed: `<old>` → `<new>`", the dry run of `aimost bot rename --all <old> <new>` (every pair, a disabled bot's pair marked "disabled", the bots that stay and why, every taken target with its holder, the roles whose names change), what stays, the command it stands for, and the buttons "✅ Rename" and "❌ Not now"; when the dry run refuses, the card SHALL say why and carry no rename button; the dry run refuses also on a machine with neither an admin token nor the admin role's bot (`ADMIN_BOT`, else `admin`), because the press's command could only stop at exit 2, and the card then names what is missing.
The card SHALL be posted once per change: a mark `<state>/prefix-suggest/<connection>.json` (`old`, `new`, the pairs with ids, the post id, the answer) keeps a restart and the hourly check from posting it again, "❌ Not now" ends the suggestion for that change, a new card comes only for a different `<new>`, none comes while a batch record of `<old>` exists, and the mark SHALL be removed when the batch finishes.
Nothing SHALL be renamed and nothing local SHALL move until the press; the press SHALL count only by the owner's id, not by co-owners or confirmers.
The press SHALL run the batch by the same path as `aimost bot rename --all <old> <new> --apply`, in a transient user unit so that it outlives the stop of the bridge's own unit: with an admin token it renames and moves the local state; without one it sends the one `bot-prefix-rename` request whose ✅ at the edge is the confirmation, and the result names `aimost bot rename --all <old> <new> --local --apply`.
The card's fingerprint SHALL bind the pairs and ids, so a press after the batch changed is refused and the card is replaced by one with the fresh dry run. Test: `tests/test_link.py` (PrefixSuggest) — NEW

#### Scenario: the login changed, one card
- **WHEN** the server renamed ann to anna, the connection says `OWNER=ann`, ann owns @ann-review and a disabled @ann-old, and the bridge starts
- **THEN** the bridge serves with the owner found by id instead of stopping, and one card in anna's direct messages with the service bot reads "Your login changed: `ann` → `anna`" and lists @ann-review → @anna-review and @ann-old → @anna-old marked "disabled", with "✅ Rename" and "❌ Not now"; no bot is patched, no request is posted and no local file moves
Test: `tests/test_link.py` (PrefixSuggest.test_login_change_one_card) — NEW

#### Scenario: an earlier admin made the bots
- **WHEN** the bots `ann-*` were made with another admin's token (ops), `OWNER=ann` still answers as a person older than the bots, nothing changed and there is no memory
- **THEN** ann is the owner and remembered, and no card "ann → ops" is posted
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_an_earlier_admins_bots_do_not_take_the_owner_who_answers) — NEW

#### Scenario: bots made before the account existed
- **WHEN** an earlier admin (ops, not the token holder) made the bots `ann-*` before ann's account existed, `OWNER=ann` answers as a person younger than the bots, and there is no memory
- **THEN** ann is the owner and remembered, and no card "ann → ops" is posted
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_bots_made_before_the_account_existed_do_not_take_the_owner_who_answers) — NEW

#### Scenario: a stranger took the old login
- **WHEN** the owner made the bots with their own admin token, the login changed `ann` → `anna`, a stranger took `ann` afterwards and there is no memory
- **THEN** the bridge stops naming `OWNER`, `OWNER=anna` and the memory file, and remembers nobody, because the stranger was made after the bots and the admin token's holder made them all
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_a_person_made_after_the_bots_cannot_be_their_owner, test_the_stop_names_the_one_action_that_helps) — NEW

#### Scenario: the owner holds the admin token and a bot is older than the account
- **WHEN** the owner's own admin token made the bots, one of them is older than the owner's account, `OWNER` answers the owner, and there is no memory
- **THEN** the bridge starts with the owner remembered
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_the_owner_with_their_own_admin_token_does_not_stop_when_a_bot_is_older_than_the_account) — NEW

#### Scenario: no admin token and no memory
- **WHEN** the machine holds only the roles' bots, there is no memory, and a stranger holds the login `OWNER` names
- **THEN** the person `OWNER` answers as is the owner, as before this change
Test: `tests/test_link.py` (PrefixSuggestBotToken.test_without_a_memory_and_an_admin_token_the_person_owner_answers_as_is_the_owner) — NEW

#### Scenario: no way to send the request
- **WHEN** the machine holds only the roles' bots, neither an admin token nor the admin role's bot, and the login changed
- **THEN** the card says "neither an admin token nor a bot of the admin role" and carries no button, and the hourly check does not post it again while the cause stands
Test: `tests/test_link.py` (PrefixSuggestBotToken.test_without_an_admin_token_and_an_admin_role_bot_the_card_has_no_button) — NEW

#### Scenario: no repeat
- **WHEN** the bridge restarts twice and the hourly check runs three times with the same change, and the owner then presses "❌ Not now"
- **THEN** exactly one card was posted, and none follows after "Not now"; a later rename of the person to annie brings one new card for `ann` → `annie`
Test: `tests/test_link.py` (PrefixSuggest.test_dedup) — NEW

#### Scenario: only the owner's press runs it
- **WHEN** a co-owner of the connection presses "✅ Rename", and then anna presses it
- **THEN** the co-owner's press changes nothing; anna's press starts `aimost bot rename --all ann anna --apply` in a transient user unit, which without an admin token posts one `bot-prefix-rename` request, and the direct messages name `--local --apply` for after the edge's ✅
Test: `tests/test_link.py` (PrefixSuggest.test_press_runs_the_batch) — NEW

#### Scenario: the batch changed before the press
- **WHEN** anna creates @ann-new between the card and her press
- **THEN** the press is refused, nothing is renamed, and the card is replaced by one that lists @ann-new → @anna-new too
Test: `tests/test_link.py` (PrefixSuggest.test_changed_before_press) — NEW

### Requirement: Status and the directory follow a rename
After a rename `/agent status <new>` SHALL answer for the bot under its new login, and the heartbeat SHALL name the new role from its first write after the bridge restart.
The agent directory SHALL carry the bot under its new login from its next publication on, with its description unchanged; the rename's result SHALL name `aimost agents publish`.
Buttons posted by the bot before the rename SHALL keep working: they are bound to its user id and owner, which a rename does not change. Test: `tests/test_commands.py` (StatusWho.test_renamed_bot), `tests/test_agents.py` (Table.test_renamed_bot), `tests/test_edge.py` (OwnerKeys.test_rename_keeps_buttons) — NEW

#### Scenario: after the rename
- **WHEN** @owner-ext-ai was renamed to @owner-ai-delegate and the owner calls `/agent status ai-delegate`
- **THEN** the answer is the bot's row under @owner-ai-delegate; the next `aimost agents publish` shows that login with the old description
Test: `tests/test_commands.py` (StatusWho.test_renamed_bot), `tests/test_agents.py` (Table.test_renamed_bot) — NEW

#### Scenario: a button from before the rename
- **WHEN** the owner presses a confirmation button the bot posted under its old login
- **THEN** the edge accepts it as before, without a new owner lookup failing
Test: `tests/test_edge.py` (OwnerKeys.test_rename_keeps_buttons) — NEW
