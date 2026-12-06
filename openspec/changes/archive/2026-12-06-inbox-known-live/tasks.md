# Tasks — inbox-known-live

## 1. The field, red first

- [ ] Tests first (`tests/test_inbox.py` InboxKnown): an adapter whose `live` answers `idle` gives `live` `idle`; an adapter without `live`, one that raises and one that times out give none; the exit code does not change with `live`; the text form names the state.
- [ ] `dispatch.known` asks the adapter's `live` bounded like `find`; `cli_inbox` prints it.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k Known -v` — the check must catch: a `live` that is not the adapter's answer, an exit code that depends on `live`, and a file written by the command.

## 2. The gates

- [ ] Full suite and the spec gates green; the change applied to `delivery` and archived.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests`.
