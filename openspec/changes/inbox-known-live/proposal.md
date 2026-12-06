# `aimost inbox known` also says whether a role's session is live now: `inbox-known-live`

## Why

A tool that hands a step to one of several roles wants the one whose session is live, so the step is taken now and no closed session has to be brought back.
`aimost inbox known` says whether a closed session would be resumed, but not whether a session is live at the moment; the tool would have to ask the harness itself.

## What changes

- `aimost inbox known` gains a field `live` per role: the adapter's own answer — `idle`, `busy`, `waiting` or `none` — or none when the adapter has no liveness or did not answer.
- The text form adds the state to each role's line.
- The exit code is unchanged: it still answers only whether a closed session would be resumed.

## Impact

- Affected spec: `delivery` (the requirement "A tool can ask whether the bridge knows a role and would wake it" modified).
- Affected code: `src/aimost/dispatch.py` (`known`), `src/aimost/cli_inbox.py`; tests in `tests/test_inbox.py` (InboxKnown).
