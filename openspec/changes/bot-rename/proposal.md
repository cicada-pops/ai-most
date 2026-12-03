# A role's bot can be renamed in place: same account, new name, the role's local state follows

## Why

A role's name is in two places at once: the bot's login on the chat server (`<prefix>-<role>`) and every file the [bridge](../../../docs/glossary.md#bridge) keeps for the role on the [owner](../../../docs/glossary.md#owner)'s machine.
When a role's project is renamed — the role `ext-ai` became `ai-delegate` — nothing in the bridge renames it.
The owner's only route today is by hand: an admin's `mmctl --local bot update` or a REST patch on the server, then the token file, the connection's `SESSIONS`, the inbox, marks and activity files, and the wake list moved one by one, knowing the layout.
Retiring the bot and creating a new one is not a rename: it loses the bot's id, so its threads, its posts and its place in channels no longer belong to the role.

## What changes

- `aimost bot rename <old> <new>` renames the role's own bot in place — the same user id, tokens, posts, threads, channels and owner — and moves the role's local state from the old name to the new one.
  Without `--apply` it prints the plan and writes nothing; with an admin token `--apply` renames on the server over REST and then moves the local state; without one it sends a `bot-rename` request, and after the press `aimost bot rename <old> <new> --local --apply` moves the local state.
- A new executor action `bot-rename` of the admin plugin's [edge](../../../docs/glossary.md#edge) executor, next to `bot-delete`: it renames only the asker's own bot under the same [origin](../../../docs/glossary.md#origin) rules, behind the [confirmer](../../../docs/glossary.md#confirmer)'s button, with a dry run, a [journal](../../../docs/glossary.md#journal) line, and a 24 h rollback that renames the bot back.
- The new name keeps the old name's [bot prefix](../../../docs/glossary.md#bot-prefix) and must be free on the whole server; a person's account, someone else's bot, a retired bot and an unchanged name are refused.
- When the owner's prefix changes — their login changed on the server, or they claimed another prefix with `/bot prefix` — `aimost bot rename --all <old> <new>` renames every bot of theirs under `<old>-` to `<new>-` by one operation, the only way a bot changes its prefix.
  The batch is every bot of theirs under `<old>-`, enabled or disabled; its dry run lists every pair, a disabled bot's pair marked "disabled", the bots that stay (another owner's) and every taken target; one invalid or taken target refuses the whole batch, writing nothing.
  Pairs are renamed in order; a rerun recognises the pairs already renamed and finishes the rest; the local half runs once, renaming only roles named with their prefix and rewriting `BOT_SERVICE`, `BOT_OWNERS` and, after a login change, `OWNER`.
  Without an admin token it is one `bot-prefix-rename` request — one card listing all pairs, one press, one journal line, a 24 h rollback of the whole batch.
- The old prefix is released at once after the last pair, by the existing rule, with no hold period; that the old logins' mentions may then reach another owner's bot is an accepted risk.
- When the bridge finds that the owner's login changed — the login of the person who owns its bots is no longer the connection's `OWNER` — it suggests the prefix rename by one card with buttons in the owner's direct messages, listing the pairs of a dry run, once per change; nothing is renamed until the owner presses, and the press runs the same path as `aimost bot rename --all <old> <new> --apply`, with the same confirmation.
- The local state moves in a fixed order — the token file and the connection's role entries, the wake registry entry, the inbox, marks and state files, the role's keys in shared state files — with the bridge and the dispatcher stopped meanwhile; each step is safe to repeat, so a run that stopped midway, or a run after the server half alone, finishes on the next run.
- A rename is refused while a session of the role is live; what the CLI cannot change — a running session's name, hand-written files, the edge's own settings, the directory post until its next publication — is printed as the manual residue with the exact command for each.
- Nobody is told by a post: the only text is the CLI's result and the edge's confirmation post in the admin log channel.

## Impact

- Affected specs: `admin` (the `bot-rename` and `bot-prefix-rename` actions added; the closed action list and its API paths modified), `status` (the rename and the prefix rename from the CLI, its local moves, the bridge's suggestion after a login change, and what status and the directory show afterwards added), `commands` (a claim still renames nothing; the prefix rename is the one route across prefixes — modified).
- Affected code: `src/aimost_admin/executor.py` (validate, plan, execute, path list, rollback), `src/aimost_admin/request.py` (`bot_request` gains the rename), `src/aimost/botadmin.py` (the server rename with an admin token, the local moves, the residue), `src/aimost/cli_bot.py` (`rename`, `--all`, `--local`, `--apply`), `src/aimost/link.py` and `src/aimost/linkctx.py` (the owner found by the id that owns the bots, the suggestion card), `tests/test_admin.py`, `tests/test_botadmin.py`, `tests/test_admin_it.py`, `tests/test_commands.py`, `tests/test_agents.py`, `tests/test_link.py`.
- Depends on the `wake-adapters` change: the wake entry is moved through its registry writer, `aimost wake show`, `add` and `rm`; on a bridge without that writer the rename does not touch the wake list and names its line as residue.
- Overlaps the `bot-purge` change: both modify "A closed action list and an API path list" and both use exit code 8 for a live role; whichever lands second rebases its delta onto the other.
- The probe of the first task group settles the server's behaviour on a username change (`design.md`, Q1–Q4 and Q11); its answers decide texts and checks, not whether the rename ships.
- Out of scope: `/bot rename` as a chat command (with the other `/bot` lifecycle commands), a rename that moves a bot to another owner, a single bot moved alone to another prefix, renaming a person's account, and rewriting old posts that mention the old login.
