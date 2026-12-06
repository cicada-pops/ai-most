# A machine-readable answer whether the bridge knows a role and can wake it: `inbox-known`

## Why

A tool that hands work to roles — a plan of steps carried out by several sessions — must check before anyone agrees to the plan that every role in it exists for the bridge and will be woken when its step comes.
Today the answer is spread over the inbox directory, the wake registry and the adapter, and a tool would have to read the bridge's files to put it together.
Whether a closed role is brought back is the owner's decision (`relaunch` in the wake registry), and a tool must not get around it; it can only tell the owner before the plan starts which role would not be woken.

## What changes

- A read-only command `aimost inbox known <role>...
  [--json]`: for each role, whether it has an inbox, whether it is in the wake registry and with which `relaunch` and adapter, and whether the adapter finds a session to resume.
- The exit code is 0 when every named role is known and a closed session of it would be resumed, 1 when one is not, 2 for a usage error, so a caller needs no parsing for the plain answer.
- The text form names, for every role that would not be woken, the reason and the owner's command that changes it (`aimost wake add <role> --relaunch on`, or how to start the role once so it has a session).
- The command writes nothing and launches nothing.

## Impact

- Affected spec: `delivery` (ADDED: one requirement).
- Affected code: `src/aimost/cli_inbox.py` (the subcommand), a function next to the dispatcher's registry and adapter reading that both the command and a check can call; tests in `tests/test_inbox.py`.
- Out of scope: waking a role because a plan asks for it — a closed role is resumed only as its `relaunch` allows.
