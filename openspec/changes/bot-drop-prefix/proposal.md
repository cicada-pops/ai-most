# A role's bot can lose its owner prefix in place

## Why

A role's bot login is `<prefix>-<role>`, the prefix being the connection's `OWNER` login or a claimed [bot prefix](../../../docs/glossary.md#bot-prefix); `aimost bot add <role> --shared` makes a bot whose login is the bare role.
`aimost bot rename <old> <new>` builds both logins in the same mode, and the edge's `bot-rename` refuses a new name that does not keep the old one's prefix, so a live prefixed bot cannot lose its prefix in place.
The one route to another prefix is the prefix rename of all the owner's bots, whose target is always `<new>-<rest>`.
An owner of a personal connection whose bots are all their own gets nothing from the prefix: `l17-ai-most` says what `ai-most` already says, in four more characters in every mention.
The only way to the short name today is a new account, which loses the bot's id, its threads and its posts.

## What changes

- `aimost bot rename <role> --drop-prefix [--prefix P] [--apply] [--local] [--via C]` renames the role's own bot from `<prefix>-<role>` to `<role>` — the same account, tokens, posts, threads, channels and owner.
  The role name, its token file and its `SESSIONS` entry do not change, so no local file moves; the local half rewrites the bot's login where the connection file names it (`BOT_SERVICE`) and restarts the bridge, which learns the login at its start.
  A live session of the role is not a reason to refuse.
- The same machinery as the rename: the plan without `--apply`, the admin token directly, otherwise a `bot-rename` request, the read-back, the resume record, `--local --apply` after the press.
- The edge's `bot-rename` takes one more target field, `drop_prefix`: with it the new login must be the old one with the owner's whole prefix removed, and nothing else; without it the action keeps refusing a change of prefix.
  The press, the owner-only rule, the journal and the 24 h rollback are the action's own.
- `aimost bot rm` refuses to forget a role locally when its login by the prefix rule is not in the chat but the role's own token answers another login, and names `--shared`: after a drop the rule `<prefix>-<role>` no longer finds the bot.
- Dropping the last bot under a claimed prefix releases the claim at once, as the prefix rename of the last bot does, and the card says so.

Out of scope: the batch `--all --drop-prefix` and the way back (giving a bare bot a prefix).

## Impact

- Specs: `admin` ("Renaming a bot keeps its account"), `status` ("The owner renames a role's bot in place", and a new requirement for the drop), `commands` ("A claimed bot prefix replaces the login in future bot names").
- Code: `src/aimost/botadmin.py` (`drop_names`, `drop_prefix`, the patch and read-back shared with `rename`, the `rm` guard), `src/aimost/cli_bot.py`, `src/aimost_admin/executor.py` (the `drop_prefix` target field, plan, rollback text), `src/aimost_admin/request.py`.
- Tests: `tests/test_botadmin.py`, `tests/test_admin.py`, `tests/test_admin_it.py`.
- Docs: the `cli_bot.py` docstring (no file under `docs/` or the README names the rename forms).
