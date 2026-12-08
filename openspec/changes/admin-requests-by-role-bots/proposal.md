# Admin requests come from the role's own bot; the admin bot goes: `admin-requests-by-role-bots`

## In plain words

Today an *[admin action](../../../docs/glossary.md#admin-action)* — create a *[bot](../../../docs/glossary.md#bot)*, delete posts, rename *bots* — is asked through one more *bot*, `admin`: its token lies on the *[owner](../../../docs/glossary.md#owner)*'s machine, it posts the request into the private log channel and calls `/admin <post id>`.
The *[edge](../../../docs/glossary.md#edge)* trusts only that *bot* and believes the request's `origin` field, so whoever holds the token can ask in anyone's name.
After this change the session's own *bot* asks, the same way it asks for a *[card](../../../docs/glossary.md#card)*: it writes the request into its direct message with the *[edge account](../../../docs/glossary.md#edge-account)*, naming the thread it works in, and calls `/agent admin <post id>` there; the *edge* takes the *[origin](../../../docs/glossary.md#origin)* from the server — the *[bot owner](../../../docs/glossary.md#bot-owner)* of the calling *bot* — and keeps the log channel itself.
Example: the session `ai-most` runs `aimost bot add openspec --wait` → its *bot* @ai-most writes the request, naming its thread, into its direct message with the *edge account* and calls `/agent admin` → the *edge* posts the plan with ✅ into `admin-log` and a line with its link into the thread → the *owner* presses ✅ → the *edge* creates the *bot*, says ✅ in the thread, and @ai-most claims the token.

## Why

On 8 December the `admin` role's *bot* on a working server was found holding `system_admin` that nothing used, its token on the *owner*'s machine, and the role listed in `SESSIONS`, so the *[bridge](../../../docs/glossary.md#bridge)* kept an inbox for it and told the *owner* every pass that nobody could be woken for it.
The *owner* removed the role and the token; with them every admin request from that machine stopped, because the *edge* accepts requests only from that *bot*.
A separate requesting *bot* adds a secret on disk and a second identity, and proves nothing the *edge* cannot read itself: the server already says which *bot* calls a command and who its *bot owner* is.

## What changes

- `aimost admin request` and the admin paths of `aimost bot` post the request as the *bot* of the asking role, in the *bot*'s direct message with the *edge account*, with the role's channel and thread as `place`, and call `/agent admin <post id>` there with that *bot*, the way a role's *bot* asks the *edge* for a *card* after `card-request-out-of-sight`: a request written where people read would notify them of a post deleted a second later.
- The *edge* serves `/agent admin`: the caller must be a *bot* and the author of the request post, the post in the caller's direct message with the *edge account*, the caller a member of its `place`, the post at most 60 seconds old and not served before; the *origin* is the *bot owner* of the calling *bot*, read from the server, and `EDGE_ADMIN_ORIGINS` is checked against it; the request's own `origin` field is no longer read.
- The *edge* posts the request and its *[request card](../../../docs/glossary.md#request-card)* into the log channel itself, answers the command with the *request card*'s id, and posts one line into the request's `place` with the *request card*'s link and the time the confirmation window ends; when the action ends — done, partial, declined, or a press after the window — it edits that line to the outcome.
  The asking *bot* deletes its request post once the *edge* has answered, as it does with a *card* request.
- `aimost bot add --wait` reads the outcome from that line instead of the *request card*, which a role's *bot* cannot read in the private log channel, and claims a held token as the calling *bot*.
- `/admin`, `EDGE_ADMIN_REQUESTER` and `EDGE_ADMIN_CMD_TOKEN` go: the *edge* answers `/admin` with one line naming `/agent admin`; `ADMIN_BOT` leaves the connection settings, and `aimost setup --check` names a leftover `admin` token file or `ADMIN_BOT` line as unused.
- A machine with no *bot* yet orders its first one as a person, in the chat, with `/bot add` and `/bot-token`, as the README already says for a person without a *bot*.

## Impact

- Affected specs: `admin` (who asks, the log channel, the claim, the rollback), `status` (no `ADMIN_BOT` in a rename; the prefix suggestion *card* asks as its own *bot*).
- Affected code: `src/aimost_admin/request.py`, `src/aimost_admin/executor.py`, `src/aimost/edgecmds.py` (the `/agent admin` route), `src/aimost/cli_bot.py`, `src/aimost/cli_admin.py`, `src/aimost/firstrun.py`, `src/aimost/prefixsuggest.py`, `src/aimost/botadmin.py`, `src/aimost/data/config/edge.env.example`.
- Affected docs: `docs/admin-relay.md` (step 3, the admin *bot* made by hand, goes), `README.md`, `docs/glossary.md`.
- Tests: `tests/test_admin.py`, `tests/test_admin_it.py`, `tests/test_botadmin.py`, `tests/test_setup.py`, `tests/integration/up.sh`, `tests/integration/edge-up.sh`.
- Operators: the *edge* and the *bridge* are updated together; after that the `admin` *bot* on the server can be removed (`bot-delete`), and `EDGE_ADMIN_REQUESTER` and `EDGE_ADMIN_CMD_TOKEN` leave the *edge*'s environment.

## Out of scope

- The person's slash commands (`/bot add`, `/bot-token`, `/user invite`): they already take the *origin* from the server and do not change.
