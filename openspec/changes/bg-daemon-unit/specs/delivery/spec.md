## MODIFIED Requirements

### Requirement: The memory cap applies to what it bounds
A launch whose command is the session itself (a detached *adapter* unit, a `cmd` entry, the messenger, the courier) SHALL run under the memory cap `AIMOST_WAKE_MEM`.
A launch of an *[adapter](../../../../../docs/glossary.md#adapter)* that declares `HANDS_OFF = True` — its command only hands the session to a *[harness daemon](../../../../../docs/glossary.md#harness-daemon)* and exits — SHALL run in a scope of its own, out of the dispatcher's service cgroup, without a memory cap: the scope holds the client and not the session.
Such an *adapter* MAY name the user unit that hosts its *harness daemon* (`DAEMON_UNIT`); where a user systemd exists, the dispatcher SHALL start that unit before the launch when it is not active, so that the sessions live under the unit's cap and not in the scope of whichever launch came first.
The unit failing to start MUST NOT stop the launch; the dispatcher's log SHALL name the failure.
`aimost setup` SHALL install the bundled unit `aimost-claude-daemon.service`, which runs `claude daemon run` under `MemoryMax` = `AIMOST_BG_MEM` (default `48G`) and `MemorySwapMax=0` and restarts it when it exits; the bundled `claude` *adapter* declares `HANDS_OFF` and names that unit.

#### Scenario: the client of a hands-off launch
- **WHEN** a role of the `claude` *adapter* is resumed where a user systemd exists
- **THEN** the launch runs under `systemd-run --scope` with neither `MemoryMax` nor `MemorySwapMax`
Test: `tests/test_dispatch.py` (Scope.test_a_hands_off_launch_has_no_cap)

#### Scenario: the daemon's unit is started first
- **WHEN** a role of the `claude` *adapter* is resumed and `aimost-claude-daemon.service` is not active
- **THEN** the dispatcher runs `systemctl --user start aimost-claude-daemon.service` before the launch, and the launch follows
Test: NEW `tests/test_dispatch.py` (Scope.test_the_daemon_unit_is_started_before_a_hands_off_launch)

#### Scenario: the unit does not start
- **WHEN** starting `aimost-claude-daemon.service` fails
- **THEN** the role is still resumed and the dispatcher's log carries one line naming the unit
Test: NEW `tests/test_dispatch.py` (Scope.test_a_failed_daemon_unit_does_not_stop_the_wake)

#### Scenario: the unit carries the owner's cap
- **WHEN** `aimost setup` runs with `AIMOST_BG_MEM=32G`
- **THEN** the installed `aimost-claude-daemon.service` carries `MemoryMax=32G` and `MemorySwapMax=0`; without the variable it carries `MemoryMax=48G`
Test: NEW `tests/test_setup.py` (Units.test_the_daemon_unit_carries_the_cap)

#### Scenario: the session is the process
- **WHEN** a role of a fire-and-forget *adapter* is launched, or a `cmd` entry runs
- **THEN** the transient unit or scope carries `MemoryMax=4G` and `MemorySwapMax=0` (or `AIMOST_WAKE_MEM`)
Test: `tests/test_dispatch.py` (Scope.test_a_session_that_is_the_process_keeps_its_cap)
