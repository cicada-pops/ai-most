## MODIFIED Requirements

### Requirement: A session with a bot asks the owner in chat
A session that has a bot SHALL ask the owner where the owner spoke last.
With an explicit `chat` label — always with buttons in chat (`aimost post --ask`); with an explicit `cli` label — in the terminal.
Without a label (`auto`): the terminal dialog (AskUserQuestion) SHALL be allowed when the owner typed into the session — in the current turn, or in an earlier turn less than `AIMOST_ASK_TERMINAL_S` (1800 s) ago — and no owner's chat event was handed to the session after that; otherwise it SHALL be refused with a hint to `--ask` in the thread of the owner's latest chat event (the DM when there is none).
An inbox wake-up, a session's message and a session-lifecycle command a tool printed into the pane MUST NOT count as the owner typing; the commands are the harness's own, named by the bundled adapter of the harness whose hook asks (its module constant `LIFECYCLE`; an adapter without one — `/wake-up`, `/compact` and `/self-compact`), and the owner's setting adds to them — `<config>/lifecycle`, one command name per line, and `AIMOST_LIFECYCLE`, space-separated, both added — and MUST NOT remove one: a setting naming one new command leaves the harness's commands in force.

#### Scenario: a question in the terminal, label chat
- **WHEN** a session with a bot and the label `chat` calls the terminal question dialog
- **THEN** refused with a hint to `--ask`
Test: `tests/test_hooks.py` (AskGuard)

#### Scenario: auto, the owner typed last
- **WHEN** an unlabelled session with a bot got the owner's chat message at 10:00, the owner typed "do X" into its terminal at 10:05, and the session calls the terminal question dialog
- **THEN** the dialog is allowed
Test: `tests/test_hooks.py` (AskGuardAuto)

#### Scenario: auto, an answer came from a thread later
- **WHEN** the owner typed at 10:05, then the owner's button answer from thread `t1` was handed to the session at 10:10, and the session calls the terminal question dialog
- **THEN** refused; the hint names `--thread t1`
Test: `tests/test_hooks.py` (AskGuardAuto)

#### Scenario: auto, woken from chat
- **WHEN** an unlabelled session with a bot was woken by `/inbox` and given the owner's message from thread `t2`, and nobody typed in its terminal
- **THEN** a terminal question is refused with `--thread t2`
Test: `tests/test_hooks.py` (AskGuardAuto)

#### Scenario: auto, a turn started by another session soon after the owner typed
- **WHEN** the owner typed into the session at 18:05 (that turn ended), at 18:18 another session's message started a new turn, and the session calls the terminal question dialog
- **THEN** the dialog is allowed (l17 28.11, after the live check)
Test: `tests/test_hooks.py` (AskGuardAuto.test_recent_typing_counts_in_a_later_turn)

#### Scenario: auto, a turn started by another session long after
- **WHEN** the owner typed an hour ago, and another session's message started the current turn
- **THEN** refused with a hint to `--ask` (the owner's latest chat thread, or the DM)
Test: `tests/test_hooks.py` (AskGuardAuto.test_turn_from_another_session_asks_in_chat)

#### Scenario: auto, a restart printed /wake-up
- **WHEN** the owner's button answer from thread `t3` was handed to the session, then a restart printed `/wake-up` into its pane, and the session calls the terminal question dialog
- **THEN** refused with `--thread t3`
Test: `tests/test_turn_origin.py` (TypedInTurn.test_lifecycle_commands_printed_by_tools_do_not_count)

#### Scenario: a lifecycle command of the owner's own
- **WHEN** `<config>/lifecycle` lists `park`, and a tool prints `/park` into the pane before the session asks a question
- **THEN** it does not count as the owner typing, and neither does a `/wake-up` a restart printed after it; `/other` does, and a broken file leaves the harness's commands in force
Test: `tests/test_turn_origin.py` (TypedInTurn)

#### Scenario: the harness names its own commands
- **WHEN** the bundled adapter of a harness names `new` and `compact` in its `LIFECYCLE`, a tool prints `/new` into a session of that harness, and the owner's setting is empty
- **THEN** `/new` does not count as the owner typing in that harness's session, and counts in a session of a harness whose adapter does not name it
Test: `tests/test_turn_origin.py` (TypedInTurn)
