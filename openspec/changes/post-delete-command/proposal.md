# A person asks the edge to delete posts: `/post delete`

## In plain words

Today only a role's *[bot](../../../docs/glossary.md#bot)* can ask the *[edge](../../../docs/glossary.md#edge)* to delete posts, through an admin request sent from a machine with a *[bridge](../../../docs/glossary.md#bridge)*.
A person in the chat deletes their own posts with the server's own menu, and nobody but a system admin of the server can delete anyone else's.
After this change a person named for `posts-delete` types `/post delete <link> [<link>…] "<why>"` in any channel; the *edge* forms the request itself, as it does for `/user invite`, and a *[confirmer](../../../docs/glossary.md#confirmer)*'s ✅ on the *[request card](../../../docs/glossary.md#request-card)* deletes the posts.
Example: an admin types `/post delete https://chat.example.org/it/pl/abc https://chat.example.org/it/pl/def "a password pasted by mistake"` → "recorded — request <id>" → the *request card* in the log channel lists both posts with their authors and first words → a *confirmer* presses ✅ → both posts are gone, "done 2 of 2".

## Why

A post that must go — a secret pasted by mistake, spam, a duplicate — waits today for a system admin, or for someone whose machine runs a *bridge* with a role's *bot*.
The *edge* already deletes posts with a copy first, a fingerprint, a *confirmer*'s press and a journal line; only the way in is missing for a person.

## What changes

- A new `edge` *[command kind](../../../docs/glossary.md#command-kind)* `/post delete <link or post id>… "<why>"` (*[trigger](../../../docs/glossary.md#trigger)* `post`), open to `owner` and `person`: its handler forms a `posts-delete` *[admin action](../../../docs/glossary.md#admin-action)* request with the *[origin](../../../docs/glossary.md#origin)* the server's callback carried.
- Who may ask is the `posts-delete` entry of `EDGE_ADMIN_ORIGINS`, as for every action; by default the *[edge owner](../../../docs/glossary.md#edge-owner)* only.
- The asker must be a member of the channel of every post they name; a post the asker cannot read is refused without a word about its content.
- Everything after the request — the *request card*, the *confirmer*'s press, the copy before the delete, the check after it, the refusals of a post in a direct or group message, of the log channel's and the *edge*'s own posts — stays as the `admin` spec says.

## Impact

- Affected specs: `commands` (a new requirement).
- Affected code: `src/aimost/edgecmds.py` (the handler and its usage text), `src/aimost/commands.py` (the registry entry), `tests/test_commands.py`, `tests/test_admin_it.py`.
- Affected docs: `docs/admin-relay.md` (the ways to ask), `README.md` (the command list).
- Deployment: the *edge* of a server is updated; a server that wants people to ask names them in `EDGE_ADMIN_ORIGINS` (`posts-delete=<login>|…`).
