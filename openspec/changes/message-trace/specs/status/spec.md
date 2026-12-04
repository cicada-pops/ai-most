## ADDED Requirements

### Requirement: `aimost trace` tells the story of a message or of a role
`aimost trace <role|post-id|thread-id> [--since <when>]` SHALL print, from the [decision log](../../../../../docs/glossary.md#decision-log) and the role's inbox files, either the story of one post or thread across every role it reached — in time order, one line per decision, each with its reason code — or the recent decisions of one role preceded by the role's present state (mode and its source, unread count, last event, last wake).
The last line SHALL be one sentence that answers "why was it not woken / not delivered" from the newest fact: `delivered and read`, `read` where only the cursor proves it, `held until the hours open`, `not delivered: <reason>`, `not woken: <reason>`, `woken at <time>, not read`, `woken at <time>, waiting for the check` (the check has not run yet), `waiting for the next dispatcher pass`, or `unread; the log has no wake or skip record for it (it may predate the log)` (an older unread event the log says nothing about); a reason of `mode-cli` SHALL name the mode's source and the command that changes it (`aimost inbox mode <role> chat`).
An argument that is both a role name and an id present in the log MUST be refused as ambiguous until `--as role|id` is given.
The command MUST NOT write anything, MUST show no message body beyond the recorded preview, and exits 0 when it found something, 1 when it found nothing (saying whether the log is off, empty or has no such id), 2 on a usage error.

#### Scenario: a post sat unread because the role is in cli mode
- **WHEN** the owner runs `aimost trace <post-id>` for a post that reached a `cli` role
- **THEN** the story lists `routed`, `event-written` and `wake-skipped` with `mode-cli`, and the last line says the role was not woken because its mode is `cli`, since when, and how to change it
Test: `tests/test_trace_cli.py` (Story.test_cli_role_one_line_why)

#### Scenario: a post that reached nobody
- **WHEN** the post is in a thread of a channel no role owns, or mentions a name nobody has
- **THEN** the last line says `not delivered` with the reason code of the record, and no wake is mentioned
Test: `tests/test_trace_cli.py` (Story.test_not_delivered_names_the_code)

#### Scenario: the recent decisions of a role
- **WHEN** the owner runs `aimost trace alice --since 2h`
- **THEN** the role's mode, unread count, last event and last wake come first, then every decision of the last two hours that concerned the role
Test: `tests/test_trace_cli.py` (RoleView)

#### Scenario: a post read before the log existed
- **WHEN** the post's event has a line number at or below the role's cursor and no record names it
- **THEN** the last line says `read (the cursor is past it, no record)`
Test: `tests/test_trace_cli.py` (Story.test_read_without_a_record)

### Requirement: `aimost web` is a read-only viewer on the loopback address
`aimost web` SHALL serve a read-only viewer built on the standard library alone, bound to a loopback address only — 127.0.0.1 by default, a non-loopback `--bind` refused with exit 2 — answering `GET` and `HEAD` and nothing else, and refusing a request whose `Host` header is not the bound loopback name and port.
The viewer MUST NOT write to the state directory, the connection files or the chat, MUST NOT run a command taken from a request, and MUST NOT send a cross-origin header; its pages SHALL carry no script and load no remote resource.

#### Scenario: another address
- **WHEN** the owner starts `aimost web --bind 0.0.0.0`
- **THEN** it refuses with exit 2 and serves nothing
Test: `tests/test_web.py` (Bind)

#### Scenario: a rebound name
- **WHEN** a request reaches the loopback port with `Host: evil.example`
- **THEN** the answer is 403 with no page
Test: `tests/test_web.py` (Host)

#### Scenario: a write verb
- **WHEN** a client sends `POST`, `PUT` or `DELETE`
- **THEN** the answer is 405, and the state directory is unchanged
Test: `tests/test_web.py` (Methods)

### Requirement: The viewer shows roles, decisions and the services' logs
The viewer SHALL have a roles page — one row per role with its mode and the mode's source, unread count, last event, last wake with how it ended (`waiting for the check` until the check has run) and whether the session is live (`unknown` when the liveness query does not answer) — a timeline page of the decision log with filters by role, reason code, post id, thread id, time and a word, a story page that shows what `aimost trace` shows for one id, and a logs page with the tail of the bridge's service logs: the journal of the two core units, by fixed unit names, and the dispatcher's own log file.
Every value on a page SHALL be redacted as the decision log is and escaped as text, whatever its source; a page view MUST NOT create or touch any file of the state directory.

#### Scenario: the roles table
- **WHEN** the owner opens the roles page, and one role is in `cli` mode with three unread events
- **THEN** its row shows `cli`, the label's source, `3`, the time of its last event and of its last wake, and the live column
Test: `tests/test_web.py` (Roles)

#### Scenario: a hostile preview
- **WHEN** a recorded preview holds `<script>` and an email address
- **THEN** the page shows the text escaped and the address redacted
Test: `tests/test_web.py` (Escaping)

#### Scenario: the logs page without a journal
- **WHEN** the machine has no `journalctl`
- **THEN** the logs page shows the dispatcher's log file and says the journal is not available
Test: `tests/test_web.py` (Logs)

#### Scenario: a page view changes nothing
- **WHEN** every page is opened once
- **THEN** no file in the state directory is created, written or touched
Test: `tests/test_web.py` (NoWrites)
