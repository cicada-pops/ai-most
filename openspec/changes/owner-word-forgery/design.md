# Design: server-attested identity only

## Decisions

### D1. What is attested and what is writable

Attested by the chat server, because the writer's credential is not on this machine or the field is set by the server:
- the `user_id` of a post's author, and the `user_id` of a reaction;
- a post authored by the edge account, whose token lives on the chat host (the edge sees the pressing user's id from the server's callback, not from a client field).

Writable by a bot, or by a session through the files it shares with the bridge:
- the properties of a post a bot authored (`aimost_confirm`, `aimost_answers`), because a bot may patch its own posts and the server does not say who patched;
- signatures made with a key readable by the session (`EDGE_SECRET` in the connection's environment): the signature of a command post, and the signed mark that pauses a thread's delivery (`looparb`); the pause mark stays forgeable and is left as it is, because forging it only stops delivery;
- files under the state directory (`marks/`, the inbox).

The bridge accepts the owner's word only from the first list.

### D2. Three ways the owner's word arrives

1. A post authored by the owner's human account: the author id is compared with the owner id the connection remembered, never with a login string.
2. A reaction by the owner's account: `on_reactions` already compares the reaction's `user_id` with the owner id; this stays.
3. A press: the edge, on a button press, posts a record in the post's thread as the edge account, carrying the pressed post, the answer, the pressing user's id and the time; the bridge counts the press only from that record and re-reads it from the server.
   The edge keeps writing the properties of the bot's post so the post still shows the choice; they are display and a pointer, no longer proof.

A bot cannot become any of the three: it holds no token of the owner's account or the edge account.
The edge account is identified by its id, whichever kind it is, a bot or a human: its records are trusted, and every other bot is refused.
Creating bots is a separate job that needs a human account, because the chat server refuses the creation request to a bot session; the rule does not depend on it, and the account that relays presses may be a bot or a human.

### D3. Who reads presses today, and what each property is afterwards

The press writes properties into the bot's post (`edge.py` `_patch_marks` and the confirm and answer branches), and the bridge reads them in several places.
After this change each one is a pointer or display, and only an attested record is proof:

| property | read by | after |
| --- | --- | --- |
| `aimost_confirm` | `confirm.request`, `link.py` (owner touched), `looparb` | display and pointer; `request` counts only the edge's record |
| `aimost_answers` | `waiting.on_answers`, `link.py` (`on_command_answer`, the answer to "the command is old — still needed?"), `prefixsuggest`, `looparb`, `askstore` | display and pointer; an answer counts only through the edge's record |
| the `done` mark of an answer | `waiting.on_answers` | written by a plugin on the server, which checks that a person answered; counts only after the bridge asks that plugin (D7) |
| `aimost_waiting_drop`, `aimost_waiting_snooze` | `waiting.on_waiting_drop`, `on_waiting_snooze` | the owner's press cancels or snoozes a question: counts only through the edge's record |
| `aimost_discuss` | `waiting.on_discuss` | opens a discussion in a direct message: counts only through the edge's record |
| `owner_touched` (`link.py`, used by the loop guard) | the loop guard | a bot-patched property must not reset the guard: it reads the attested records and the owner's own posts and reactions |
| `confirm.GRANTS` of plugins | hooks | the list of functions a plugin registers to count a command as confirmed by its own means; it may read a press, so it must read the helper below, never the properties |

All readers move behind one helper that returns the attested presses of a post — the edge-authored records in its thread — and nothing else.

### D4. Command posts

`on_command` accepts a post only if its author is the edge account.
A refused post is marked done and leaves a `not-routed` record `command-not-from-edge`; no reply goes into the thread, so a steerable session gets no free probe.
The signature stays as a second check, not as the first.

The edge account is named by the connection setting `EDGE_ACCOUNT=<login>`.
The setup command resolves it once to an id and stores it next to the owner's id, in the way the owner's id is stored (`<state>/link/<connection>.owner.json`, a sibling file for the edge); the bridge compares ids, never logins.
The edge account may be a bot or a human: the rule trusts the id.

### D5. What the owner approved, a one-shot, and `spend`

The edge's record carries what the owner approved, taken by the edge from the server at press time and not from the button's context, which a bot could have signed with a key it can read:
- the hash of the text of the post the owner pressed on, read from the server then;
- the role of the asking bot, which the edge takes from the post's author, and a press on a post whose author is not the bot of that role is refused;
- the command block the owner saw, verbatim, and the `merges` line: the edge copies them from the post it read and does not parse them out of the card's text and does not reduce them to a hash.

`confirm.request` saves the mark with the id of the record.
`spend` reads the record from the server and requires: the edge account as its author, an allowed pressing user, the confirmation id, at most 15 minutes, and the role of the command's session; the file's `commands` and `merges` must equal the record's block, and a file that lists more is refused.
A mark without a record, with a record that does not check, or while the server cannot be reached is refused: "I could not check" is a refusal.
A dangerous command with the chat server unreachable is refused after a timeout of about 5 seconds, with the hint "chat unreachable, retry later".

A confirmation covers each command it lists once.
Which commands have already run under a record is kept in a per-command ledger, a file of the bridge's state keyed by the record id and the command, and written by `spend` before the command runs.
It stops a reset of `used` or `ran` in the marks file; a session of the same operating-system user can edit this file too (D6).

### D6. What stays open, and the precondition

The rule targets an installation where the chat server is a separate host that the session's operating-system user cannot reach into.
There the edge account's token stays on the chat host, and forging the owner's "yes" through the chat is impossible without the owner's account.

An installation where the chat server or the edge runs on the same machine under reach of the session's user is an exception and a consciously accepted risk.
Reach means, for instance, the user is in the `docker` group and can read the edge container's environment or run the server's local administration command, or can read a compose or environment file.
There the rule defends against injected text and a session not trying to defeat it, not against a session that reads the edge's token; the recommendation is to run agents in a sandbox or inside a container.
`aimost setup --check` warns when the edge container is reachable by the session's user (detected, for example, by access to the container runtime together with a local chat server).

Even on a separate chat host the session shares the bridge's operating-system user, and this change does not close:
- a command the guard's patterns do not recognise, for instance a call of the code host's merge API (GitLab or GitHub) with `curl`;
- editing the owner's files the session can write: `peer-tools`, `peer-readonly`, `confirm-patterns`, `confirm-deny`, the marks `.chat` and `.peer` (a removed `.chat` switches the confirmation guard off), the bridge's state files, including the ledger of D5;
- skipping a hook that would call `spend` for an action outside the bridge, changing its own settings, reading the configuration and writing its own inbox.

These are not protected while the session and the bridge share an operating-system user.
The remedy is OS-level isolation — the bridge and its state under another user — which is a backlog direction.

### D7. The `done` mark of an answer

A server-side plugin may take a press itself and write `done` into the answer, after it checked that a person answered.
The mark is a bot-patchable property like the others, so the bridge counts a `done` answer only after it asks that plugin over the server (`GET /plugins/<id>/…`) whether it recorded this answer; "no", an error or no reply means not counted.
The value of the mark is the plugin's id as the server knows it, so a plugin that writes `done` writes its own id: no per-connection mapping to configure.
A writer that today writes a short name instead of its id adopts its id together with the check.
The contract is minimal: the plugin answers with whether it recorded the answer for the post and part, and the id of the user who gave it, which the bridge checks against the allowed set.

## Questions

### Q1. How does the bridge learn the edge account's id?
Decided 07.12: the connection setting `EDGE_ACCOUNT=<login>`, resolved once to an id by the setup command and remembered next to the owner's id (D4).
"Trust the first verified post" is rejected as a default: a bot could be first.

### Q2. Is the edge account a human account or a bot?
Decided 07.12: either; the rule trusts the id named in Q1 and refuses every other bot.
Seen on a live installation: the edge account is a bot with the system administrator role; `docs/admin-relay.md` asks for a human account only for the admin path that creates bots, which is a separate job (D2).

### Q3. Can the edge post a record into any thread it must?
Decided: yes for a direct message with a role's bot, where the edge is not a member: the edge account's role lets it post there (seen on a live installation).
Not verified: a thread in a channel the edge is not a member of; read by the integration test on a stand (task 1).

### Q4. Do reactions expose the user in the API the bridge uses?
Decided: yes.
Posts are read through one REST path (`GET /channels/{id}/posts?since=` in `link.py`); the websocket only wakes the pass.

### Q5. Does a press by a co-owner or a confirmer count the same way?
Decided 07.12: yes; the edge's record carries the pressing user's id, and the bridge applies the existing allowed set (owner, co-owners, confirmers) to it.

### Q6. What does `spend` do while the server is unreachable?
Decided 07.12: refuses after about 5 seconds, with the hint "chat unreachable, retry later" (D5).
Verified in code: a hook already holds the role bot's token; today no hook calls the network synchronously, and `spend` would be the first, only for a command that matched a dangerous pattern.
Not verified: whether the network is open to a hook under a harness sandbox.
To be checked by hand (task 1).

### Q7. What happens to confirmations and questions already open at the upgrade?
Decided 07.12: they expire as unanswered; the 15-minute window makes this short, and the version note says so.
Records written before `confirm-binds-command` (the change that made a confirmation cover each listed command once) are already refused for a merge; the note is written the same way.

### Q8. Where does the ledger live?
Decided 07.12: a file in the bridge's state keyed by record id and command (D5); it stops a reset of the marks file, not a same-user session that edits the ledger (D6).
The edge cannot keep it: it does not know when a command runs on the owner's machine.
Not verified: whether the hook that runs `spend` can reach the bridge's state path in every installation.

### Q9. Is a typed answer a confirmation?
Decided 07.12: no. The canon says a dangerous action needs a button, so a confirmation counts only through the edge's record of a press; a typed `yes` or a reaction counts as the owner's word for a question that allows free text, and never for a confirmation, and a `yes` said in a thread for another question counts for nothing.

### Q10. What is the route of the plugin check of D7?
Open: the proposal fixes the shape (`GET /plugins/<id>/…`, the plugin id taken from the `done` value) and leaves the exact path and body to the first plugin that implements it.
