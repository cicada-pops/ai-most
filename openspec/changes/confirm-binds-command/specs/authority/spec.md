## MODIFIED Requirements

### Requirement: A confirmation describes the action
`aimost confirm` SHALL take the action as fields (`--spec <action.json>`): what (`do`), why and at whose request (`why`), what happens step by step (`steps`, 1–7), what stays the same (`keeps`), how to undo it or why it cannot be undone (`rollback`), and optionally the merge requests it is about (`mrs`), the ones it merges (`merges`) and the commands it covers (`commands`).
A missing field, a bare shell command in a meaning field, an unknown field, or a merge request in `merges` that is already merged or closed MUST be refused with exit code 4 before anything is posted; the two-free-strings form MUST be refused with exit code 2. The post SHALL show the fields in a fixed template, a card per merge request (title, state, CI on the head commit — from a plugin, otherwise "not checked") the commands in a code block, and a rule line that promises a merge only for the merge requests in `merges`.
On a press the edge SHALL keep the text the presser saw and add the outcome.
A merge command under a confirmation (`glab mr merge`, `gh pr merge`) SHALL go through only when the confirmation names that merge request in `merges`; a merge request only in a card or a step is not covered.
Any other dangerous command under a confirmation SHALL go through only when its text after the prefix equals one of the confirmation's `commands` as a whole, runs of whitespace collapsed; a command that matches none, or a confirmation without `commands`, SHALL be refused without spending the confirmation.
A confirmation with several `commands` SHALL let each of them through once within its 15 minutes, in any order, and SHALL be spent when the last one has run; a listed command run a second time SHALL be refused.

#### Scenario: a "yes" to closing a review is not a "yes" to a merge
- **WHEN** the owner confirmed "close the review" whose card shows `api!46`, and the session runs `AIMOST_CONFIRM=<id> glab mr merge 46 -R group/api`
- **THEN** refused: the confirmation does not name `api!46` in `merges`; the confirmation is not spent
Oracle: upstream `chat-confirm-template.test.sh`, `chat-confirm.test.sh`. Test: `tests/test_confirm_spec.py`, `tests/test_hooks.py` (ConfirmGuard.test_a_merge_only_for_the_merge_requests_in_merges, PeerGuard), `tests/test_confirm.py` (RealServer), `tests/test_edge.py` (test_confirm_described_by_fields_keeps_the_text), `tests/test_gitlab.py` (Cards)

#### Scenario: a "yes" to one command is not a "yes" to another
- **WHEN** the owner confirmed a card whose `commands` is `deploy.sh prod`, and the session runs `AIMOST_CONFIRM=<id> deploy.sh prod && rm -rf data`
- **THEN** refused: the command is not one of the confirmation's `commands`; the confirmation is not spent, and `AIMOST_CONFIRM=<id> deploy.sh  prod` then goes through once
Test: NEW (`tests/test_hooks.py` ConfirmGuard)

#### Scenario: the owner sees what will run
- **WHEN** a confirmation is asked with `commands: ["deploy.sh prod"]`
- **THEN** the card shows `deploy.sh prod` in a code block, and the edge keeps it on a press
Test: NEW (`tests/test_confirm.py`)

#### Scenario: one "yes" for an action of several commands
- **WHEN** the owner confirmed a card whose `commands` are a backup, a config change and a reload, and the session runs them one after another, each with the prefix
- **THEN** each goes through once; the confirmation is spent after the third, and a second run of the backup is refused
Test: NEW (`tests/test_hooks.py` ConfirmGuard)
