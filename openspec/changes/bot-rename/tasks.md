# Tasks — renaming a role's bot in place

## 0. Probe the server before any code (answers design Q1–Q4 and Q11)

- [ ] Against the disposable Mattermost of `tests/integration/`: create a bot with a token, a preference, a channel membership and a post that mentions it; rename it with `PUT /bots/{id}` (`username`, `display_name`) using the edge's token; record the answer for a name a person holds and for a name a deactivated user holds (Q1), any system post or notification and how the old mention renders (Q2), and whether the token, the preference and the membership survive (Q3).
- [ ] With a non-admin user granted `manage_bots` only, patch a bot it does not own and record the answer (Q4).
- [ ] Disable a bot, list `GET /bots` with and without `include_deleted=true` (with the edge's token and with a non-admin owner's token), rename the disabled bot with `PUT /bots/{id}`, and record whether it is listed, whether the patch is accepted, and whether it is still disabled afterwards (Q11).
- [ ] Record the answers in `design.md` (Q1–Q4 and Q11 closed) before group 2 starts.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it.BotRenameProbe -v` — the check must catch: a token that stops answering after the rename, a membership or preference lost, a taken name the server accepts, a disabled bot missing from the `include_deleted=true` list, a disabled bot enabled by its rename, and a recorded answer the server does not give.

## 1. The executor action `bot-rename` (red first)

- [ ] Write the failing tests first: `tests/test_admin.py` (BotRename: rename own, display name kept, refusals, rollback, rollback name taken; AnyPerson.test_rename_own_and_foreign; Refusals.test_api_paths for a bot patch outside the bot actions).
- [ ] Add `bot-rename` to `ACTIONS` and `ACTIONS_HELP`; `validate` takes `{"username", "new_username"}`, both under `NAME` and the server's username rule, not equal.
- [ ] `plan`: the ownership and origin checks of `bot-delete`, a disabled bot refused, the new name free (`GET /users/username/<new>` answers 404), the prefix rule against the owner's login and `prefix_holder`; the lines of the dry run, the edge's own settings naming the old login.
- [ ] Path list: `PUT /bots/{id}` for `bot-create`, `rollback:bot-create`, `bot-rename` and `rollback:bot-rename` only.
- [ ] `execute`: the patch (no `description`; `display_name` only when it equals the old login), read again, `done` only when both reads agree; the copy keeps the old login and display name.
- [ ] `rollback_plan` and `execute_rollback`: the old name free, patch back, read again; refused naming the holder otherwise.
- [ ] `request.bot_request` builds the `bot-rename` request; the press counts only by the bot's owner.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_admin -v` — the check must catch: a rename of a foreign bot or a person reaching a write, a patch that sends `description` or overwrites a chosen display name, a new login under another person's prefix accepted, a taken name reaching the patch, a `done` while the old login still answers, a bot patch sent by any other action, and a rollback onto a taken name.

## 2. The CLI `aimost bot rename` (red first)

- [ ] Write the failing tests first: `tests/test_botadmin.py` (Rename: plan writes nothing, with an admin token, local waits for the server, refusals), `tests/test_admin.py` (Requester.test_bot_rename_asks).
- [ ] Parse `rename <old> <new>`, `--apply`, `--local`, `--shared`, `--prefix`, `--via` in `cli_bot`; update the module docstring and exit codes (8 a live role, 9 the new name is taken, 10 no bot to rename).
- [ ] Without `--apply`: the plan from the server's answers and the local items, the open questions and unconsumed confirmations by count, the residue; nothing written or sent.
- [ ] With an admin token: `botadmin.rename` — the checks, the live-role refusal, the patch and the read-back, then the local half of group 3.
- [ ] Without one: send the request; `--local --apply` checks `GET /users/me` with the role's own token and refuses while it answers the old login or the chat cannot be asked.
- [ ] The residue: the session's name, routes and `services` lines, pattern entries, the description, the edge's settings, `aimost agents publish`, and `--local --apply` on the owner's machine when nothing was here to move.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin tests.test_admin -v` — the check must catch: a plan that touches a file or sends an API write, a `--local` that moves state while the role's token answers the old login, a rename of a live role or with a silent live-session view that writes anything, and a taken new name that reaches the server.

## 3. The local half: order, resume, neighbours (red first)

- [ ] Write the failing tests first: `tests/test_botadmin.py` (RenameLocal: resume and twice, units restarted on failure, neighbour untouched, stray event merged).
- [ ] The rename record under the state directory: written before the first write, removed after the last; a run that finds it resumes.
- [ ] Stop the active units among `aimost-link.service` and `aimost-dispatch.service`, start exactly those again in a `finally`.
- [ ] The ordered moves of the spec, each "moved" / "not there"; the inbox moved under the old inbox's flock; keys of shared JSON files renamed by atomic replace; `activity/<new>.json`'s `name` rewritten.
- [ ] The connection file: exact entries rewritten in place, pattern entries named.
- [ ] The wake entry through `aimost wake show`, `add`, `rm` of the `wake-adapters` change, add before remove; without that writer the wake list named, not touched.
- [ ] Stray old-name event logs appended to the new ones; other stray files named.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin -v` — the check must catch: a step that fails on a second run, a run stopped after the server half that does not finish, a unit left stopped after a failed step, a changed byte in another role's files, keys or connection entries, a pattern entry rewritten, a wake entry written past the registry writer, and a stray event lost or put before the cursor.

## 4. The prefix rename `--all` and `bot-prefix-rename` (red first)

- [ ] Write the failing tests first: `tests/test_botadmin.py` (RenameAll: dry run lists every pair, disabled bot included, one taken target refuses all, resume after partial, login change, role named with its prefix), `tests/test_admin.py` (BotPrefixRename: one card for the whole batch, disabled bot included, old prefix released at once, refusals, partial then rest, changed before the press, rollback, rollback name taken; AnyPerson.test_prefix_rename_own_and_foreign; Requester.test_bot_prefix_rename_asks; Refusals.test_api_paths for `include_deleted` outside the batch), `tests/test_commands.py` (BotPrefix.test_free_after_prefix_rename).
- [ ] `executor`: `bot-prefix-rename` in `ACTIONS`, `ACTIONS_HELP`, the `PUT /bots/{id}` path list and the `include_deleted` parameter of `GET /bots` (this action and its rollback only); `validate` takes `{"owner", "prefix", "new_prefix"}`; `plan` derives the batch from `GET /bots?include_deleted=true` by owner id and `<prefix>-`, enabled and disabled alike, a disabled pair marked "disabled", checks `new_prefix` against the owner's login, `prefix_holder` and `active_prefix`, refuses the whole batch on one bad or taken target, and binds the pairs with ids in `resolved`.
- [ ] `execute`: the pairs in the order of the old logins, each patched and read back as `bot-rename`; one journal line, `done n of n` or `partial` with the failed pair; a later dry run names pairs renamed earlier; `rollback_plan` and `execute_rollback` rename all back in reverse order, refused as a whole when any old login is taken.
- [ ] `request.bot_request` builds `bot-prefix-rename`; the press counts only by the owner.
- [ ] `cli_bot`: `rename --all <old> <new>`, refusing `--shared` and `--prefix`; the owner from `OWNER`, or from `<new>` when `OWNER` no longer answers; the dry run, the exit codes of the single form and 7 for a `<new>` that is someone else's.
- [ ] No hold of the old prefix: nothing written for it after the last pair; `prefix_holder` decides alone.
- [ ] `botadmin`: the batch read with `include_deleted=true`, the disabled pairs renamed and left disabled; the batch record `<state>/rename/prefix-<old>.json`, the server pairs, then one local half of group 3 for the roles named with their prefix; `BOT_SERVICE`, `BOT_OWNERS` and `OWNER` rewritten; the per-role residue for running sessions; `--local` checks every role's own token.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin tests.test_admin tests.test_commands -v` — the check must catch: a bot of another owner or a person's account in a batch, a batch with one taken target renaming any bot or writing a record, a card per bot instead of one, a press accepted after the batch changed, a rerun that patches a pair already renamed or loses the rest, a role without a prefix whose files move, `OWNER` rewritten while it still answers, the old prefix still held after the last pair or held by any record, a disabled bot of the owner left out of the batch or enabled by its rename, and a single `bot rename` that changes a prefix.

## 5. The bridge suggests the prefix rename after a login change (red first)

- [ ] Write the failing tests first: `tests/test_link.py` (PrefixSuggest: login change one card, dedup, press runs the batch, changed before press) against a fake server where the owner's id answers a new login.
- [ ] `linkctx`: the owner id from the connection's bots named under `OWNER` (`GET /bots/{id}`, shared bots left out); `link` resolves the owner by that id instead of stopping on a 404 `OWNER`, and stops as before when no common id is found.
- [ ] The check at start and once an hour; on a change, the dry run of the batch and one card to the owner in the direct messages with `BOT_SERVICE` (or the first bot of the batch), "✅ Rename" / "❌ Not now", no rename button when the dry run refuses.
- [ ] The mark `<state>/prefix-suggest/<connection>.json`: one card per change, none after "Not now", none while a batch record exists, removed when the batch finishes.
- [ ] The press: only by the owner's id; the fingerprint of the pairs and ids checked; `aimost bot rename --all <old> <new> --apply` started in a transient user unit; the result posted in the same direct messages.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_link -v` — the check must catch: a bot patched, a request posted or a local file moved before the press, a second card for the same change (restart, hourly check, after "Not now"), a card to anyone but the owner, a co-owner's press accepted, a press after the batch changed that runs, the stale `OWNER` login's words counted as the owner's, and a bridge that stops on a login change it could resolve.

## 6. Status, directory and buttons afterwards

- [ ] Write `tests/test_commands.py` (StatusWho.test_renamed_bot), `tests/test_agents.py` (Table.test_renamed_bot) and `tests/test_edge.py` (OwnerKeys.test_rename_keeps_buttons) against a fake server where the bot's id answers the new login.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_commands tests.test_agents tests.test_edge -v` — the check must catch: `/agent status <new>` not finding the bot, a directory row under the old login or with a changed description, and a button from before the rename refused.

## 7. Over the disposable Mattermost, and the spec gates

- [ ] `tests/test_admin_it.py` (BotRename.test_rename_on_a_real_server, BotPrefixRename.test_batch_on_a_real_server, with a disabled bot in the batch) and `tests/test_botadmin.py` (Real) for the admin-token rename.
- [ ] Spec gates green after the delta is applied.

Verify: `AIMOST_IT=1 python3 -m unittest tests.test_admin_it tests.test_botadmin -v` and `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: a token that does not answer the new login after a real rename or a real batch, a disabled bot not renamed or enabled by a real batch, a membership lost, and a requirement without its `Test:` line.
