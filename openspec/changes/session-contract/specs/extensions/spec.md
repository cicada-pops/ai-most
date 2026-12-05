## ADDED Requirements

### Requirement: Other tools reach the bridge through its command line only
A tool that runs beside the bridge — a session plugin, a launcher, a script — SHALL reach it through the `aimost` command and not through its Python modules, and the bridge SHALL NOT import or run such a tool except through an adapter file the owner installed.
The commands such tools may rely on are `aimost inbox put|count|mode|name|unread|follow`, `aimost post` (with `--new-thread`) and `aimost confirm --spec -`, and their exit codes and the first word of their output where a caller reads one (`aimost inbox mode <name>` answers the mode first); a change to any of them is a change of this contract.
A tool MUST treat a missing `aimost` as "no bridge" and fall back, and the bridge MUST work with no such tool installed.

#### Scenario: no plugin
- **WHEN** the bridge runs on a machine with no session plugin
- **THEN** wake, delivery and guards work with the bundled adapters alone
Test: `tests/test_adapters.py` (Bundled)

#### Scenario: the documented subset
- **WHEN** the documented commands are run with their documented arguments against a test inbox
- **THEN** each answers as the contract says: `inbox mode <name>` starts with the mode word, `inbox put` exits 0 and stores the event, `inbox count` prints a number
Test: `tests/test_inbox.py` (CommandLineContract)
