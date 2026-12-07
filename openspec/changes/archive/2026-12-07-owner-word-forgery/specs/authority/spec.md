## ADDED Requirements

### Requirement: The owner's word comes only from what the chat server attests
The bridge SHALL accept a confirmation, an answer, a command or any other word as the [owner](../../../../../docs/glossary.md#owner)'s only when the chat server attests who gave it: a post authored by the owner's human account, a reaction by the owner's account, or a post authored by the edge account that relays a button press.
The words counted as the owner's are those of the owner and, within their role, of the role's co-owners, as the canon of this spec already says; a press on a confirmation also counts from the role's confirmers, and a press on a question from its addressees, each by the user id the edge's record carries and checked against the allowed set (owner, co-owners, confirmers), never against a login string or a property of the post.
The owner SHALL be identified by the account id the connection remembers, never by a login string; a [bot](../../../../../docs/glossary.md#bot) SHALL be any account the server flags as a bot or that the connection lists among its bots, other than the [edge account](../../../../../docs/glossary.md#edge-account), which the connection names by `EDGE_ACCOUNT` and the bridge identifies by the id it resolved once, whichever kind the account is.
The bridge MUST NOT take as proof the properties of a post a bot authored, a signature made with a secret the session can read, a file in the state directory, or the session's own inbox.
A bot's post, edit or file is never evidence of the owner.

#### Scenario: a bot patches its own confirmation
- **WHEN** a session edits its confirmation post so that the recorded press names the owner's user id
- **THEN** the confirmation does not count and nothing is spent
Test: NEW (`tests/test_confirm.py`, red first)

A confirmation of a dangerous action SHALL count only through the edge's record of a button press; a typed `yes` or a reaction MUST NOT confirm it, and a `yes` said for another question counts for nothing.
A typed answer or a reaction counts as the owner's word only for a question that allows free text or a reaction.

#### Scenario: the owner answers
- **WHEN** the owner presses a button, types an answer to a question that allows text, or reacts where the post asks for a reaction
- **THEN** the answer counts as the owner's, through the edge's record, the owner's post or the owner's reaction

#### Scenario: a typed yes does not confirm
- **WHEN** the owner types `yes` in the thread of a confirmation
- **THEN** the confirmation does not count; only the button does
Test: NEW (`tests/test_confirm.py`, red first), NEW (`tests/test_waiting.py`)

### Requirement: A confirmation mark names its attested record
A confirmation mark SHALL carry the id of the attested record that granted it, and spending the mark SHALL check that record against the chat server: its author is the edge account, the pressing user is allowed, the confirmation id matches, it is at most 15 minutes old, and the command has not already run under it according to a per-command ledger in the bridge's state, keyed by the record id and the command, that a reset of the marks file does not undo.
The actions it covers SHALL be those of the record, which carries the command block the owner saw verbatim and the `merges` line, copied by the edge from the post it read on the server at press time; the file's `commands` and `merges` MUST equal them, and a press on a post whose author is not the bot of that role MUST be refused.
A mark without a record, with a record that does not check, or while the server cannot be reached MUST be refused; with the server unreachable the refusal comes after about 5 seconds and says "chat unreachable, retry later".
A `done` mark on an answer, written by a plugin on the server, SHALL count only after the bridge asks that plugin over the server whether it recorded the answer; "no", an error or no reply does not count.

#### Scenario: a bot writes a done mark
- **WHEN** a session writes a `done` mark on an answer, and the plugin it names did not record that answer
- **THEN** the answer does not count and no `answer` event reaches the inbox
Test: NEW (`tests/test_waiting.py`, red first)

#### Scenario: a spent confirmation set back to unused
- **WHEN** a confirmation was spent and the session rewrites its marks file with `used: false`
- **THEN** the spend is refused for every command the ledger lists as run
Test: NEW (`tests/test_confirm.py`, red first)

#### Scenario: a hand-written mark
- **WHEN** a session writes `<state>/marks/<role>/<id>.json` by hand and runs a command under that id
- **THEN** the spend is refused and the mark is not used up
Test: NEW (`tests/test_confirm.py`, red first)

### Requirement: The threat model — a role session is trusted but steerable
The project SHALL treat a role session as trusted and steerable by text it was fed.
The hooks, the confirmations and the sender weights guard against a session's mistakes and against injected text, such as a peer's post or a page the session read; they do not guard against a session that sets out to defeat its own machine.
A session runs as the same operating-system user as the bridge, so it can read the bridge's configuration, write the state directory, skip a hook by changing its own settings, and write its own inbox.
What the previous requirements close is acting as the owner through the chat without the owner's account or the edge's token.
An owner who needs more SHALL run the bridge and its state as a separate operating-system user that the session cannot read or write; the project does not provide that.
The rule targets an installation where the chat server is a separate host that the session's operating-system user cannot reach into; where the chat server or the edge runs on the same machine under reach of that user, for instance a user in the `docker` group, the rule defends against injected text only, the risk is accepted, and `aimost setup --check` warns when the edge container is reachable by the session's user.
It does not close a command the guard's patterns do not recognise, such as a direct call of the code host's merge API (GitLab or GitHub), nor an edit of the owner's files the session can write (`peer-tools`, `peer-readonly`, `confirm-patterns`, `confirm-deny`, the marks `.chat` and `.peer`, the ledger); these are not protected while the session and the bridge share an operating-system user, and the remedy is OS-level isolation.
The threat model SHALL be summarised in `SECURITY.md`, and no other document may contradict it.

#### Scenario: a reader asks what is promised
- **WHEN** a reader looks for the attacker the hooks are built against
- **THEN** the spec names injected text and mistakes, and says plainly that a session set on defeating its own machine is not covered while it shares the bridge's user
Test: NEW (`tests/test_glossary.py` keeps the links to this requirement honest; the wording is read, not run)
