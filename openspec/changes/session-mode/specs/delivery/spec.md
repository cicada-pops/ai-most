## MODIFIED Requirements

### Requirement: Session mode — chat or cli
A session's mode SHALL be `chat` (the inbox wakes it and delivers mid-turn, questions go to chat), `cli` (cut off from the inbox: woken only by a local peer's message, other events wait for `/inbox` typed by the owner, questions in the terminal), or `auto` — no label.
In `auto` delivery SHALL follow the derived mode (`chat` if the role is named in the wake registry or has its own bot, otherwise `cli`), and a blocking question SHALL go where the owner spoke last (authority spec).
Mode derivation needs only the name: when a registry is present but cannot be resolved into entries (a newer `version`, damage), a name a line-level scan of the file recovers in either shape's name syntax keeps its role in `chat` — a half-broken registry MUST NOT silently re-label roles to `cli`, which would change receipts and hook behavior along with waking; a damage so complete that no name is recoverable is indistinguishable from an unlisted role and derives as one, and the visible wake-off reason naming the file is what tells the owner that happened.
A live background session MUST NOT be labelled `cli` (nobody reads its terminal): `aimost inbox mode <role> cli` and `/agent mode <role> cli` SHALL refuse it with the same reason, the command line with exit code 3, and a session that is not live is not refused.
A label SHALL be the owner's choice only: no hook, dispatcher or launch writes one.
An unlabelled session that is live in the background (its adapter's `sessions()` reports it `background` or `role_session`, or the session's own hook runs with `CLAUDE_CODE_SESSION_ATTENDED=0`, as a role started with `--agent`, or under Codex) SHALL derive `chat` for waking and delivery while it is so, with the source `background`; the derivation is recomputed on every read and leaves nothing behind, so the same session attached to a terminal and typed into is not held in `chat` by its past.
A derived mode MUST NOT decide where a question goes: an unlabelled session asks where the owner spoke last (authority spec), whatever it derives.
An explicit label (`aimost inbox mode <role> chat|cli`) SHALL win; `aimost inbox mode <role> auto` SHALL remove it.
In `cli` mode the dispatcher MUST NOT wake the session except for an unread local peer event (kind `message` or none, no `via`, not held), and then only a live idle session — it MUST NOT launch, resume or report as an orphan a closed one; the delivery hook MUST NOT deliver on PostToolUse nor block Stop and SHALL show the owner "📬 N new in inbox — /inbox"; `aimost inbox put` SHALL store the event and tell the sender the session answers on `/inbox`; the bridge SHALL react ⌨️ instead of 📬.
The peer guard MUST act in `cli` as in `chat`.

#### Scenario: a session started by hand
- **WHEN** the owner starts `claude`, names the session `foo`, it has no bot and is not named in the wake registry
- **THEN** `aimost inbox mode foo` prints `cli (auto: default)`; chat events do not wake it
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role with a bot
- **WHEN** `foo` has its own bot and no label
- **THEN** `aimost inbox mode foo` prints `chat (auto: own bot; questions where the owner spoke last …)` — the first word stays the delivery mode, callers read it
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: another session writes to a cli session
- **WHEN** a session calls `aimost inbox put foo --from hash "…"`, and `foo` is in `cli`
- **THEN** the event is stored, the sender sees "foo is in CLI mode — it is woken if idle and live, otherwise it answers when its owner runs /inbox", exit 0
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: the registry is broken, the role keeps its shape
- **WHEN** the registry file cannot be resolved into entries and `foo` was named in it
- **THEN** `foo` still derives `chat`, and the wake-off reason reaches the owner the registry requirement says
Test: `tests/test_wake_readers.py` (ModeOf)

#### Scenario: a peer's message wakes an idle cli session
- **WHEN** a session on the same machine puts a message into the inbox of an idle live `cli` session, along with a chat event
- **THEN** the dispatcher wakes it once with "1 new in inbox — /inbox" (the peer events only); the session reads its inbox itself
Test: `tests/test_dispatch.py` (CliPeerWake)

#### Scenario: a chat event does not
- **WHEN** only chat events (with `via`) or other kinds are unread in a `cli` inbox
- **THEN** nobody is woken and the decision log says `mode-cli`
Test: `tests/test_dispatch.py` (CliPeerWake, Trace)

#### Scenario: a closed cli session is left alone
- **WHEN** a peer's message waits for a `cli` session that is not live
- **THEN** nothing is launched or resumed, no direct message goes out, the log has one line an hour and the decision log says `cli-no-live`
Test: `tests/test_dispatch.py` (CliPeerWake)

#### Scenario: a background session is refused cli at the command line
- **WHEN** `aimost inbox mode ops cli` is run while a live background session named `ops` exists
- **THEN** exit code 3 with the reason, and no label is written; for a closed `ops` the label is written
Test: `tests/test_commands.py` (Mode), `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role session
- **WHEN** a live session named `ops` is reported with `role_session` by its adapter and has no label
- **THEN** `ops` derives `chat` with the source `background`, and no label file is written
Test: `tests/test_dispatch.py` (Wake), NEW

#### Scenario: a background session the owner attaches to and types into
- **WHEN** an unlabelled session `ops` runs in the background with its own bot, the owner attaches a terminal to it and types a message, and the session asks a blocking question in that turn
- **THEN** the question is asked in the terminal, no label file exists for `ops`, and `aimost inbox mode ops` prints `chat (auto: background; questions where the owner spoke last …)`
Test: NEW (`tests/test_hooks.py` AskGuard, `tests/test_inbox.py` SessionMode)

## ADDED Requirements

### Requirement: `/session-mode` answers in the terminal without a model turn
The plugin SHALL ship the command `/session-mode [cli|chat|auto]` for a Claude Code session, handled entirely by the bridge's prompt hook: the hook resolves the role as `/inbox` does (`AIMOST_ROLE`, else the session's name), applies the argument exactly as `aimost inbox mode <role> <arg>` does — the same refusal of `cli` for a live background session, the same label file — and refuses the prompt with one line for the owner, so the model never sees the prompt and takes no turn.
Without an argument the line SHALL show the mode as `aimost inbox mode <role>` prints it; with an argument it SHALL show the mode before and after (`ops: chat (label) → auto (own bot)`); a session without a role name SHALL get "this session has no name — /rename <role> first" and nothing is written.
Where the bridge is not set up the hook SHALL stay silent and the command file SHALL tell the model to say only that the bridge is not set up here.

#### Scenario: the owner returns a session to auto
- **WHEN** a session named `ops` carries the label `chat` and the owner types `/session-mode auto` in its terminal
- **THEN** the label file is gone, the terminal shows `ops: chat (label) → chat (auto: own bot; …)`, and the transcript holds no model turn for that prompt
Test: NEW (`tests/test_hooks.py` SessionMode)

#### Scenario: an unknown word
- **WHEN** the owner types `/session-mode on`
- **THEN** the line says the mode is cli, chat or auto, nothing is written, and the model takes no turn
Test: NEW (`tests/test_hooks.py` SessionMode)

#### Scenario: a session without a name
- **WHEN** an unnamed session without `AIMOST_ROLE` gets `/session-mode chat`
- **THEN** the line asks for `/rename` first and no label file is written for any role
Test: NEW (`tests/test_hooks.py` SessionMode)
