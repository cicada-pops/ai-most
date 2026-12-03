# Design: renaming a role's bot in place

## Decisions

### D1. The server step — the REST bot patch

Two ways change a bot's login on Mattermost 12:

- `PUT /api/v4/bots/{bot_user_id}`, "Patch a bot": a partial update, "Must have `manage_bots` permission", since server 5.10 (https://docs.mattermost.com/api/reference/patch-bot).
  The body is the server's `BotPatch` — `username`, `display_name`, `description`, each optional (https://github.com/mattermost/mattermost/blob/master/server/public/model/bot.go); the handler's only authorization is `SessionHasPermissionToManageBot` on the bot id, and the call is audited (https://github.com/mattermost/mattermost/blob/master/server/channels/api4/bot.go).
  The new username passes the server's `IsValidUsername`: 1 to 64 characters of `a-z0-9._-`, not one of `all`, `channel`, `matterbot`, `system` (https://github.com/mattermost/mattermost/blob/master/server/public/model/user.go).
- `mmctl --local bot update <bot> --username <new> --display-name <new>`, run on the server host over its local socket.

Chosen: the REST patch.
The bridge already sends it — `botadmin.add` re-describes a re-enabled bot with `PUT /bots/{id}` — and the edge's path list already holds it for `bot-create`; `mmctl` would need the server's socket in the edge container and a binary outside the path list, as `bot-purge` found for `mmctl user delete`.
The patch carries `username` always, and `display_name` only when the display name equals the old login (the bridge's own default, `display_name = name`); a display name the owner chose stays, and `description` is never sent.
The step is checked by reading again: `GET /users/{id}` answers the new username, `GET /users/username/<old>` answers 404.

### D2. The executor action `bot-rename`

`bot-rename` takes `{"username", "new_username"}`; ownership, origin and the press are exactly `bot-delete`'s — "own" is read from the server (`GET /bots/{id}?include_deleted=true`), an origin `*` acts only on the asker's own bot, a person named in `EDGE_ADMIN_ORIGINS` may also rename a bot of the edge owner, and the press counts only by the bot's owner.
The dry run refuses, before any button: a person's account, a bot of someone else, a disabled (retired) bot — "enable it first", an unchanged name, a new name outside `executor.NAME` or the server's username rule, a new name any user or bot already holds (`GET /users/username/<new>` answers anything but 404), and a new name that does not keep the old name's prefix.
The prefix rule: the old name starts with `<p>-`, where `<p>` is the owner's login or a bot prefix the owner holds (`prefix_holder`); the new name SHALL start with the same `<p>-`.
Without it a rename would let a person move their bot under someone else's prefix, which the agent directory reads as ownership (`agents.owner_of`) and which holds a claimed prefix (`prefix_holder` looks at live bots' names); a bot whose name carries no prefix of its owner (a shared bot) is renamed only with an admin token.
The one exception is the prefix rename (D12): all of the owner's bots under the old prefix move at once, never one alone.
The dry run lists the old and the new login, the display name (changed or kept), that the id, tokens, posts, threads and channels stay, that old posts keep the text `@<old>`, and the edge's own settings that name the old login (`EDGE_CHANNEL_OWNERS`, `EDGE_ADMIN_REQUESTER`) as residue for the edge's admin.
`execute` sends the patch and reads again; `done 1 of 1` only when both reads agree.

### D3. The rollback renames back, and only that

A rollback within 24 h, once, sends the patch with the old username and the old display name from the copy.
It restores the login and with it the links of old posts that mention `@<old>`.
It does not restore: the owner's local state (the owner runs `aimost bot rename <new> <old>`), the mentions written under the new name meanwhile (they stay as text), and a directory post published meanwhile.
It is refused when the old name was taken in the meantime, naming who holds it; nothing is written then.

### D4. The CLI — a plan by default, the server half first

`aimost bot rename <old> <new> [--shared] [--prefix <p>] [--via C]` builds both logins with `botadmin.bot_name`, so the prefix rule of D2 holds by construction; `--all` (D12) is the only form that changes a prefix.
Without `--apply` it prints the plan: the server half, each local item with "present" or "not there", the role's open questions and unconsumed confirmations by count, the residue — and writes and sends nothing, as `aimost migrate` and `bot rm --purge` do.
With `--apply` and an admin token it does the server half itself (D1, the refusals of D2), then the local half; with `--apply` and no admin token it sends the `bot-rename` request and says to run `--local --apply` after the press.
`--local` touches nothing on the server and proves the server half with the role's own token: `GET /users/me` with the token file of `<old>` (or, on a resumed run, of `<new>`) must answer the new login.
While it answers the old login the press has not happened, and `--local` is refused; when the chat cannot be asked it is refused too — the local state never runs ahead of the server.

### D5. The local state and how each piece moves

Found in code; the list is the move order (D7):

1. The token file `<config>/bots/<connection>/<old>` → `<new>` (`os.rename`, the mode kept); the connection file's role entries (D6); then the bridge is restarted after the whole local half, not here (D8).
2. The wake registry entry: `aimost wake show <old>`, `aimost wake add <new>` with the same fields, `aimost wake rm <old>` — the registry's only writer (`wake-adapters`); add before remove, so a stop between leaves both and the rerun removes the old one.
3. Under `paths.inbox_dir()`: `<old>.jsonl`, `.cursor`, `.mode`, `.mute`, `.follow`, `.held` renamed to `<new>.*` under the old inbox's flock; `<old>.lock` and the derived `.modes/<old>` removed; the role's keys in `wake-failures.json` renamed.
4. Under `paths.marks_dir()`: `<old>.chat`, `.peer`, `.owner-words`, `.owner-at` and the directory `<old>/` of confirmation records renamed.
5. Under the state directory: `activity/<old>.json` renamed with its `name` field rewritten, the role's keys in `activity/status.json` and `activity/waiting.json` renamed; `hours/<old>.json`; `asks/<old>.jsonl`; `link/<connection>.<old>.json` (the bot's channel cursor — moved, so the bridge does not read the channels again from the start).

The shared JSON files are rewritten by atomic replace, only the role's keys change.
Not moved, regenerated by the bridge on start: `link/<connection>.handles.json`, the heartbeat's `role` field.
Not moved, named in the result: state kept by plugins (merge request watches under `gitlab/`, an adapter's own map of role to session), and the `agent` prop of posts already in the chat (D10).

### D6. The connection file — exact entries rewritten, patterns named

The CLI already writes `SESSIONS` of `<config>/connections/<connection>.env`; it rewrites, in place and in position, every entry that names the role exactly: `SESSIONS`, `EXCLUDE`, `RELAY`, `ADMIN_BOT`, the role side of `CO_OWNERS`, `CONFIRMERS`, `HOURS` (`;<role>:`), `CHANNEL_OWNERS`, `BOT_SHARED` (the bot role after `:`), `THREAD_ROUTE` (before `=`), and the login in `BOT_SERVICE`.
An entry that is a pattern (`*`, `?`, `[`) is not rewritten: it is named with whether it matches the new name.
Alternative rejected for this change: rewriting `SESSIONS` alone — the role would silently lose its co-owners, confirmers and hours, changing whose words weigh.
The routes file `<connection>.routes` and `<config>/services` are hand-written files with no bridge writer; their lines naming the role are printed as residue with the line to write.

### D7. Order, resume, and the reverse

The order: checks; the rename record; the server half; stop the units (D8); the local half (D5); start the units; remove the record; print the residue.
The server goes first so a refused patch leaves the machine untouched; the local half needs no server call.
The rename record `<state>/rename/<old>.json` (`old`, `new`, connection, bot id) is written before the first write and removed after the last; while it exists, `aimost bot rename <old> <new>` resumes instead of refusing on "the old bot is not in the chat".
Each step checks presence first and reports "moved" or "not there"; a second run of a finished rename is a no-op that says so.
Server renamed, local not (a crash, or the press without `--local`): the old login answers 404 and the role's own token answers the new login, so the run plans only the local half.
The reverse — local state already under the new name while the server still answers the old login — cannot come from this order; when found (a hand move), the run is refused naming both sides, and `--local` is refused by D4's check.
A collision — files of the new name that the record does not explain — is refused before any write, naming them.

### D8. Concurrency — units stopped, live sessions refused

During the local half the CLI stops `aimost-link.service` and `aimost-dispatch.service` (the units it finds active, `systemctl --user stop`) and starts exactly those again at the end, also on failure; no event is appended and no session is woken under either name meanwhile.
A rename is refused (exit code 8) while a session named `<old>` or `<new>` is live in the bridge's live-session view (`dispatch.live` over `claude agents --json`), while the role's `services` unit is active, or while that view does not answer — a live session would recreate old-name files the moment its hooks run.
An event log appended under the old name after the move (another session's `aimost inbox put <old>`, the bridge's question backfill for an old post) is found by the next run: `<old>.jsonl` and `asks/<old>.jsonl` are appended to the new files, any other stray old-name file is named and left.

### D9. A running or resumed session's name — the owner's step

The role of a Claude Code session is its custom title (`/rename`, `claude -n`) or `AIMOST_ROLE` (`inbox.session_name`); the CLI cannot change either from outside.
The residue says: resume the role's last session and give it the new name with `/rename <new>` before its first chat step, or start a fresh one with `claude -n <new>`; a launcher that sets `AIMOST_ROLE=<old>` is named for its owner to edit.
Until that, the claude adapter finds no session titled `<new>` to resume, and the dispatcher's wake starts as for a new role.

### D10. What people see

No post, no DM: the rename speaks only through the CLI's result and, on the edge path, the confirmation post in the admin log channel; nothing teaches a command a reader could not run.
Status follows by itself: `/agent status <new>` finds the bot by its login (`commands.find_bot`), and the heartbeat names the new role from the first beat after the bridge restart.
The agent directory is built from the bots' current logins and descriptions (`agents.table`); its pinned post changes on the next `aimost agents publish`, which the result names; the description is not touched, so a description that names the old role is named as residue.
Old posts keep the text `@<old>`; the server does not rewrite them (Q2).
Posts carry the role in their `agent` prop: a reaction on an old post still reaches the role (`link.reaction_target` falls back to the bot's role when the `agent` is not admitted), but an answer to an open question or a press on a confirmation asked under the old name is routed by `agent` to the old name (`waiting.on_answers`) — the plan counts them and says to settle them first (Q5).

### D11. Buttons and the owner cache are not touched

Buttons are bound to the bot's user id and its owner's id, never to its login: `button_auth` compares the post's author's owner (`post_owner` → `bot_owner`, cached by user id for `EDGE_OWNER_TTL_S`) with the key record's `owner_id` (`src/aimost/edge.py:234-257`, `:289`, `:301`), and keys are found by `owner_id` (`:215-217`).
A rename changes neither id, so no cache entry goes stale and every button posted before the rename keeps working.
The only names inside button contexts are the role's (`agent` in `confirm.py:197`, `:236`, `questions.py:133`, `:142`), covered by D10.

### D12. The prefix rename — `--all`, and only for the whole batch

Chosen: `aimost bot rename --all <old prefix> <new prefix>`, the same verb and the same `--apply`, `--local`, `--via`; `--all` refuses `--shared` and `--prefix`.
Rejected: `bot rename --prefix <old> <new>` — `--prefix <p>` already names the prefix the single form builds both logins with, so `rename --prefix ep review` could not be told from a batch.
Rejected: a separate verb `bot rename-prefix` — a second command, help and exit-code table for one lifecycle step.
Rejected: a `--prefix` exception in the single form — moving one bot leaves the rest under the old prefix, which stays held by them, the split the maintainer's rule forbids.

### D13. Which prefix changes exist, and the batch's scope

Found in code: a prefix is the owner's login (`OWNER`, `botadmin.bot_name`) or a claim bound in the edge journal (`bot-prefix-claim`); `prefix_holder` holds a token for its last claimant while they own a live bot `<token>-…`, `active_prefix` names their new bots by the latest claim; there is no release command.
So a prefix changes in two ways only: the server renames the person (the bridge then stops with "OWNER … is not on the server — renamed?", `link.py`), or the owner claims another token.
The batch is every enabled bot whose server owner id is the owner's and whose login starts with `<old>-`, minus a longer prefix the owner holds; `<old>` needs no check because only the owner's own bots move away from it, `<new>` must be the owner's login, held by them, or their active claim.
A role's local state is keyed by its role name, not its login (`token_path`, `linkctx.state`), so a prefix change moves only a role named with its prefix (`bot_name` does not prefix twice) and the login entries `BOT_SERVICE`, `BOT_OWNERS`, `OWNER`.

### D14. All or nothing on validation, pair by pair on execution

Every target is checked before the first write; one invalid or taken target refuses the batch, and no record is written.
The server pairs run in the order of the old logins, then one local half with the units stopped once; the record `<state>/rename/prefix-<old>.json` keeps the pairs with ids, so a rerun skips a pair whose id already answers the new login.
On the edge the card's fingerprint binds the pairs and ids; a partial run is one `partial` journal line, and a new request recomputes the batch from the server.

### D15. The old prefix afterwards — released by the existing rule

Nothing is written: once no live bot of the owner carries `<old>-`, `prefix_holder` returns nobody and any person may claim it; a disabled bot left under it holds nothing but keeps its login taken.
After a login change the old login is free on the server too.

### D16. The reverse

The edge's rollback renames the whole batch back within 24 h; past it, the reverse is `--all <new> <old>`, accepted once `<old>` is the owner's again (`/bot prefix <old>` while nobody holds it).

## Risks

- The old login is free after the rename; a person or another bot that takes it receives the mentions still written to the old name, and the rollback is then refused.
- Answers and confirmations in flight under the old name are lost to the role (D10); the plan's count is the only warning.
- A hand-written launcher, alias or script that names the old role keeps working against nothing; the CLI cannot find these and names only the files it knows.
- Units the CLI stopped stay stopped if the CLI is killed between stop and start; the rename record makes the next run start them.
- A rename executed on a machine without the role's local state (the chat server host) moves nothing there; the result names `--local --apply` on the owner's machine, as the retire names `--forget`.
- After a prefix rename the old prefix is free at once: whoever claims it and orders `<old>-<role>` receives the mentions still written to the owner's old logins.
- A partial batch leaves the owner's bots under two prefixes until the rerun, and the old one stays held by the bots left.
- Roles on another connection of the same owner are not seen by the CLI run with `--via C`; their login entries are named, not rewritten.

## Open questions for the maintainer

- Q1. Does `PUT /bots/{id}` with a new `username` answer 400 or 409 when the name is taken, and does it check uniqueness against deleted users too (the probe records it)?
- Q2. Does a username change leave a system post or a notification anywhere, and do old `@<old>` mentions stay plain text (the probe records it)?
- Q3. Do the bot's tokens, preferences (the heartbeat), sidebar state and channel memberships survive a username change unchanged (the probe checks a token before and after)?
- Q4. Does `SessionHasPermissionToManageBot` let a non-admin holder of `manage_bots` rename a bot they do not own, or does that need `manage_others_bots` (`app/bot.go` not read)?
- Q5. Should answers and confirmations addressed to the old name be followed — an `old → new` alias the bridge consults wherever it reads `props.agent` — instead of the plan's warning?
- Q6. Does `claude --resume <id> -n <name>` set the resumed session's title, so the residue can give one command instead of resume plus `/rename`?
- Q7. Is rewriting exact role entries in `CO_OWNERS`, `CONFIRMERS` and `HOURS` (D6) wanted, or should the rename only name them?
- Q8. Should the old prefix stay reserved to its last holder for a while after a prefix rename (D15), so the mentions of the old logins cannot reach a newcomer's bot?
- Q9. Should disabled bots under the old prefix be renamed in the batch too (they keep their old logins taken today), or stay listed as now?
- Q10. On a login change, should the bridge itself notice `OWNER` no longer answering and offer the prefix rename, instead of the owner running it?
