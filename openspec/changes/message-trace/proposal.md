# A decision log for message transfer, a command that tells a message's story, and a read-only viewer

## Why

A [bridge](../../../docs/glossary.md#bridge) takes many small decisions about one chat post: whether it has an addressee, whether the role muted the thread, whether a loop guard or the working hours hold it, whether the dispatcher wakes the session, and whether the session ever read it.
None of them leaves a record that names the post and the reason.
The [owner](../../../docs/glossary.md#owner) finds the cause by hand: a task sat unread for hours because the role's inbox mode was `cli`, and the only trace was an hourly line in `dispatch.log` that names neither the post nor the role's unread events, found by reading the inbox files one by one.
Today the answer to "why was this not woken" is spread over the bridge's stderr, `dispatch.log`, the `.woke` and `.verify` files and the inbox directory, and several of those lines are rate-limited or carry no post id.

## What changes

- The bridge, the dispatcher and the inbox write a structured [decision log](../../../docs/glossary.md#decision-log): one JSON line per decision, each with a reason code, the role, the post id and thread id where there are any, and the inbox line number.
  It records delivered posts, posts not delivered (no addressee, a muted thread, an edge pause, the loop guard, a peer post held back in an owner's turn), held posts and their release at the opening of the working hours, the inbox event written, every wake decision (sent, with the adapter's result; or not sent, with the reason — including "mode `cli`"), the wake verdict, and the moment a session read the events.
- The log is one bounded file set under the state directory, rotated by size; it holds no message body beyond a short preview, and secrets and email addresses are redacted before anything is written.
- A decision log failure of any kind — a full disk, a bad permission, a bug — never stops, delays or alters a delivery or a wake.
- A new command `aimost trace <role|post-id|thread-id> [--since …]` prints the story of one message across all roles it touched, or the recent decisions of one role, and ends with one line that answers "why was it not woken / not delivered".
- A second step of the same change: `aimost web`, a read-only viewer served from the standard library on the loopback address only — a table of roles (mode, unread count, last event, last wake, live or not), a filterable timeline of decisions and events, and the tail of the bridge services' logs — with no write action, and with redaction and escaping on everything it shows.
- No existing behavior changes: no post is delivered, held or woken differently; the two `delivery` requirements that mention the wake verdict and the session mode gain one sentence each about their record.

## Impact

- Affected specs: `delivery` (the decision log, its reason codes, its failure-proofing, size bound and redaction added; "Session mode — chat or cli" and "The wake log records reading, not launching" modified), `status` (`aimost trace` and `aimost web` added).
- Affected code (the implementation changes, after the spec merges): a new `src/aimost/trace.py` (record, redact, rotate, read), `src/aimost/cli_trace.py`, `src/aimost/cli_web.py` and `src/aimost/web.py`; one-line writers in `src/aimost/link.py`, `src/aimost/dispatch.py`, `src/aimost/inbox.py` and `src/aimost/hooks.py`; a read-only way to ask `inbox.mode_of` for the mode.
- Affected tests: `tests/test_trace.py`, `tests/test_trace_cli.py`, `tests/test_web.py`, `tests/test_link.py`, `tests/test_dispatch.py`, `tests/test_inbox.py`, `tests/test_hooks.py`.
- Affected docs: `docs/glossary.md` (the term `decision log`).
- Depends on nothing unmerged; it uses the wake registry and the [adapters](../../../docs/glossary.md#adapter) as they are on `main`.
- The viewer is a second task group: the log and the command ship and are useful without it.
- Out of scope: the [edge](../../../docs/glossary.md#edge)'s own logs, any record kept on another host, a viewer reachable from another machine, a write action of any kind in the viewer, and bodies of messages beyond the short preview.
