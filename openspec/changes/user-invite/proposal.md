# A chat admin approves a new person, and the edge invites them: `/user invite`

## Why

Today a person joins the chat only through the server's operator: someone with access to the server or a system admin's console adds them by hand.
A colleague who knows two more colleagues should be able to say so in the chat, and a chat admin should be able to approve it with a button, with nobody opening the server.
The bridge already does this for bots: `/bot add` is a request, a card to the confirmers, a ✅, and the [edge](../../../docs/glossary.md#edge) does the work and writes the [journal](../../../docs/glossary.md#journal).
A person is the same shape of action with a heavier consequence — a new account that can read channels — so the same shape needs tighter rules: no password anywhere, no self-approval by a stranger, no flood.

## What changes

- A new slash command `/user invite <login> --email <address> --role member --channel <channel> [--channel …]`, with `/user invite status` and `/user invite claim <request post id>`, an `edge` [command kind](../../../docs/glossary.md#command-kind) under a new [trigger](../../../docs/glossary.md#trigger) `user`.
  It forms an admin request itself, as `/bot add` does: the [origin](../../../docs/glossary.md#origin) is the user the server's callback carried.
- A new executor action `user-invite` of the admin plugin, behind the [confirmer](../../../docs/glossary.md#confirmer)'s ✅ on the [request card](../../../docs/glossary.md#request-card): the dry run, the fingerprint, the window and the journal are the existing ones.
  It is accepted only when the edge itself wrote the request post, so a session, a bot or a client-sent request can never create a person.
- The first version creates the account itself through the admin API, because the chat host has neither email nor open sign-up: the edge makes the account with a generated one-time password, adds it to the team and the channels, and hands the password once to the confirmer who pressed, by an answer only that person sees; the confirmer tells the person outside the chat.
  The password is in no post, journal line or log; once the person changes it the journal says so, and when they do not within a day the edge replaces it with a random one nobody knows.
- Only the `member` role exists in the first version: the chat host has no licence, so guest accounts are not available and `--role guest` is refused with a clear message.
- The server cannot force a password change at the first sign-in, so the card and the answer ask the approver to tell the person to change it; the burn is the safety net.
- Limits: the origin `*` is refused for this action, the open requests per asker and the accounts per day are capped, and the asker is not the one who approves (unless the edge owner).
- The journal records who asked, who approved and what was created; the address appears in it only masked.
- The email way waits for the owner's decision to set up mail, and the team's invitation link is not offered (`design.md`, D2); the first version is account creation by the edge, member role only.

## Impact

- Affected specs: `admin` (the `user-invite` action, the one-time password, the role, limits, the masked address, the journal added; the closed action list and its API paths modified), `commands` (the `user` trigger with `invite`, `status` and `claim` added).
- Affected code: `src/aimost_admin/executor.py` (validate, plan, execute, the path list, the held password and the watch over temporary passwords, masking), `src/aimost/edgecmds.py` (the command, its registration in the registry the core reads, and its answers) and `src/aimost_admin/__init__.py` (the watch registered as the plugin's edge worker, `sweep_loop` in `executor.py`); `src/aimost/commands.py` and `src/aimost/edge.py` are not changed, `tests/test_admin.py`, `tests/test_commands.py`, `tests/test_hooks.py`, `tests/test_admin_it.py`.
- Overlaps the `bot-rename` change: both modify "A closed action list and an API path list"; whichever is applied second rebases its delta onto the other.
- Needs the owners' answers to Q3 and Q4 before group 1 starts (`design.md`: who receives the password, and whether a password that is not changed is burned); the first two cases — two colleagues — are created by the operator by hand and do not wait for this change.
- Deployment: `aimost commands register` once, so the chat server learns the `user` trigger.
- Out of scope: deleting, deactivating or reactivating a person, a password reset, changing the role or the channels of a person already in the chat, adding a person to a private channel, and inviting several people in one command.
