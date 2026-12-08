## MODIFIED Requirements

### Requirement: The owner's words in the terminal clear the peer mark
A message the *owner* types into the session's terminal in the middle of a peer turn SHALL clear the *[peer mark](../../../../../docs/glossary.md#peer-mark)*: the rest of the turn is the *owner*'s.
Who started the turn is a fact of the harness, answered by the bundled *[adapter](../../../../../docs/glossary.md#adapter)* of the harness whose hook asks — its function `turn_origin(hook_input, since)`, read without calling a discovered *adapter*: `owner` (the *owner*'s words started the turn, or were typed into it, at or after `since`), `owner_chat` (the *owner*'s chat message started it), `peer` (a peer's post started it) or `unknown`.
The *[bridge](../../../../../docs/glossary.md#bridge)*'s marks decide when the answer is `unknown` or the *adapter* has no such function, exactly as they do for a turn without a record; an answer `peer` MUST hold the guard even when the *peer mark* is gone, and an answer `owner` MUST clear the mark.
For Codex the record is a label of the turn that the *bridge*'s own prompt hook writes at the turn's start (the next requirement), and the bundled `codex` *adapter* answers from the label whose `turn_id` equals the input's.
Messages from other sessions MUST NOT clear it.

#### Scenario: the owner types into the terminal mid-turn
- **WHEN** the *peer mark* is set, and the *owner* types into the session's terminal
- **THEN** the mark is cleared, a writing command goes through
Test: `tests/test_hooks.py` (PeerGuard: owner typing, owner turn after the mark), `tests/test_turn_origin.py`

#### Scenario: the adapter answers who started the turn
- **WHEN** the *adapter* of a harness answers `peer` for a turn whose *peer mark* was cleared by something else, and the session calls a writing command
- **THEN** refused as in a peer turn
Test: `tests/test_hooks.py` (GuardSeam.test_the_origin_answer_holds_the_guard_without_the_mark)

#### Scenario: an adapter that cannot tell
- **WHEN** the *adapter* answers `unknown` for a turn whose *peer mark* is set
- **THEN** the mark decides: a writing command is refused
Test: `tests/test_hooks.py` (GuardSeam.test_unknown_origin_falls_back_on_the_marks)

#### Scenario: a Claude Code chat-started turn stays on its mark
- **WHEN** the bundled `claude` *adapter*'s `turn_origin` is asked for a transcript of a chat-started turn
- **THEN** it never answers `owner_chat`; the `.chat` mark is the source for Claude Code
Test: `tests/test_adapters.py` (GuardFacts.test_claude_never_answers_owner_chat)

#### Scenario: the owner types after a peer's Codex turn
- **WHEN** a Codex role's last turn was started by a peer's post, its *peer mark* is still set, and the *owner* types a prompt in the terminal
- **THEN** the turn is labelled `owner` with its `turn_id`, the *adapter* answers `owner`, the *peer mark* is gone, and `git commit` in that turn passes the peer guard
Test: `tests/test_hooks.py` (CodexTurnSource.test_owner_prompt_clears_peer_mark)

## ADDED Requirements

### Requirement: A Codex turn carries its source from the bridge's own prompt hook
On a Codex `UserPromptSubmit` the inbox hook SHALL label the turn, before it hands any event, in the *[turn label](../../../../../docs/glossary.md#turn-label)* `<marks>/<role>.turn` with the input's `turn_id`: `wake` when the prompt starts with the dispatcher's wake prefix for this role, and `owner` for any other prompt.
A continuation after the hook blocked `Stop` fires no `UserPromptSubmit` and keeps its `turn_id`, so it keeps the turn's label.
The events handed in a turn not labelled `owner` — at its start, after a tool call, or on a blocked `Stop` — SHALL raise its label: `chat` for the *[owner](../../../../../docs/glossary.md#owner)*'s chat message, `peer` for a peer's post.
A label MUST NOT go down within a turn, with one exception the canon already makes for Claude Code: a prompt the *owner* types into the running turn (Codex fires `UserPromptSubmit` for it under the same `turn_id`) labels the rest of the turn `owner` and clears the marks.
An `owner` turn SHALL clear the peer and chat marks set before it, and a peer's post text MUST NOT be handed into it: only the events before the first peer post and one line about the rest, the post itself waiting for a turn of its own.
The bundled `codex` *adapter*'s `turn_origin` SHALL answer `owner`, `owner_chat` or `peer` from the label whose `turn_id` equals the input's, and `unknown` for a `wake` label, for no label, for a label of another turn and for a label it cannot read; the guards then decide on the marks as for any `unknown`. Test: `tests/test_hooks.py` (CodexTurnSource), `tests/test_adapters.py` (CodexFacts) — NEW

#### Scenario: a wake with a peer's post
- **WHEN** the dispatcher resumes a Codex role with its wake prompt and the batch holds a peer's post
- **THEN** the turn is labelled `wake`, then `peer` once the post is handed, and `git push` in it is refused with the hint to `aimost confirm`
Test: `tests/test_hooks.py` (CodexTurnSource.test_wake_raised_to_peer) — NEW

#### Scenario: the owner's chat message starts a turn
- **WHEN** the batch of a wake holds the *owner*'s chat message and no peer post
- **THEN** the label becomes `chat`, the *adapter* answers `owner_chat`, and a command matching `confirm-patterns` needs the *owner*'s button
Test: `tests/test_hooks.py` (CodexTurnSource.test_chat_message_makes_an_owner_chat_turn) — NEW

#### Scenario: the bridge's own continuation
- **WHEN** the inbox hook blocks `Stop` with a batch holding a peer's post, and Codex continues the turn under the same `turn_id` with no `UserPromptSubmit`
- **THEN** the label of that turn is `peer` from the `Stop` on, and a writing command in the continuation is refused
Test: `tests/test_hooks.py` (CodexTurnSource.test_a_blocked_stop_raises_the_label) — NEW

#### Scenario: the owner types into a running peer turn
- **WHEN** a Codex turn is labelled `peer`, and the *owner* types a message into it, which Codex submits after the next tool call as `UserPromptSubmit` with the same `turn_id`
- **THEN** the label of that turn becomes `owner`, the *peer mark* is cleared, and the next `git commit` in the turn passes the peer guard
Test: `tests/test_hooks.py` (CodexTurnSource.test_owner_typing_mid_turn_takes_the_turn) — NEW

#### Scenario: no peer text in the owner's turn
- **WHEN** the *owner* types a prompt while the inbox holds the *owner*'s chat message and then a peer's post
- **THEN** the turn gets the *owner*'s message and one line naming the peer's post as waiting; the post's text is not in the turn
Test: `tests/test_hooks.py` (CodexTurnSource.test_owner_turn_gets_no_peer_text) — NEW

#### Scenario: no label for this turn
- **WHEN** the label holds another `turn_id`, or there is none, and the *peer mark* is set
- **THEN** the *adapter* answers `unknown` and the peer guard refuses a write as it does today
Test: `tests/test_hooks.py` (CodexTurnSource.test_no_label_falls_back_on_marks), `tests/test_adapters.py` (CodexFacts.test_a_label_of_another_turn_is_unknown) — NEW

### Requirement: A Codex file edit is read through the adapter's facts
The bundled `codex` *adapter* SHALL list `apply_patch` in `WRITE_TOOLS` with a reader that answers every path the patch adds, updates, deletes or moves to, resolved against the input's `cwd`, and `None` for a patch it cannot read; the peer guard's rules for a listed writing tool then apply: in a peer turn every path MUST be inside the *[scratch directories](../../../../../docs/glossary.md#scratch-directory)*, and a patch whose paths cannot be read MUST be refused. Test: `tests/test_hooks.py` (CodexPatchGuard), `tests/test_adapters.py` (CodexFacts) — NEW

#### Scenario: a peer's turn patches the repository
- **WHEN** a Codex turn is labelled `peer` and the session calls `apply_patch` updating `src/app.py` of its repository
- **THEN** refused with exit code 2 and the reason naming the scratch directories; the same patch into `/tmp/x.py` passes, and in a turn labelled `owner` both pass
Test: `tests/test_hooks.py` (CodexPatchGuard.test_patch_outside_scratch_refused) — NEW

#### Scenario: a move out of scratch
- **WHEN** in a peer turn a patch updates `/tmp/x.py` with `*** Move to: src/x.py`
- **THEN** refused, because the move target is outside the scratch directories
Test: `tests/test_hooks.py` (CodexPatchGuard.test_move_out_of_scratch_refused) — NEW

#### Scenario: a patch that cannot be read
- **WHEN** in a peer turn `apply_patch` arrives with an input the reader cannot parse
- **THEN** refused: no path known, no write allowed
Test: `tests/test_hooks.py` (CodexPatchGuard.test_unreadable_patch_refused) — NEW
