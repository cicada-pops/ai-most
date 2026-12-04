## ADDED Requirements

### Requirement: Every delivery decision leaves one record in the decision log
The [bridge](../../../../../docs/glossary.md#bridge) SHALL write one record of the [decision log](../../../../../docs/glossary.md#decision-log) for every decision it, the inbox, the dispatcher or a delivery hook takes about a post, naming the decision by a reason code, the role, the connection, the post id and thread id where the decision concerns a post, and the inbox line number where an event exists.
The codes are: `routed` (a post reached a role's inbox, with the rule that matched), `not-routed` (with `no-rule`, `muted`, `edge-paused`, `loop-guard` or `unknown-addressee` as the reason), `excluded-role` (once per bridge start for a role the connection's `EXCLUDE` names), `event-written` (with the line number and whether the event is held), `held` and `released` (working hours), `peer-deferred` (a peer's post not handed over in an owner's turn), `wake-sent` (the kind, the adapter and the result — `ok`, `failed` or `timeout`), `wake-skipped` (with `mode-cli`, `busy`, `waiting`, `served`, `relaunch-off`, `relaunch-warn`, `nobody`, `adapter-error`, `silent` or `unknown-fields` as the reason), `wake-verdict` (`read` or `not-read` with the seconds) and `read` (the line range an acknowledgement moved the cursor over, and who read).
A post that nobody could have expected to reach a role — talk between people, a bot's post that does not mention the role — SHALL leave no record.
A skipped wake SHALL be recorded once per role and batch of unread events, not once per dispatcher pass.
A record SHALL carry a schema version, a time and a one-line reason in words, and MUST NOT carry the text of a message beyond a preview of at most 80 characters taken after redaction.

#### Scenario: a post to a role whose mode is cli
- **WHEN** a person mentions the role's bot, and the role's mode is `cli`
- **THEN** the log has a `routed` record with the post id and `mention`, an `event-written` record with the inbox line, and a `wake-skipped` record with `mode-cli` naming the mode's source
- **AND** no `wake-sent` record exists for that line
Test: `tests/test_link.py` (Trace.test_routed_to_a_cli_role), `tests/test_dispatch.py` (Trace.test_cli_role_is_skipped_once_per_batch)

#### Scenario: a post nobody was meant to get
- **WHEN** two people talk in a thread of a channel no role owns, and one post mentions a name that is not in the chat
- **THEN** the talk leaves no record, and the mistyped name leaves a `not-routed` record with `unknown-addressee`
Test: `tests/test_link.py` (Trace.test_people_talk_leaves_nothing, Trace.test_unrouted_owner_post_no_rule_and_unknown_addressee)

#### Scenario: a thread guarded against a loop
- **WHEN** the loop guard stops the seventh agent post in a row of a thread
- **THEN** a `not-routed` record with `loop-guard` names the post and the thread, and a post stopped by the edge's pause mark leaves `edge-paused`
Test: `tests/test_link.py` (Trace.test_loop_guard_and_edge_pause)

#### Scenario: a post held for the working hours, then released
- **WHEN** a colleague's post arrives outside a role's `HOURS`, and the hours open later
- **THEN** a `held` record names the schedule at the time of the post, and a `released` record at the opening, before the `wake-sent` record
Test: `tests/test_inbox.py` (Trace.test_held_and_released), `tests/test_dispatch.py` (Trace.test_wake_after_release)

#### Scenario: the session reads
- **WHEN** a session acknowledges its unread events
- **THEN** one `read` record names the line range and the reader, written after the cursor moved
Test: `tests/test_inbox.py` (Trace.test_read_follows_the_cursor)

### Requirement: The decision log never costs a delivery
Writing a record SHALL be a bounded local append that does no network call and waits for no lock, and a failure of any kind — an unwritable or full directory, a bad value in a field, a bug in the writer — MUST NOT stop, delay or change a delivery, a wake, an acknowledgement or a hook's answer: the writer swallows it, and names the first failure of an hour on its process's error stream.
The log SHALL be on unless `AIMOST_TRACE=0`.
A record SHALL be one line of at most 4000 bytes written by one system call, so that the bridge, the dispatcher and the sessions' hooks, which are separate processes, append to one file without losing or splicing a line.
A reader MUST skip a line it cannot parse.

#### Scenario: the trace directory is unwritable
- **WHEN** the directory of the log is read-only while a post is delivered and an unread event is acknowledged
- **THEN** the event is in the inbox, the cursor moves, the wake runs as without a log, and one stderr line names the failure
Test: `tests/test_trace.py` (Writer.test_failure_never_reaches_the_caller), `tests/test_link.py` (Trace.test_delivery_survives_a_dead_log)

#### Scenario: three processes append at once
- **WHEN** three processes write a thousand records each into one log
- **THEN** every record is whole and parses, and none is lost
Test: `tests/test_trace.py` (Concurrent.test_appends_do_not_splice)

### Requirement: The decision log is bounded and private
The log SHALL live under the state directory in `trace/`, a directory of mode 0700 with files of mode 0600, as `decisions.jsonl` and at most two rotated files; a writer that finds the current file at or above the cap (2 MiB by default, `AIMOST_TRACE_MAX_BYTES`) rotates it, the oldest rotated file is dropped, and a writer that cannot take the rotation lock without waiting appends and goes on.
Every string of a record SHALL be redacted before it is written: email addresses, credential-shaped words, `key=value` secrets, URLs carrying credentials, private-key blocks, and any value the bridge itself holds as a token or secret; the preview (`AIMOST_TRACE_PREVIEW`, 80 characters by default, `0` for none) is cut after redaction.
No record SHALL carry a launch command line or a wake prompt.

#### Scenario: a post with a secret in its text
- **WHEN** a post whose text holds an email address and a `token=…` pair is delivered
- **THEN** the records hold the preview with `<email>` and `token=<redacted>`, never the original words
Test: `tests/test_trace.py` (Redact)

#### Scenario: the log reaches its cap
- **WHEN** the current file reaches the cap
- **THEN** it becomes the first rotated file, the next record starts a new one, and the total stays within three files of the cap
Test: `tests/test_trace.py` (Rotation)

## MODIFIED Requirements

### Requirement: Session mode — chat or cli
A session's mode SHALL be `chat` (the inbox wakes it and delivers mid-turn, questions go to chat), `cli` (cut off from the inbox: never woken, events wait for `/inbox` typed by the owner, questions in the terminal), or `auto` — no label.
A wake the dispatcher does not make because the role's mode is `cli` SHALL leave a `wake-skipped` record with `mode-cli` that names where the mode comes from (a label and when it was set, or the default), so that "why was it not woken" has an answer in the decision log. Test: `tests/test_inbox.py` (SessionMode), `tests/test_dispatch.py` (Trace.test_cli_role_is_skipped_once_per_batch)

#### Scenario: a cli role is not woken, and says why
- **WHEN** a role labelled `cli` has an unread event and the dispatcher passes
- **THEN** one `wake-skipped` record with `mode-cli` and the label's time is written, and a repeat pass over the same unread event writes none
Test: `tests/test_dispatch.py` (Trace.test_cli_role_is_skipped_once_per_batch)

### Requirement: The wake log records reading, not launching
The wake log SHALL record whether the inbox cursor moved ("read / NOT read within N s").
The exit code of a wake MUST NOT count as success; the dispatcher MUST NOT retry a failed wake by itself.
When a **message** wake did not land, the log line SHALL name the receiver's inbound-message review (`crossSessionInbound`) as the first suspect and say what clears it (the receiver accepts inbound messages, or runs in the sender's permission mode class): a held inbound message is neither delivered nor refused, and without the hint the operator debugs the transport instead of one setting.
The same verdict SHALL also be a `wake-verdict` record of the decision log, with the wake's kind and the seconds.

#### Scenario: the wake did not land
- **WHEN** a session was woken, and its inbox cursor did not move within the check window
- **THEN** the log says "NOT read within N s", no retry
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the receiver holds the wake for review
- **WHEN** a message wake went to a session whose Claude Code settings hold inbound inter-session messages for a person
- **THEN** the "did not land" line names `crossSessionInbound` and how to clear it; resume and command wakes keep the bare line (there is no inbound message to hold there); no retry
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the verdict is in the decision log too
- **WHEN** a wake lands, or does not, within the check window
- **THEN** a `wake-verdict` record says `read` or `not-read` with the seconds, and the `not-read` record of a message wake names `crossSessionInbound`
Test: `tests/test_dispatch.py` (Trace.test_wake_verdict_is_recorded)
