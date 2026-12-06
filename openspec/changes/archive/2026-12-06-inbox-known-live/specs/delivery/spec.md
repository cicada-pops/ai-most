## MODIFIED Requirements

### Requirement: A tool can ask whether the bridge knows a role and would wake it
`aimost inbox known <role>...
[--json]` SHALL answer for each named role, reading only: `inbox` — whether the role has an inbox; `in_registry` — whether the [wake registry](../../../../../docs/glossary.md#wake-registry) has an entry for it; `relaunch` — the entry's [relaunch](../../../../../docs/glossary.md#relaunch) with the installation's default applied, or none for a role not in the registry; `adapter` — the adapter the role would be woken through; `has_resume_session` — whether that adapter finds a session to [resume](../../../../../docs/glossary.md#resume), none when the adapter has no `find` or did not answer; `live` — the adapter's answer whether a session of the role is live now (`idle`, `busy`, `waiting` or `none`), none when the adapter has no liveness or did not answer; and `wakes_closed` — true when a closed session of the role would be resumed, that is when it is in the registry with `relaunch` `on` and the adapter finds a session.
The exit code SHALL be 0 when every named role has `wakes_closed` true, 1 when one has not, and 2 for a usage error; `--json` SHALL print one object per role in the order given, and the text form SHALL name, for each role that would not be woken, the reason and the owner's command that changes it.
The command MUST NOT write a file, change the registry, launch a session or post anything: whether a closed role is brought back stays the owner's `relaunch`, and a tool that hands work to roles tells the owner instead of getting around it.

#### Scenario: a role ready to be woken
- **WHEN** `ops` has an inbox, an entry with `relaunch = "on"`, and the `claude` adapter finds its session
- **THEN** `aimost inbox known ops --json` prints `inbox`, `in_registry`, `has_resume_session` and `wakes_closed` true with `relaunch` `on` and `adapter` `claude`, and the exit code is 0
Test: `tests/test_inbox.py` (InboxKnown.test_ready_role)

#### Scenario: a role the owner has not let be brought back
- **WHEN** `ops` is in the registry with `relaunch = "warn"`
- **THEN** the exit code is 1 and the text form says that a closed `ops` is not resumed and names `aimost wake add ops --relaunch on`
Test: `tests/test_inbox.py` (InboxKnown.test_warn_role_is_not_woken_and_owner_command_named)

#### Scenario: a role the bridge has never seen
- **WHEN** `nobody` has no inbox, no entry and no session
- **THEN** the exit code is 1, `inbox` and `in_registry` are false, and the text form says that the role has never been started and how to start it once
Test: `tests/test_inbox.py` (InboxKnown.test_unknown_role)

#### Scenario: it changes nothing
- **WHEN** the command is run for any roles
- **THEN** the inbox directory, the registry and the adapter's sessions are as they were, and nothing was launched
Test: `tests/test_inbox.py` (InboxKnown.test_it_changes_nothing_and_launches_nothing)

#### Scenario: a live role is told apart
- **WHEN** `ops` has a live idle session and `relaunch = "warn"`
- **THEN** `aimost inbox known ops --json` prints `live` `idle` and `wakes_closed` false, and the exit code is 1: `live` does not change the answer about a closed session
Test: NEW (`tests/test_inbox.py` InboxKnown)
