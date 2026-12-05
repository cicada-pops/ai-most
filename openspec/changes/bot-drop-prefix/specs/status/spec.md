## MODIFIED Requirements

### Requirement: The owner renames a role's bot in place
`aimost bot rename <old> <new>` SHALL rename the role's own bot on the server without creating a new one — the same user id, tokens, posts, threads, channels and owner (admin spec, "Renaming a bot keeps its account") — and move the role's local state from `<old>` to `<new>`; both logins SHALL be built by the rule of `aimost bot add` with the same `--shared` and `--prefix`, so the new login keeps the old one's prefix; the one form that removes the prefix is `--drop-prefix` (requirement "The owner drops a role bot's prefix in place").
The one exception is the prefix rename `aimost bot rename --all <old prefix> <new prefix>` (requirement "The owner moves all their bots to a new prefix in one operation"): it changes the prefix and keeps each role's part, and only for every bot of the owner under the old prefix at once; the single form never changes a prefix and, with `--drop-prefix`, only removes it.
Without `--apply` it SHALL print the plan — both logins, the server step, each local item with "present" or "not there", the role's open questions and unconsumed confirmations by count with the advice to settle them first, and the residue — and write nothing and send nothing.
With `--apply` and an admin token the CLI SHALL patch the bot and check by reading again that the new login answers with the same id and the old one answers 404, then move the local state; with `--apply` and no admin token it SHALL send a `bot-rename` request of the admin plugin (admin spec) and say that after the press `aimost bot rename <old> <new> --local --apply` moves the local state.
`--local` SHALL touch nothing on the server and SHALL be refused unless the role's own token answers `GET /users/me` with the new login, and when the chat cannot be asked.
The rename MUST NOT happen, before any write, for: a name outside the role rule or a bot login outside the server's username rule, or the same name (exit code 2); an old login that is a person's account (exit code 4); a bot owned by someone else (exit code 7); a live session named `<old>` or `<new>` in the [bridge](../../../../../docs/glossary.md#bridge)'s live-session view, an active `services` unit of the role, or a view that does not answer (exit code 8, naming what to end first); a new login any user or bot holds, or local state under the new name that no unfinished rename explains (exit code 9, naming it); an old bot that is not in the chat or is disabled while no unfinished rename of it is recorded (exit code 10).
The result SHALL end with the manual residue, each with its exact command: give the role's session the new name (`/rename <new>` in the resumed session, or `claude -n <new>`), the lines naming the role in the routes file and in `<config>/services`, pattern entries of the connection file, a bot description that names the old role, the edge's settings that name the old login, and `aimost agents publish` for the directory; executed on a machine without the role's local state, it SHALL name `--local --apply` on the [owner](../../../../../docs/glossary.md#owner)'s machine. Test: `tests/test_botadmin.py` (Rename), `tests/test_admin.py` (Requester.test_bot_rename_asks)

#### Scenario: the plan first
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate` with no `--apply`
- **THEN** the plan names @owner-ext-ai → @owner-ai-delegate, each local item with its state, "open questions: 1 — answers to them go to the old name, settle them first", and the residue; no file changed, no request posted, no API write sent
Test: `tests/test_botadmin.py` (Rename.test_plan_writes_nothing)

#### Scenario: rename with an admin token
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate --apply` and holds an admin token
- **THEN** `GET /users/{id}` answers `owner-ai-delegate` with the old id, the token file is `bots/<connection>/ai-delegate` and answers `GET /users/me`, `ai-delegate` stands in `SESSIONS` where `ext-ai` stood, every local item is under the new name, and the result ends with the residue
Test: `tests/test_botadmin.py` (Rename.test_with_admin_token), `tests/test_botadmin.py` (Real, on the disposable Mattermost)

#### Scenario: rename through the admin plugin
- **WHEN** the owner runs `aimost bot rename ext-ai ai-delegate --apply` without an admin token
- **THEN** a `bot-rename` request in the admin log channel and the hint to run `--local --apply` after the press; that command run before the press is refused because the role's token still answers `owner-ext-ai`, and run after it moves the local state
Test: `tests/test_admin.py` (Requester.test_bot_rename_asks), `tests/test_botadmin.py` (Rename.test_local_waits_for_the_server)

#### Scenario: refusals
- **WHEN** the new name is `ai_delegate!`, or equals the old one, or @owner-ai-delegate is a person's account, or the bot belongs to someone else, or the session named ext-ai is open, or `claude agents --json` does not answer
- **THEN** exit codes 2, 2, 9, 7, 8 and 8; nothing written on the server or on disk
Test: `tests/test_botadmin.py` (Rename.test_refusals)

## ADDED Requirements

### Requirement: The owner drops a role bot's prefix in place
`aimost bot rename <role> --drop-prefix [--prefix <p>] [--apply] [--local] [--via C]` SHALL rename the role's own bot from `<p>-<role>` to `<role>` — `<p>` being `--prefix`, else the connection's `OWNER` — with the same user id, tokens, posts, threads, channels and owner (admin spec, "Renaming a bot keeps its account"), and SHALL NOT change the role's name, its token file or its `SESSIONS` entry; it takes exactly one name, and `--shared`, `--all` and `--owner-id` with it are usage errors (exit code 2).
Without `--apply` it SHALL print the plan — both logins, the server step, the local step (the connection file's `BOT_SERVICE` login, "present" or "not there", and the restart of the bridge's units), what a drop changes for others (a mention of the old login reaches nobody; the directory shows the bot as "shared"; when it is the owner's last live bot under a claimed prefix, the prefix is released at once) and the residue — and write nothing and send nothing.
With `--apply` and an admin token the CLI SHALL write the rename record, patch the bot, read again that the bare login answers with the same id and the old one answers 404, then stop the active `aimost-link.service` and `aimost-dispatch.service`, rewrite the login in `BOT_SERVICE` where the connection file names it, start the units again (also when a step fails), and remove the record; with no admin token it SHALL send a `bot-rename` request with `drop_prefix` (admin spec) and say that after the press `aimost bot rename <role> --drop-prefix --local --apply` does the local half.
`--local` SHALL touch nothing on the server and SHALL be refused unless the role's own token answers `GET /users/me` with the bare login, and when the chat cannot be asked.
A live session of the role and an active `services` unit of the role MUST NOT refuse the drop, because the role's name, and every file keyed by it, does not change; until the units restarted the running bridge still routes a mention of the old login and not of the new one, and the result says so.
The drop MUST NOT happen, before any write, for: a role named with its prefix, which loses its name with it and is renamed by `aimost bot rename <role> <bare name> --shared` (exit code 2, naming that command); a bare login outside the server's username rule or a reserved one (exit code 2); a prefixed login that is a person's account (exit code 4); a bot owned by someone else (exit code 7); a bare login any user or bot holds (exit code 9, naming it); a prefixed bot that is not in the chat or is disabled while no unfinished drop of it is recorded, and a bot that already answers the bare login with no record of an unfinished drop — "already bare, nothing to drop" (exit code 10).
A rename of a role with an unfinished drop record SHALL be refused (exit code 9, naming the drop to finish first).
A rerun of the same command SHALL finish an unfinished drop from its record and say what was done; a rerun of a finished drop without its record is the "already bare" refusal and writes nothing.
The result SHALL end with the residue, each with its exact command: later `aimost bot rm` and `aimost bot rename` of this role need `--shared` to find the bot, `aimost agents publish` for the directory, the edge's settings that name the old login, a bot description that names the prefix, and `--local --apply` on the [owner](../../../../../docs/glossary.md#owner)'s machine when run where the role's state is not.
`aimost bot rm <role>` SHALL refuse, with exit code 2 naming the login and `--shared`, when the login by the prefix rule is not in the chat and the role's own token file answers another login; a token the chat refuses (401) says nothing. Test: `tests/test_botadmin.py` (DropNames, DropPrefix, Rm.test_refuses_a_stranded_bot), `tests/test_admin.py` (Requester.test_bot_drop_prefix_asks)

#### Scenario: the plan first
- **WHEN** the owner `ann` runs `aimost bot rename ai-most --drop-prefix` with no `--apply`
- **THEN** the plan names @ann-ai-most → @ai-most with the role `ai-most` unchanged, the `BOT_SERVICE` step and the restart of the units, the three consequences for others and the residue; no file changed, no request posted, no API write sent
Test: `tests/test_botadmin.py` (DropPrefix.test_plan_writes_nothing)

#### Scenario: a drop with an admin token and a live session
- **WHEN** the session `ai-most` is live and the owner runs `aimost bot rename ai-most --drop-prefix --apply` with an admin token
- **THEN** `GET /users/{id}` answers `ai-most` with the same id, the token file `bots/<connection>/ai-most` and the `SESSIONS` entry are untouched and the token answers `GET /users/me`, `BOT_SERVICE` names the bare login where it named the prefixed one, both units were stopped and are active again, and the exit code is 0
Test: `tests/test_botadmin.py` (DropPrefix.test_with_admin_token_and_a_live_session)

#### Scenario: a drop through the admin plugin
- **WHEN** the owner runs the same command without an admin token
- **THEN** one `bot-rename` request with `drop_prefix` goes to the admin log channel with the hint to run `--local --apply`; that command run before the press is refused because the token still answers `ann-ai-most`, and run after it restarts the units
Test: `tests/test_admin.py` (Requester.test_bot_drop_prefix_asks), `tests/test_botadmin.py` (DropPrefix.test_local_waits_for_the_server)

#### Scenario: stopped after the server, run again
- **WHEN** the first run patched the bot and failed before the units restarted, and the owner runs the same command again
- **THEN** the second run reports the server step done ("@ai-most already, same id"), finishes the local half, removes the record and exits 0; a third run is refused with exit 10 "already bare" and writes nothing
Test: `tests/test_botadmin.py` (DropPrefix.test_resume_and_twice)

#### Scenario: refusals
- **WHEN** the role is named `ann-ai-most`, or @ai-most is held by a person's account, or the bot belongs to someone else, or @ann-ai-most is not in the chat, or the bot already answers `ai-most`, or `--shared` goes with the flag
- **THEN** exit codes 2, 9, 7, 10, 10 and 2; nothing written on the server or on disk
Test: `tests/test_botadmin.py` (DropPrefix.test_refusals)

#### Scenario: a neighbour is untouched
- **WHEN** the roles `ai-most` and `review` share the connection file and the inbox directory, and `ai-most` drops its prefix
- **THEN** every file and every entry of `review` is byte-identical before and after
Test: `tests/test_botadmin.py` (DropPrefix.test_neighbour_untouched)

#### Scenario: rm finds a dropped bot
- **WHEN** the role `ai-most` dropped its prefix and the owner runs `aimost bot rm ai-most` without `--shared`
- **THEN** exit code 2 naming `@ai-most` and `--shared`; the token file and the `SESSIONS` entry stay and the bot is not retired
Test: `tests/test_botadmin.py` (Rm.test_refuses_a_stranded_bot)
