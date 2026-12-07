# Design: the edge account publishes the cards

## Decisions

### D1. The request channel: a request post and `/agent card`, the path the admin relay already walks

The role posts a *[card](../../../docs/glossary.md#card)* request as its *[bot](../../../docs/glossary.md#bot)* and then calls `/agent card <request post id>` with the same *bot* through the chat server's command API (`POST /commands/execute`, with the team's id, in the channel of the request).
The chat server calls the *[edge](../../../docs/glossary.md#edge)* with the command, as for every slash command, and returns the *edge*'s answer to the *bot* in the same call.

Why this path and not another:
- The session never opens a connection to the *edge*.
  The *edge* must stay unreachable from the machines that run agents (`aimost setup --check` warns when it answers), and this path keeps it so: only the chat server calls the *edge*.
- The caller is attested.
  The command callback carries the caller's user id, set by the chat server from the token that made the call; the request post's author is attested the same way.
  The *edge* requires both to be the same *bot*, so a *bot* can ask only for itself.
- The answer is synchronous: the *[bridge](../../../docs/glossary.md#bridge)* learns the *card*'s id from the call's response, without polling.
  The *card* appears within one round trip of the command, normally well under a second.
- It exists and is tested: the admin relay posts a request and calls `/<admin command> <post id>` the same way (`aimost_admin.request.send`), and the *edge* already answers `edge` commands at once.
- Checked on the disposable server (Mattermost 12.1.0, team edition, 07.12): a *bot* with the default role `system_user` may run a team's slash command in its direct message with a *[person](../../../docs/glossary.md#person)* when the call names the team, and in a channel it is a member of.
  Without the team's id the call from a direct message is refused (403), so the *bridge* always sends it.

The subcommand is an `edge` command of the registry open to `peer` only (a *bot*), so a person's `/agent help` does not list it, and no new slash command is registered on the server.

### D2. The card request, and what the edge checks

The request post carries the property `aimost_card_request`:

| kind | fields |
| --- | --- |
| `confirm` | `id`, `spec` (the confirmation's fields), `cards` (merge request lines), `to` (who may press), `mention`, `ask_button` |
| `ask` | `q`, `spec` (the question as `questions.check` leaves it), `to`, `mention`, `ask_button` |
| `close` | `card`, `outcome` (`expired` or `cancelled`), `why` |
| `redraw` | `card` |

`ask_button` is `true` when the connection sets `ASK_BUTTON=on` (D6).
The words "*card* request" mean this post; they are not the admin log's *[request card](../../../docs/glossary.md#request-card)*, which describes a pending admin action.

and a short visible text ("🗂 *card* request — the *edge* draws it").

On `/agent card <post id>` the *edge*, before it draws anything:
1. reads the request post from the server: its author is the caller of the command (the callback's user id), the caller is a *bot* (`GET /bots/{id}`), the post is in the channel the command was called in, it is not deleted, and it is at most 60 seconds old by the server's time;
2. refuses a request it has already served (the request ids it served are kept in its data directory for a day);
3. checks the content with the same code the *bridge* uses (`confirm_spec.check` for a confirmation, `questions.check` with the option length rule for a question); the addressees in `to` and `mention` must be people the server knows and not *bots*;
4. for `close` and `redraw`, requires that the named *card* is its own and that its requester is the caller.

Who asks is the *bot*, nothing else: the *edge* does not know role names, and it does not need to.
The *card* names the requesting *bot*'s id, and the *bridge* maps the *bot* to its role as it does today, from its own connection; the relay *bot* that posts for many sessions asks for its sessions in the same way, and the *bridge*'s registry of questions says which session a *card* is for.
A *bot* of one *[owner](../../../docs/glossary.md#owner)* cannot get a *card* that counts for another *owner*'s role: the *card* names the *bot* that asked, and only the *bridge* holding that *bot*'s token takes it as its own.

The text of the *card* is still what the role wrote: the *edge* renders the fields with the same template (`confirm.render_confirm_spec`, `questions.render`), so a misleading text is as possible as today.
The merge request lines (title, state, CI) come from the *bridge*'s plugins, as today, because the *edge* has no code host token; they stay what the role says, and the `merges` rule line under them is drawn by the *edge* from `merges`.
What the change makes honest is the buttons: their labels and contexts are the *edge*'s.

### D3. The card, and what the bridge checks

The *edge* publishes the *card* as the *[edge account](../../../docs/glossary.md#edge-account)*, in the request's channel and thread (taken from the request post on the server, never from its properties), with the property `aimost_card` = {kind, id or q, requester (the *bot*'s id), request (the request post's id), agent (a display label), nonce, at}.
Its buttons carry contexts the *edge* made (the kind, the confirmation id or the question id and part, the answer or option, and a nonce that `aimost_card` repeats), signed with an edge-only key (derived from `EDGE_MASTER`, or `EDGE_CARD_SECRET` where the *edge* runs without a master key), never with `EDGE_SECRET`, which a session can read.
The *edge* answers the command with `card <post id>`.

The *bridge*, after the call:
- reads the *card* from the server and requires its author to be the *edge account* (the id resolved from `EDGE_ACCOUNT`, as in `attest.resolve_edge`), its `aimost_card.request` to be the request post's id, and its `requester` to be the *bot*'s own id;
- deletes its request post (a *bot* may delete its own post; the *edge* refuses to serve the same request twice anyway);
- for a confirmation, waits for the *edge*'s record of a press on that *card* (`attest.presses`, as today); the record's `author` is now the *edge account* and it carries the *card*'s `requester`.

`spend` (through `verify`) checks the same things against the server again: the *card*'s author is the *edge account*, its requester is the role's *bot*, the record names the *card* and the confirmation id, and the commands and the `merges` line the *owner* saw are those of the mark.
A record on a *card* a *bot* drew is not accepted, whatever it says.

### D4. No bot may change a card

If a *bot* could edit a post of the *edge account*, it could swap the contexts of the two buttons and the hole would be back.
Mattermost does not say who edited a post, only when (`edit_at`).

Checked on the disposable server (Mattermost 12.1.0, team edition, 07.12) with a *bot* of the default role `system_user` and a post of a human account with the system administrator role:

| where the *edge*'s post is | the *bot* patches it | the *bot* updates it | the *bot* deletes it | the *bot* reads the button's context |
| --- | --- | --- | --- | --- |
| a public channel, the *bot* a plain member | 403 | 403 | 403 | hidden |
| a channel the *bot* created (the *bot* is its channel administrator) | 403 | 403 | 403 | hidden |
| the direct message of the *bot* and a person | 403 | 403 | 403 | hidden |

So the default permissions hold.
What can break them is a server whose administrator gave a *bot* more: the system administrator role, the team administrator role, or a permission scheme that grants `edit_others_posts` or `delete_others_posts` to channel administrators or members.
The requirement is therefore that no role's *bot* holds `edit_others_posts` or `delete_others_posts` anywhere a *card* goes, and `aimost setup --check` tests it for every *bot* of the connection by reading, not by trying: the *bot*'s system roles, its team roles and the roles of its channel memberships, resolved to permissions (`GET /roles/names`), and the channel scheme's administrator role for the channels the *bot* created.
A *bot* that holds either fails the check, named.

A second line of defence costs little: the *edge* keeps, in its data directory, the `edit_at` of every write it made to its own *card* (it makes each edit through the posts API, which returns the edited post, instead of the press response's `update`), and it records no press on a *card* whose `edit_at` is not the one it wrote last.
A delete is a denial, not a forgery: a deleted *card* has no press, and the confirmation expires.

### D5. Question cards

`aimost post --ask` sends a request of kind `ask`; the *bridge* records the *card*'s id in the registry of questions, as it records the post's id today, with the hash of the *card*'s text.
Each press is recorded as today; the *edge* redraws its own *card* after each part (the chosen answer instead of the part's buttons), through the posts API (D4).
The free-text dialog stays: the dialog's state names the *card*, and its submission is recorded as an answer of the *edge account* as today.
`--cancel`, the deadline of `--ttl` and the redraw of a question a sink's plugin answered send requests of kind `close` or `redraw`; the *edge* then writes the *card* itself.
A question that the *bridge* asks itself (the stale command's "still needed?", the prefix suggestion) goes through `Poster.ask`, so it is an *edge* *card* too.

The registry of questions (`askstore`) stays the *bridge*'s: the asker, the addressees and the sink are read from it, and a *card*'s `requester` must be the asking *bot*.
With the *edge*'s *card* the one-part text hash stays as a cheap check; it is no longer the only thing that ties a press to the text, because no *bot* can change the *card*.

### D6. The "❓" button

Decided by the maintainer on 07.12: optional, off by default; its label is only "❓"; pressing it opens a dialog; the text reaches the agent as an event of kind `question`, not as an answer; the *card* stays open, its timers do not change, and it does not count as answered.
It fits this change because only the *edge* can draw a button on its *card*.

The setting is per connection, `ASK_BUTTON=on` (Q3), and the button goes on both kinds of *card* (Q4); the request carries `ask_button: true` when the setting is on.
The *edge* adds the button after the *card*'s own buttons; the dialog's submission is recorded as an *edge* record of kind `question` with the text, in the *card*'s thread; the *bridge* turns the record into a `question` event in the asking session's inbox, with the presser's weight (*owner*, co-owner, *[confirmer](../../../docs/glossary.md#confirmer)* or addressee by the record's user id; anyone else may not press it, as for the other buttons).
The event carries the *card* and the thread, so the session answers in the thread.
A `question` is never an answer and never a confirmation: no reader of presses counts it.
On mobile the dialog may fail to submit, as for the free-text answer; the same hint is shown.

### D6a. "🚫 Decline" on a question card

Decided by the maintainer on 07.12: a question *card* always has a "🚫 Decline" button, after its parts' buttons; it is not behind `ASK_BUTTON`.
It is the *owner*'s side of closing a question: the *owner* refuses to answer it.
`aimost post --cancel` stays the session's side, with a reason; a decline asks for no reason (whoever wants to say why uses "❓" or a word in the thread).
Those who may answer may decline; the *edge* records the press as for any press, an *edge* record of kind `answer` with `declined: true` and no option, and redraws its *card* as closed, "🚫 declined — @<who>", without buttons.
The *bridge* puts one `answer` event with the mark `declined` and no option into the asking session's inbox, and the question is closed: the registry, the "Waiting for you" pin and the reminder to cancel hanging questions take it as closed, and a later press does not reach the inbox.
A decline is never a confirmation; a confirmation *card* keeps "❌ Cancel" and gets no decline.

### D7. The edge down, latency, mobile, harnesses, migration

- The *edge* down: the command call fails (the server answers 500 or times out).
  A confirmation is refused with exit code 3 and "the *edge* did not answer — nothing to press; retry later", and the request post is deleted; nothing is shown to the *owner*, so nothing can be pressed by mistake.
  A question is refused the same way (Q2): `aimost post --ask` exits with code 3 and the same line, and the session asks in the terminal or waits; the *bot* posts no text instead.
- Latency: one command round trip before the *card* shows; `confirm.request` polls as today.
- Mobile clients: a *card*'s buttons work on a post of any author; nothing changes for them.
  Whether a phone notifies the *owner* of a post by the *edge account* in the *owner*'s direct message with the role's *bot* is not checked on a real phone; the first line still mentions the *owner* outside a direct message.
- Codex and other harnesses: unaffected.
  They call `aimost confirm` and `aimost post --ask` as before; only what the *bridge* does behind them changes.
- Migration: a *card* a *bot* drew before the upgrade is refused by the new *edge* on a press (its author is not the *edge account*) and expires; the version note says to update the *bridge* and the *edge* together.

## Questions

### Q1. Whose name stands on a card?
Decided 07.12 (the maintainer): the *edge account*'s name, and the *card*'s first line names the role that asks ("for @deployer-bot").
The chat's name override is not used; on the disposable server it was dropped from a *bot*'s post, so a *bot* cannot pass for the *edge* with it either.

### Q2. What does a question do when the edge does not answer?
Decided 07.12 (the maintainer): it is refused, and the session asks in the terminal or waits; no plain-text stand-in, no *card* drawn by the *bot*.
A confirmation is refused as well (D7).

### Q3. Where is the "❓" button switched on?
Decided 07.12: a setting of each connection on the *owner*'s machine, `ASK_BUTTON=on`, carried in the request; off by default.

### Q4. Which cards get the "❓" button?
Decided 07.12: confirmation *cards* and question *cards*.

## What was checked and how

- Read: the archived design of `owner-word-forgery` (D1 to D7, the addenda), `confirm.py`, `edge.py`, `attest.py`, `post.py`, `waiting.py`, `link.py`, `aimost_admin/request.py`, the canon of `authority`, `edge`, `questions`, `commands` and `delivery`.
- Run, on the disposable server (Mattermost 12.1.0, team edition), 07.12: the table of D4; a *bot* runs a team's slash command in its direct message (with the team's id; 403 without it) and in a channel; a *bot*'s post loses `override_username`.
  The probe was a throwaway script; the integration tests of task group 7 make it permanent.
- Not checked: a server with a custom permission scheme or an Enterprise edition; a *bot* as the *edge account* (the stand's *edge account* is a person); a phone's notification for the *edge*'s post in a direct message.
