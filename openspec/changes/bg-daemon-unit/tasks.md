# Tasks — the harness daemon in a unit of its own

## 1. Red tests first
- [ ] `tests/test_dispatch.py`: `Scope.test_the_daemon_unit_is_started_before_a_hands_off_launch`, `Scope.test_a_failed_daemon_unit_does_not_stop_the_wake`.
- [ ] `tests/test_setup.py`: `Units.test_the_daemon_unit_carries_the_cap`.
- [ ] `tests/test_dispatch.py`: `BgMem.test_a_new_size_applies_without_a_restart`, `BgMem.test_off_and_a_bad_value`.
- Verify: the new tests fail on main.

## 2. Code
- [ ] `src/aimost/data/systemd/aimost-claude-daemon.service`; `install.values()` gains `CLAUDE` and `BG_MEM`.
- [ ] `src/aimost/adapters/claude.py`: `DAEMON_UNIT = "aimost-claude-daemon.service"`.
- [ ] `src/aimost/dispatch.py`: start the unit before a hands-off launch (D3).
- [ ] `aimost setup --check`: where the running daemon lives (D4).
- [ ] `aimost wake bg-mem [<size>|off]` (D1a): the file, the unit, the live `set-property`.
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green; on the author's machine `claude --bg` after the move runs in `aimost-claude-daemon.service` (`cat /proc/<pid>/cgroup`).

## 3. Documents
- [ ] `docs/adapters.md`: `DAEMON_UNIT` in the adapter table; the launch of the `claude` adapter names the unit.
- [ ] `docs/adapters.md`: the setting `bg-mem` (`AIMOST_BG_MEM`, `<config>/bg-mem`, `aimost wake bg-mem`) next to `AIMOST_WAKE_MEM`.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary` — green.
