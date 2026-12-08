# Design: admin requests from the role's own bot

## Context

The admin plugin's requester today is one *[bot](../../../docs/glossary.md#bot)*, `EDGE_ADMIN_REQUESTER`, called through its own slash command `/admin` with its own command token (`EDGE_ADMIN_CMD_TOKEN`); the *[edge](../../../docs/glossary.md#edge)* reads the request post's props `<prefix>_admin` {action, target, why, origin} and believes `origin`.
A role's *bot* already asks the *edge* for a *[card](../../../docs/glossary.md#card)* through `/agent card <request post id>`: the *edge* checks that the caller is a *bot* and wrote the post, that the post is fresh and served once, and answers `card <post id>` (`src/aimost/edgecards.py`, `src/aimost/edgecmds.py`).
The person's commands (`/bot add`, `/user invite`) already take the *[origin](../../../docs/glossary.md#origin)* from the server.

## Decisions

### D1. `/agent admin <post id>`, checked like `/agent card`

The route is a new verb of the existing `/agent` command, so no new slash command, token or server setting is added.
The *edge* applies the checks of a *card* request — the caller is a *bot*, it wrote the post, the post is in the channel the command was called in, at most 60 seconds old, not served before — and then the admin checks that stand today (`executor.validate`, the action list, the API path list).

### D2. The origin is the bot owner of the calling bot

The *edge* reads the calling *bot*'s *[bot owner](../../../docs/glossary.md#bot-owner)* (`owner_id`) from the server and takes that person's login as the *origin*; `EDGE_ADMIN_ORIGINS`, the "a *bot* only for the person who asks" rule and the claim all use it.
A request's own `origin` field is not read; `aimost admin request` stops sending it.
A *bot* that belongs to another *bot* or to no person is refused: "a request comes from a person's *bot*".

### D3. The log channel is the edge's; the thread gets one line

The *edge* posts the request and its *[request card](../../../docs/glossary.md#request-card)* into `EDGE_ADMIN_LOG_CHANNEL`, as its own account; the asking *bot* deletes its own request post once the *edge* has answered, as it does with a *card* request, so the *edge* deletes no post it did not write.
The request's thread is its `place`: the request post itself is written into the *bot*'s direct message with the *[edge account](../../../docs/glossary.md#edge-account)*, where no person reads it, because a post where people read notifies them and is deleted a second later (`card-request-out-of-sight`).
Into the request's thread it posts one line — `🛠 <action> — waiting for ✅ until <HH:MM>: <link to the request card>` — with props `<prefix>_admin_status` (`{card, result, until}`), and edits it when the action ends (`done`, `partial N of M`, `declined`, `error`) and on a press after the window (`expired`).
The *edge* runs no timer: a line still waiting after its time reads as expired, because nothing is executed after the window, and `--wait` stops at its own timeout.
A role's *bot* is not a member of the private log channel and cannot read the *request card*; the line is what it and the people in the thread can read.

### D4. The claim goes to the calling bot

A held token (a self-created *bot*) is claimed with `/agent admin claim <request card id>` by the *bot* that asked, once, within `EDGE_ADMIN_HOLD_S`; the *edge* compares the caller with the requester it recorded.

### D5. The old path is refused, not kept

`/admin` stays registered for one release only to answer "admin requests go through `/agent admin` now — update the *[bridge](../../../docs/glossary.md#bridge)*"; `EDGE_ADMIN_REQUESTER` and `EDGE_ADMIN_CMD_TOKEN` are no longer read.
Keeping both paths would keep the client-sent `origin` alive, which is the weakness this change removes.

## Risks

- A *bridge* older than the *edge* cannot ask until it is updated; the refusal names the fix.
- A machine with no *bot* yet cannot ask from the terminal; its *[owner](../../../docs/glossary.md#owner)* orders the first *bot* in the chat (`/bot add`), as a person without a machine does.

## Questions

### Q1. What happens to the `admin` bot on the servers after the rollout?

Decided (the *owner*, 8 December): it is retired with `bot-delete` on each server once both sides are updated.
`bot-delete` is the server's own delete, which disables the account: its tokens are revoked first, its old posts in the log channel stay, and a rollback can enable it again within 24 hours.
Keeping it enabled was the other choice: the *edge* no longer listens to it, but it would stay one more identity with access.
After the 24 hours the server's system admin erases the account for good (`mmctl user delete`), as the *owner* decided the same day: the server erases its posts with it, so the old request posts it wrote into the log channel go too, while the *edge*'s *[journal](../../../docs/glossary.md#journal)* keeps who asked, who confirmed and what was done.
The *edge* has no action for that, so it is a step of the rollout, not of the code.
