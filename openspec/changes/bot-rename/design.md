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
`--local` touches nothing on the server and proves the server half with the role's own token: `GET /users/me` with the token file of `<old>` — or of `<new>` while the rename record stands, because a crash left the moved file — must answer the new login; without the record the token file of `<new>` is no proof.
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
Each step checks presence first and reports "moved" or "not there"; a rerun that finds the record finishes the rename.
There is no resume without the record or the old role's token file: a rerun of a finished rename is refused with exit 10 ("not in the chat") and writes nothing, since the new role's token alone cannot tell a finished rename from a live role of that name while the connection file and the shared files may still name a purged one.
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
The batch is every bot, enabled or disabled (D17), whose server owner id is the owner's and whose login starts with `<old>-`, minus a longer prefix the owner holds; `<old>` needs no check because only the owner's own bots move away from it, `<new>` must be the owner's login, held by them, or their active claim.
A role's local state is keyed by its role name, not its login (`token_path`, `linkctx.state`), so a prefix change moves only a role named with its prefix (`bot_name` does not prefix twice) and the login entries `BOT_SERVICE`, `BOT_OWNERS`, `OWNER`.

### D14. All or nothing on validation, pair by pair on execution

Every target is checked before the first write; one invalid or taken target refuses the batch, and no record is written.
The server pairs run in the order of the old logins, then one local half with the units stopped once; the record `<state>/rename/prefix-<old>.json` keeps the pairs with ids, so a rerun skips a pair whose id already answers the new login.
Every run that writes — the server pairs and `--local --apply` alike — holds one lock per old prefix on the machine and a second run is refused (exit 1), so the button's unit and a hand-run `--local` never move the inbox and the asks twice.
On the edge the card's fingerprint binds the pairs and ids; a partial run is one `partial` journal line, and a new request recomputes the batch from the server.

### D15. The old prefix afterwards — released at once (maintainer, 03.12)

Chosen: no hold period.
Nothing is written: once no live bot of the owner carries `<old>-`, `prefix_holder` returns nobody and any person may claim it with `/bot prefix <old>` right after the last pair; since the batch takes disabled bots too (D17), no login under `<old>-` stays taken by the owner either.
After a login change the old login is free on the server too.
Accepted risk: a newcomer who claims `<old>` and orders `<old>-<role>`, or a person who takes the old login, receives the mentions still written to the owner's old logins, and the batch's rollback is then refused (D16); the bridge does not warn them.

### D16. The reverse

The edge's rollback renames the whole batch back within 24 h; past it, the reverse is `--all <new> <old>`, accepted once `<old>` is the owner's again (`/bot prefix <old>` while nobody holds it).

### D17. Disabled bots move with the batch (maintainer, 03.12)

The batch renames every bot of the owner under `<old>-`, enabled or disabled; the dry run, the card and the CLI list a disabled bot's pair with the marker "disabled", and the bot stays disabled after its rename.
The single `bot-rename` keeps refusing a disabled bot (D2): only the batch moves one, so a prefix is never left half-used by retired bots.
The read that finds the batch is `GET /bots?include_deleted=true` paged, filtered by `owner_id`; the edge's `_live_bots` and the bridge's lists call `GET /bots` without it, which the server answers without disabled bots (`include_deleted` defaults to false in the `getBots` handler of `server/channels/api4/bot.go`), so the batch needs its own read and the path list gains the `include_deleted` parameter for `GET /bots`, for `bot-prefix-rename` only.
The probe of group 0 saw it on a server (Q11): `PUT /bots/{id}` of a disabled bot answers `200` for the edge's token and for a non-admin owner and leaves it disabled, and `GET /bots?include_deleted=true` lists it for the edge's token only.

### D18. The bridge suggests the prefix rename after a login change (maintainer, 03.12)

Where: in the bridge (`aimost link`), at its start and then once an hour per connection.
The check: the owner id is the person `OWNER` names, remembered by id in `<state>/link/<connection>.owner.json` (the login and the id it answered) the first time it answers as a person; a later start whose `OWNER` is the remembered login takes that id, `GET /users/{owner id}` answers the person's current login, and the login changed when it differs from `OWNER` — `OWNER` answering 404 or another person's id both count.
Without a memory (a bridge started after the login change) the owner is decided from the person `OWNER` answers as and the bots, `GET /bots/{id}` with the admin token of this machine, in this order: the person `OWNER` names keeps the place while the account is older than the bots named under `OWNER` (the earliest `create_at` of those bots against the person's `create_at`, both milliseconds as the server answers them, verified on Mattermost 12.1.0 for users and bot records, and readable for a user with a bot's token too); an earlier admin's ownership of the bots does not take it away, and this holds with no login change at all.
An account made after the bots cannot have made them, so a stranger who took the stale login is not the owner: the one id that owns the bots wins, and when there is none the bridge stops, naming `OWNER`.
Where `OWNER` answers nobody, the one id that owns the bots is the owner; where a `create_at` is missing from an answer, the age rule is left out and the person `OWNER` names keeps the place.
Bots made with the admin token's own holder's account are owned by the holder, which says nothing about whose prefix they carry, so the holder is no candidate for the bots' owner.
Accepted gap: a stranger renamed to the stale login who is older than the bots passes as the owner; only the memory or the admin token's reading of the bots tells them apart then, and no machine without either can.
A bridge with neither a memory nor an admin token cannot tell, and stops as today (Q13: a bot's token reads nothing about ownership).
Today the bridge stops at start when `OWNER` answers 404 ("renamed?", `link.py`); with this change it resolves the owner by that id instead, counts only that id's words as the owner's (never the stale login, which another person may take), and serves as usual while the suggestion waits.
When the bots name no common owner id, or `OWNER` answers a person made after the bots and no other owner is named, the bridge stops as today.
Who gets the card: the owner alone, in the direct messages between the owner (by id) and the connection's service bot (`BOT_SERVICE`), or the first bot of the batch by login order when there is none.
The card's text: "Your login changed: `<old>` → `<new>`", then the dry run of `aimost bot rename --all <old> <new>` — every `@<old>-<rest> → @<new>-<rest>` pair, a disabled bot's pair marked "disabled", the bots that stay and why, every target already taken with its holder, the roles whose names change — what stays (ids, tokens, posts, threads, channels), and the command it stands for; the buttons are "✅ Rename" and "❌ Not now".
When the dry run refuses (a taken target, an empty batch), the card says why and carries no rename button.
Dedup: the bridge keeps `<state>/prefix-suggest/<connection>.json` (`old`, `new`, the pairs with ids, the post id, the answer); a card is posted once per `old → new` and is not posted again by a restart or the hourly check while the mark names the same change, nor after "❌ Not now"; a new card comes only for a different `new`, and none while a batch record `prefix-<old>.json` exists.
The press counts only by the owner's id — co-owners and confirmers of the connection do not count.
The press runs the batch through the same path as the owner typing `aimost bot rename --all <old> <new> --apply`, in a transient user unit (`systemd-run --user`), because that path stops the bridge's own unit: with an admin token the run renames the pairs and moves the local state; without one it sends the one `bot-prefix-rename` request, whose card and ✅ at the edge are the same confirmation as from the CLI, and the result in the direct messages names `aimost bot rename --all <old> <new> --local --apply` for after that press.
The command carries `--owner-id <id>` of the owner the card found by id, because `OWNER` may be stale after a login change: the server must answer that id with a person who is `OWNER` or holds `<new>`, else the run is refused with 2 and nothing is written.
The check reads `GET /users/{id}` with the admin token, else the admin role's bot, else any bot of this machine (Q13: every bot token answers it).
The request itself goes only through the admin role's bot (`ADMIN_BOT`, else `admin`), the one account the edge takes admin requests from, so a machine with neither an admin token nor that bot gets the card without a button: it says what is missing and names the command to run where the admin token is.
A role's bot cannot stand in for the admin role's bot, so a machine with only role bots offers no button; the card is offered again once the admin role's bot or an admin token is there.
The card's fingerprint binds the pairs and ids: a press after the batch changed is refused, and the card is replaced by one with the fresh dry run.
Nothing is renamed and nothing local moves until the press.
The mark is removed when the batch finishes.

## Risks

- The old login is free after the rename; a person or another bot that takes it receives the mentions still written to the old name, and the rollback is then refused.
- Answers and confirmations in flight under the old name are lost to the role (D10); the plan's count is the only warning.
- A hand-written launcher, alias or script that names the old role keeps working against nothing; the CLI cannot find these and names only the files it knows.
- Units the CLI stopped stay stopped if the CLI is killed between stop and start; the rename record makes the next run start them.
- A rename executed on a machine without the role's local state (the chat server host) moves nothing there; the result names `--local --apply` on the owner's machine, as the retire names `--forget`.
- After a prefix rename the old prefix is free at once (D15, accepted): whoever claims it and orders `<old>-<role>` receives the mentions still written to the owner's old logins.
- A partial batch leaves the owner's bots under two prefixes until the rerun, and the old one stays held by the bots left.
- Until the owner presses the suggestion, the bridge serves with a stale `OWNER` in its connection file; tools that read `OWNER` by login (the directory's `BOT_OWNERS`) show the old login meanwhile.
- Roles on another connection of the same owner are not seen by the CLI run with `--via C`; their login entries are named, not rewritten.

## Open questions for the maintainer

- Q1 (closed, probed 03.12 on Mattermost 12.1.0, `BotRenameProbe`).
  A taken new name answers `400` with id `app.user.save.username_exists.app_error`, never `409`, and the login stays as it was.
  A deleted user counts: a deactivated person, a disabled bot and a live bot or person are all refused alike.
  `GET /users/username/<name>` finds the deactivated person and the disabled bot too (`200`, `delete_at` set), so the plan's "`404` means free" rule covers them.
  The server's own name rule for a bot is wider on length and narrower on dots than the spec's: 1 to 64 of `a-z0-9._-` pass, and a leading digit or dash too, but a dot that leads, trails or doubles (`.a`, `a.`, `a..b`) answers `400` `model.user.is_valid.email.app_error`, because the bot's address is built from the login; `all`, `channel`, `system`, `matterbot`, 65 characters and the empty name answer `400` `model.user.is_valid.username.app_error`.
  An upper-case name answers `400` `model.bot.is_valid.username.app_error` and the login is still changed, lower-cased: a patch that answers `400` can have written, so only the read-back decides.
- Q2 (closed, probed 03.12).
  The rename leaves no system post and no new post of any kind in the channel, and the bot's mention counter does not move.
  An old post keeps its text `@<old>`; a new `@<old>` mention reaches nobody (the login is free at once: `GET /users/username/<old>` answers `404`), a new `@<new>` mention reaches the bot.
- Q3 (closed, probed 03.12).
  After `PUT /bots/{id}` by the edge's token (`username` and `display_name`) the answer is `200` with the bot record: the same `user_id` and `owner_id`, the new login and display name, the `description` untouched.
  The bot's token answers `GET /users/me` as the new login with the same id and stays the only active token; the preference (`aimost`/`hb`), the channel membership and the sidebar categories are unchanged.
  The same patch repeated answers `200`; the bot's own token cannot patch itself (`404`), as the edge's account being human already assumes.
- Q4 (closed, probed 03.12).
  A non-admin holding `manage_bots` and `create_bot` (making a bot needs both) renames its own bot (`200`) but gets `404` `store.sql_bot.get.missing.app_error` on a bot of another person, for `GET` and `PUT` alike, and the bot is untouched; no `manage_others_bots` is involved and the edge's own owner check stays the only guard that tells a refusal from a missing bot.
- Q5. Should answers and confirmations addressed to the old name be followed — an `old → new` alias the bridge consults wherever it reads `props.agent` — instead of the plan's warning?
- Q6. Does `claude --resume <id> -n <name>` set the resumed session's title, so the residue can give one command instead of resume plus `/rename`?
- Q7. Is rewriting exact role entries in `CO_OWNERS`, `CONFIRMERS` and `HOURS` (D6) wanted, or should the rename only name them?
- Q11 (closed, probed 03.12).
  `GET /bots` as the edge's token leaves a disabled bot out and `GET /bots?include_deleted=true` lists it, found by paging with `page` and `per_page`.
  A non-admin owner holding `manage_bots` cannot list at all: `403` with and without `include_deleted`, so the batch read is the edge's alone.
  `PUT /bots/{id}` of a disabled bot is accepted with `200` for the edge's token and for the non-admin owner, and the user's `delete_at` is still set afterwards: the rename does not enable it.
- Q13 (closed, probed 03.12 on Mattermost 12.1.0, the disposable stack).
  A bot's own token, the only credential the bridge holds without an admin token, gets: `GET /bots/{own id}` `404` `store.sql_bot.get.missing.app_error` (a bot is not its own owner), with and without `include_deleted`; `GET /bots/{another bot's id}` `404` alike; `GET /bots` and `GET /bots?include_deleted=true` `403` `api.context.permissions.app_error`; `GET /users/{id}` `200` for itself and for another bot (`is_bot`, `username`, `bot_description`, no owner field); `GET /users/me` and `GET /users/username/<login>` `200`.
  The admin token reads `GET /bots/{id}` with `owner_id`.
  A non-admin person cannot create a bot (`POST /bots` `403`) without `create_bot`, so a bot's owner is an admin or a person given that permission.
  So no bot token can read who owns a bot: the owner is remembered by id (D18) or read with the admin token, and the bot-token paths that list bots (`GET /bots…`) are refused on a real server and need the admin token or the edge.
- Q12. After the press of the suggestion without an admin token, should the bridge also run the local half itself once the edge's batch is done, instead of naming `--local --apply` (D18)?
