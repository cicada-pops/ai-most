# Sessions on one machine reach each other in `cli` mode

## Why

A `cli` session is never woken, so a message a worker session puts into its inbox waits until the owner types `/inbox` — on 03.12 a worker's request sat 44 minutes.
Sessions on one PC are the cheapest and most trusted path of the whole bridge, and `cli` cut them off along with the chat.

## What changes

- In `cli` mode the dispatcher wakes the session for an unread **local peer event**: kind `message` (or none), no `via` field (the chat bridge stamps `via`), not held.
  The wake is the normal one — a live idle session gets "N new in inbox — /inbox", with N counting only the peer events.
- It never starts anything: a closed `cli` session is left alone, no launch, no resume, no direct message to the owner; one log line an hour.
- Chat events, answers and other kinds in `cli` wake nobody, as today; the hook (no delivery on PostToolUse, no block on Stop, "📬 N new in inbox — /inbox") is unchanged.
- The decision log: `wake-sent` shows the wake; `wake-skipped` gets `cli-no-live` (peer events, no live session); `mode-cli` stays for the case with no peer event.

## Out of scope

Waking a closed `cli` session; waking a `cli` session for chat events.

## Impact

- Affected spec: `delivery` (MODIFIED: "Session mode — chat or cli").
- Affected code: `src/aimost/dispatch.py`, `src/aimost/trace_story.py`, `docs/trace.md`, `tests/test_dispatch.py`.
