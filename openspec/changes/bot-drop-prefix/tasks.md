# Tasks — a role's bot loses its owner prefix in place

## 1. Names and the target rule, red first
- [ ] `botadmin.drop_names(conn, role, prefix)` returns `(<prefix>-<role>, <role>)`; Refused 2 for a role named with its prefix, for a bare login outside the server's username rule or a reserved one, and for `shared`.
- [ ] The executor's parse and plan accept the field `drop_prefix` and require the new login to equal the old one without the owner's longest owned prefix; a plain `bot-rename` still refuses a change of prefix.
- [ ] Tests first, red on the shipped code: the two functions above, and the refusal text of the dry run that `request.refusal` maps to exit codes.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin.DropNames tests.test_admin.BotRename -v`

## 2. The server half and the local half
- [ ] Extract the patch and read-back of `rename` into one function used by `rename` and `drop_prefix`; the existing rename tests stay green unchanged.
- [ ] `botadmin.drop_prefix(conn, api, role, prefix, apply, local)`: the server checks of `rename` (`_server_checks`), no session refusal, the record `<state>/rename/<role>.json` with `"kind": "drop-prefix"`, the patch, the units stopped once (`_with_units`), the connection file's `BOT_SERVICE` login rewritten (`_env_rewrite` with the role as both names), the units started, the record removed.
- [ ] `rename` of a role with an unfinished drop record is refused with exit 9.
- [ ] Executor: execute and read back as `bot-rename`; the card names the lost prefix, the dead old mentions, the directory's "shared" row and, for the last bot under a claimed prefix, the released claim; the rollback post names the bridge restart instead of `aimost bot rename <new> <old>`; `request.bot_request` takes `drop_prefix`.
- [ ] `aimost bot rm`: refuse, exit 2, when the login by the rule is not in the chat and the role's own token answers another login.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin tests.test_admin -v`, then `python3 -m unittest tests.test_admin_it.BotRename -v` on the disposable Mattermost.

## 3. The command and the docs
- [ ] `cli_bot._rename`: `--drop-prefix` takes one name, refuses `--shared`, `--all` and `--owner-id` (exit 2), goes through the admin token, the edge request or `--local` as the single rename does; the docstring and the exit-code list name it.
- [ ] The plan's residue names the later `--shared` of `bot rm` and `bot rename` for this role, `aimost agents publish`, the edge settings that name the old login and the bot description.
- [ ] `openspec archive` at close-out; the glossary needs no new term.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_botadmin tests.test_admin tests.test_openspec_shape tests.test_glossary tests.test_prose_lines -v` and the full suite `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests`.
