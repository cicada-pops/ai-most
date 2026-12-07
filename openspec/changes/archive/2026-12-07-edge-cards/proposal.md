# The edge account publishes confirmation and question cards: `edge-cards`

## Why

Since the change `owner-word-forgery` the *[bridge](../../../docs/glossary.md#bridge)* counts a button press only through a record that the *[edge account](../../../docs/glossary.md#edge-account)* posts, so a session cannot fake the *[owner](../../../docs/glossary.md#owner)*'s press any more.
One hole was left open on purpose, and `SECURITY.md` names it: the *[card](../../../docs/glossary.md#card)* with the buttons is still drawn by the role's *[bot](../../../docs/glossary.md#bot)*, that is by the session.
Each button carries a hidden context, the chat server shows it to nobody, and the press callback does not say which button was pressed; the *[edge](../../../docs/glossary.md#edge)* sees only the context of the pressed button.
So a session can publish a confirmation *card* whose "❌ Cancel" button carries the answer "yes", and the *owner* who presses "Cancel" confirms the action.
Example: a *card* says "Deploy to production?", the *owner* presses "❌ Cancel", and the deploy runs.

If the *edge account* publishes the *card*, the *edge* writes both buttons itself, and no *bot* can change them afterwards, because with the server's default permissions a *bot* cannot edit or delete a post of another account (checked on the disposable server, design D4).
Then "Cancel" means "no", always.
The maintainer decided on 07.12 that no release goes out until this lands; the confirmation *card* keeps its two buttons, and they become honest.

## What changes

- A role no longer posts a *card* itself.
  It posts a short *card* request (the action described by fields, or the question) as its *bot*, and calls the existing slash command `/agent card <request post id>` with the same *bot*; the chat server calls the *edge*, as it already does for slash commands, and the *edge* reads the request from the server.
  The session never talks to the *edge* directly: the *edge* stays unreachable from the machines that run agents.
- The *edge* checks the request (the caller is a *bot* and the author of the request post, the request is fresh and not used before, the action or question passes the same checks as on the *bridge*), draws the *card* with its own buttons, publishes it as the *edge account* in the same channel and thread, and answers with the *card*'s id.
  The *card* carries who asked (the *bot*'s id) and the confirmation or question id, written by the *edge*.
- A press counts only on a *card* the *edge account* published: the *edge* refuses to record a press on a *card* a *bot* drew, and the *bridge* refuses a record whose *card* is not the *edge account*'s.
  `confirm.request` waits for the *edge*'s record of a press on that very *card*, and `spend` checks the *card*'s author and its requester as well.
- Everything the role did to its own *card* it now asks the *edge* to do: closing an expired confirmation, cancelling a question, redrawing a question.
  The *edge* redraws its own *card* after each part of a question; the free-text dialog stays as it is.
- With the *edge* down, a confirmation and a question are both refused before anything is shown to the *owner*; the session asks in the terminal or waits.
- `aimost setup --check` checks that no role's *bot* holds the right to edit or delete other people's posts on the server, in a team or in a channel; such a *bot* could change a *card*, and the check fails on it.
- The *card*'s first line names the *bot* that asks (and so its role), because the chat shows the *edge account* as its author.
- An optional "❓" button on confirmation and question *cards*, off by default and turned on per connection (`ASK_BUTTON=on`): pressing it opens a dialog, and the text reaches the session as a `question` event, not as an answer; the *card* stays open and its timers do not change.
- A "🚫 Decline" button on every question *card*: the *owner* refuses to answer, the *card* closes as "declined", and the session gets an `answer` event marked `declined`, without an option.
- The glossary gets the term *card*.

## Out of scope

- The "Waiting for you" pin and its drop and snooze menus, the "discuss" button and the loop guard's "continue" stay posts of the role's *bot*: they change a list or a delivery, never a confirmation or an answer.
- A sink's own buttons (a plugin that takes the press itself) are drawn as the sink gives them; the plugin that answers for them is checked as before.

## Impact

- Affected specs: `edge` (a press only on the *edge*'s *card*; the *card* request; no *bot* can change a *card*; the "❓" button), `authority` (a confirmation mark names a *card* of the *edge*), `commands` (`/agent card`), `questions` (a question *card* through the *edge*; "🚫 Decline"), `delivery` (an *edge* *card* is read as its requester's own post).
- Affected code: `src/aimost/edge.py` (the *card* request, drawing, closing and redrawing its own *cards*, the edit check), `src/aimost/confirm.py` (`request`, `verify`), `src/aimost/post.py` (`ask`, `cancel`), `src/aimost/waiting.py` (expiry and redraw through the *edge*), `src/aimost/link.py` (an *edge* *card* of an own *bot*), `src/aimost/edgecmds.py` (`/agent card`), `src/aimost/cli_setup.py` (the rights probe), `src/aimost/attest.py` (the *card* helper).
- Affected docs: `SECURITY.md` and `docs/authority.md` section 7 (the hole is closed), `docs/backlog.md` (its line goes), `docs/glossary.md` (*card*).
- Tests: `tests/test_edge.py`, `tests/test_confirm.py`, `tests/test_post.py`, `tests/test_waiting.py`, `tests/test_link.py`, `tests/test_setup.py`, `tests/test_edge_it.py` (new cases first, red).

## Upgrade note

The *bridge* and the *edge* must be updated together.
A new *bridge* with an old *edge* gets no *card*: confirmations and questions are refused.
An old *bridge* with a new *edge* gets no press counted on the *cards* its *bots* draw.
*Cards* open at the upgrade expire unanswered; the 15-minute window keeps this short.
No slash command needs registering again: `/agent` already exists and the *edge* adds the subcommand.
