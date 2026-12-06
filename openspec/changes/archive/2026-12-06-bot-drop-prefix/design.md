# Design: dropping a role bot's prefix in place

Every claim below was read in the code of this branch (base `8a8f63c`); nothing was run against a server.
What could not be determined is named in the open questions.

## Decisions

### D1. What the local state is keyed by — nothing moves

The role name does not change, so the files the single rename moves stay where they are.
Read in `botadmin.py`: the token file `bots/<connection>/<role>` (`token_path`), the `SESSIONS` entry and every other entry of `_ENV_KEYS`, the wake registry entry (`_wake_entry(role)`), the inbox and marks files, the activity files, `hours`, `asks` and the bridge cursor (`_local_files`, `_plan_items`) are all keyed by the role.
The bot's login lives in four places only:

- the server;
- the bridge's memory, `handle[role]` of `linkctx.py`, read from `GET /users/me` when the bridge starts and written to `link/<connection>.handles.json` (`link.py`), which `inbox.handles()` reads for the sender line;
- the connection file's `BOT_SERVICE`, a list of logins, which `_env_rewrite` already rewrites (`_ENV_KEYS["BOT_SERVICE"]` is of kind `login`);
- text outside the repo's state: the routes and `services` files name roles, not logins; the edge's `EDGE_CHANNEL_OWNERS` and `EDGE_ADMIN_REQUESTER` name logins and are the edge admin's.

The bridge routes a mention by `self.handle[who] in mentions(p)` (`link.py`, many sites), so a running bridge keeps routing the old login and ignores the new one until it restarts.
The local half is therefore not optional: it restarts the units with `_with_units`, as the batch's local half does for a role "whose name stayed" (`_batch_finish` calls it for every batch, whether or not a role changed).
Until it runs — the window between the press and `--local --apply` on the edge path — a mention of the new login is not routed; the result of the request says so.

`_env_rewrite(text, role, role, ol, nl)` is expected to change only the `BOT_SERVICE` login when old and new role are the same; the first test of group 2 pins it.

### D2. A live session is not a reason to refuse

The single rename refuses a live session named `<old>` or `<new>` because "its hooks would recreate files under the old name" (`_live_refusal`).
That reason is about the role's name, which a drop does not change; the session posts with the same token and its hooks write the same files.
The batch gives the precedent: `_batch_local_run` and `_rename_all` call `_live_refusal_all` only for the roles that change, and a role "whose name stayed" with a live session is renamed.
So the claim holds by reading; the one live thing is the restart of `aimost-link.service` and `aimost-dispatch.service` in the local half, which the batch does too.
An active `services` unit of the role is not refused either, for the same reason.

### D3. The names

`drop_names(conn, role, prefix)`: the old login is `bot_name(conn, role, False, "", prefix)`, the new one is the role.
`bot_name` returns a role that already starts with `<prefix>-` unchanged, so for a role named with its prefix (token file `bots/<connection>/l17-ai-most`) the rule gives the same login twice.
That role has to change its name to lose the prefix, which is the single rename with `--shared`: `aimost bot rename l17-ai-most ai-most --shared`, with its session ended.
`--drop-prefix` refuses that case with exit 2 and prints this command.

The bare login is checked as the rename checks a new login: the server's username rule, the reserved words, held by nobody (exit 9, as the rename), and no other user or bot.

### D4. Reused from the rename, changed, new

Reused unchanged:

- the plan without `--apply` (writes nothing, sends nothing) and its layout;
- `admin_token`, the admin token direct path and the request path of `_ask_rename`, with the local checks before the request;
- `_server_checks` (person's account 4, someone else's bot 7, not in the chat or disabled 10, the allowed owners);
- `_taken_by`, `_with_units`, `_atomic_text`, the record's file helpers `_drop_record`;
- the executor's origin rules, `OWNER_ONLY`, the confirmer's press counted by the owner, `_patch_login` with its read-back, the journal, the 24 h rollback and its "old login taken" refusal;
- `request.send` and `request.refusal`.

Changed:

- `rename` has its patch and read-back inline; they move into one function both forms call.
- `_server_checks` decides "resume" by the record or by the role's own token answering the new login; for a drop the role's token answers the bare login also when the bot always was bare.
  A drop therefore resumes on the record only; a run with no record and no prefixed bot is refused with exit 10 "already bare — nothing to drop", also after a finished drop, as a finished rename without its record is.
  The edge path has no CLI record, so `--local --apply` proves the server half by the role's token answering the bare login, and on a role that always was bare it only restarts the units and finds no `BOT_SERVICE` entry: harmless, and said in the result.
- `_record(old, new)` is keyed by the old role and matches the new name; a drop has the same role on both sides, so it never matches a rename's record, but `_write_record` of a rename would overwrite a drop's file.
  The record of a drop carries `"kind": "drop-prefix"`, and `rename` of a role with such a record is refused with exit 9.
- The edge's `bot-rename` target gets the optional `drop_prefix`.

New:

- `drop_names`, `drop_prefix`, the `rm` guard (D6), the executor's card lines and rollback text.

### D5. The edge action: a field of `bot-rename`, not a new action

A new action would need an entry in `EDGE_ADMIN_ORIGINS` for every edge that wants it (`bot-rename=*` does not cover it), a line in the closed action list and in the path list for `PUT /bots/{id}`.
The drop is a rename of the asker's own bot by the same press, the same patch and the same read-back; only the target rule differs.
So `bot-rename` takes `{"username", "new_username", "drop_prefix": true}`; the field is parsed in `validate` (the other fields of a target are dropped by it today, so an edge that does not know the field answers a plain rename and refuses it — "must keep the prefix" — which `request.refusal` maps to exit 7: a safe failure, no write).
With the field the plan requires `new_username == old[len(p) + 1:]`, where `p` is `_owned_prefix(owner_login, old)` — the owner's login or a prefix they hold, the longest — and refuses a bot without such a prefix with a text of its own ("has no prefix to drop"), which `_CODES` maps to 10 before the "carries no prefix" pattern of 7 can match.
Without the field the rule of "keeps the prefix" is unchanged.

The claim rule: `prefix_holder(token)` holds a claimed prefix only while its claimant owns a live bot named `<token>-…`.
Dropping the last such bot therefore frees the prefix at once, as the prefix rename of the last bot does (commands spec), and any other person's `/bot prefix <token>` right after proceeds.
Nothing refuses it, because the prefix is the owner's to give up; the card names it, with the count of live bots that still carry the prefix.
A prefix that is the owner's login is no claim and has no hold.
The edge does not check that a bare login avoids the namespace of another person's prefix — `bot-create` does not either — so no such refusal is specified.

### D6. After a drop, the prefix rule no longer finds the bot

`add`, `rm` and `rename` build the login as `<prefix>-<role>` unless `--shared`.
For a dropped role `aimost bot rm <role>` builds `<prefix>-<role>`, finds no such user, and `rm` then treats it as "not in the chat": it removes the token file and the `SESSIONS` entry and retires nothing (`rm`, the branch "the chat does not list this name").
That leaves a live bot with a live token and no local trace, so the guard is part of this change: when the login by the rule is not in the chat and the role's own token file answers (`GET /users/me`) another login, `rm` is refused with exit 2 naming that login and `--shared`.
A revoked token (401) says nothing and the old path stays.
`bot rename <role> <x>` and `bot add --enable` fail safe on their own (exit 10, or "already has a bot"), so only the residue names `--shared` for them.

### D7. What the drop changes for others

- A mention of the old login reaches nobody; old posts keep the text.
- `agents.owner_of` attributes a bot to a person only by `BOT_OWNERS` prefix, so a dropped bot appears in the directory (`aimost agents publish`) as "shared".
  Authority does not follow the name: `commands.role_of` takes the owner from the server's bot record, so the owner stays the owner.
- `linkctx._bots_read` collects the owner's bots by the `OWNER-` prefix as evidence in the login-change recovery (`_find_owner`).
  Dropped bots drop out of that evidence, and when all of them are dropped and `OWNER` no longer answers, step 3 of `_find_owner` has no owner left to pick and the bridge relies on the remembered owner id.
  `prefixsuggest` offers the prefix rename only for the bots still under the old prefix, which is what the owner wants for them.
  The bare bots are immune to a later change of the owner's login.
- `commands.find_bot` finds a bare bot by its exact login; the old login typed after the drop is not found.

## Open questions

### Q1. The batch `--all --drop-prefix`: out.
Default taken 04.12, awaiting the owner.
The single form is idempotent and takes one admin token or one card, so the owner's dozen bots are a shell loop over the roles whose tokens answer `<prefix>-…`.
The batch would be the prefix rename of `bot-prefix-rename` generalised to an empty new prefix: `target = new + login[len(old):]` carries the dash, the edge's `new_prefix` field requires a name, `_local_role_pairs`, the record, the lock, the pair journal and its rollback all assume `<new>-<rest>`, and the commands spec states that bots move across prefixes only all at once.
Dropping some bots and keeping the prefix on others is a legitimate wish that the all-at-once rule would forbid.
What the batch would add is one press and all-or-nothing validation of taken bare names, which the plan of each single run already shows before it writes.
If the owner wants it, it is its own change.

### Q2. The `rm` guard is part of this change.
Default taken 04.12, awaiting the owner.
Without it the new feature makes `aimost bot rm` silently strand a live bot (D6).
The alternative, a residue line alone, leaves the trap to be remembered.

### Q3. A role named with its prefix is refused and pointed to `rename --shared`.
Default taken 04.12, awaiting the owner.
Such a role changes its name when it loses the prefix, which is a rename with all its local moves and its live-session refusal; the existing command already does it.

### Q4. The directory shows a dropped bot as "shared".
Default taken 04.12, awaiting the owner.
Fixing it means the directory reading the owner from the bot record (`GET /bots`) instead of the name, a change of `agents.table` outside this change; the residue names it.

### Q5. The display name moves only when it equals the old login.
Default taken 04.12, awaiting the owner.
The rename's rule, kept; the description is never sent.

### Q6. Not determined.
Whether a button or a confirmation card posted before the drop keeps working after it: the code read keys the confirmation records by role (`marks/<role>/`), but whether a button's callback names the bot by login or by id was not traced.
Default taken 04.12, awaiting the owner: nothing special in the plan, because the role's name, and with it every file the confirmations are keyed by, does not change.
The same holds for `link.py` paths that route by the handle: only the restart was verified as sufficient, by the `handle` map being rebuilt at the bridge start.
