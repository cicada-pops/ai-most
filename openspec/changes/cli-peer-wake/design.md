# Design: waking a `cli` session for a peer

## Decisions

### D1. A peer event is told by the absence of `via`

`aimost inbox put` and `post` from another session write no `via`; the bridge writes `via=<connection>` on every chat event, and GitLab, answers and the like carry other kinds.
So "kind `message` or none, no `via`, not held" needs no new field and no change to writers.
The count comes from the inbox's own visible-events view, so held events and the working hours behave as for `chat`.

### D2. The wake path is the chat one, narrowed

The same floor (`AIMOST_WAKE_MIN_S`), the same "only for lines newer than the last wake" rule (a peer line after the last wake), the same busy rule (a turn that ended or a silent transcript counts as idle), the same `waiting` skip, the same courier.
The busy resolution moved into one helper shared by both paths.
What `cli` removes is everything that starts a session: no `cmd`, no adapter, no resume, no orphan direct message.
A closed session is the normal state of a hand-started one, so it is a log line (once an hour, in the `cli-log` file) and a `cli-no-live` skip.

### D3. Known neighbour, not fixed here

A message addressed to a role name that differs from the live session's name reaches no one ("nobody"); it is a naming defect of the sender's address, listed in `docs/backlog.md`.
