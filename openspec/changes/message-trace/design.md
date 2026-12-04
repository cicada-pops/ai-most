# Design: a decision log for message transfer

## Decisions

### D1. One decision, one record, in one log

Today a decision is a stderr line of the bridge, a line of `dispatch.log`, a state file (`.woke`, `.verify`, `.cli-log`) or nothing; none of them names the post and the reason together, and a rate-limited line ("cli, N in the inbox — not waking", at most hourly) is silent for the rest of the hour.
A structured record per decision answers "what happened to this post" by reading one place, and a machine reader (`aimost trace`, the viewer) needs no parser per log format.
The existing log lines stay as they are: they are the operator's live view, the decision log is the story afterwards.

Chosen: a new append-only JSON-lines log, written by the process that takes the decision.
Four kinds of process decide, so four kinds write: the bridge (the link) for routing, the inbox for the event and the read, the dispatcher for the wake, the delivery hook for the peer hold-back.

### D2. Where the writer sits — at the decision, not in a log wrapper

A record is written where the code already knows the reason: `Link.on_post` after `relevant`, `edge_paused` and `loop_guard`; `Inbox.put` and `Inbox.unread(ack=True)`; `dispatch._one` at each `return` that skips a wake and at each launch; `dispatch.verify`.
Wrapping the existing `log()` functions would store sentences and force the reader to parse them back.
Each call is one line passing plain values, and the call sits where nothing that follows depends on it, so a reader of the code sees the delivery path unchanged.

`Inbox.put` is the one place that knows the inbox line number (the count of lines it just wrote, under its lock), and it is the writer for every source of events — the bridge, `aimost inbox put`, a plugin.
So the link's `routed` record carries the post and the reason, the inbox's `event-written` record carries the post, the role and the line, and the story joins them by post id and role.

### D3. The record

One JSON object per line, UTF-8, keys in this order, absent keys omitted:

| Field | Meaning |
| ---- | ---- |
| `v` | schema version, `1` |
| `at` | local time with offset, seconds, as the inbox writes `at` |
| `src` | the writer: `link`, `inbox`, `dispatch`, `hook` |
| `code` | the reason code (below) |
| `role` | the role the decision concerns |
| `conn` | the connection's name |
| `post` | chat post id |
| `thread` | thread root id (the post's own id for a top-level post, as the inbox event has it) |
| `channel` | channel name, or `dm` |
| `from` | sender's login |
| `sender` | sender role: `owner`, `peer`, `person` |
| `line` | inbox line number of the event (1-based, the number `aimost inbox show` takes) |
| `lines` | `[first, last]` — the unread range a wake or a read concerns |
| `why` | one sentence in words, the reason as the owner reads it |
| `preview` | at most 80 characters of the post, redacted; on `routed`, `not-routed` and `event-written` only |
| `data` | a flat object of small values the code needs: `kind`, `adapter`, `result`, `seconds`, `mode`, `source`, `rule` |

The reason codes, by writer.

Link:

- `routed` — the post reached a role's inbox; `data.rule` is the word `relevant` returned (`dm`, `mention`, `thread`, `channel`, `representative`, `thread (follow)`, `peer`, `relay`), `data.to` the role when a thread route sent it elsewhere.
- `not-routed` — the post named a reachable role or stood where an agent was expected, and did not arrive; `data.rule` is one of:
  - `no-rule` — no routing rule matched for this role,
  - `muted` — the thread is in the role's `.mute` list,
  - `edge-paused` — the edge's pause mark on the thread,
  - `loop-guard` — more than six agent posts in a row,
  - `unknown-addressee` — the post mentions a name that is not in the chat (the case that gets ⚠️).
- `excluded-role` — written once per bridge start per role that has a token and is named in `EXCLUDE`: its posts are never read by this bridge.

Inbox:

- `event-written` — `line`, and `data.held` when the event was put outside the working hours.
- `released` — held events passed to the session at the opening of the hours (`lines`).
- `read` — `lines`, `data.reader` (`hook`, `cli`, `service`); written after the cursor moved.

Dispatcher:

- `wake-sent` — `data.kind` (`message`, `resume`, `launch`, `cmd`), `data.adapter`, `data.result` (`ok`, `failed`, `timeout`); `lines` is the unread range at the time.
- `wake-skipped` — `data.reason`, one of `mode-cli` (with `data.source`: the label and its time, or `default`), `busy`, `waiting` (a permission prompt), `served` (a service reads the inbox), `relaunch-off`, `relaunch-warn`, `nobody` (no session behind the name, the owner was told), `adapter-error`, `silent` (the liveness query did not answer), `unknown-fields` (a registry entry the bridge cannot read).
- `wake-verdict` — `data.result` `read` or `not-read`, `data.seconds`, `data.kind`.

Hook:

- `peer-deferred` — a peer's post kept out of an owner's turn ("N more from peers"); `lines`, once per batch.

Codes not recorded on purpose: the dispatcher's two-minute wake floor (every five-second pass would write one), a post by the bot itself, a system, webhook or progress post, a bot's post that does not mention the role, and a person's talk that no agent was expected to get (the rule of "Not delivered only where an agent was expected").
Without that rule the log would hold every post of every channel the bots sit in, and bury the few that matter.

### D4. What `not-routed` needs from the link

`relevant` returns a word or `None`; it does not say why `None`.
The writer needs the reason for the three cases the code can tell apart cheaply: the thread is in `subs["mute"]` (checked first in `relevant`), no rule matched, and the post mentions a name nobody has (`warn_unrouted` already computes `stray`).
A mute is recorded where `relevant` returns on it; the pause and the guard where `edge_paused` and `loop_guard` return `True`.
`no-rule` is recorded only when the post passes the "agent expected" filter of D3, so people's talk stays silent; the filter reuses `expects_agent` and the mention check the code already makes, and adds no API call.
A post that mentions several roles gets one record per role it concerned, the same post id on each.

### D5. File, size bound, rotation

Under `paths.state_dir()`, in a new `trace/` directory (`$AIMOST_TRACE_DIR` overrides, as every location does), mode 0700 through `paths.private_dir`: `decisions.jsonl`, and the rotated `decisions.jsonl.1` and `decisions.jsonl.2`; files mode 0600. The cap is 2 MiB for the current file (`AIMOST_TRACE_MAX_BYTES`), so the whole log is at most about 6 MiB; at about 300 bytes a record that is some twenty thousand records, days of a busy bridge.

One log for all roles, not a file per role: a post that touches two roles and a decision with no role (the post that reached nobody) belong to no single role file, and `aimost trace <post-id>` would have to read them all anyway.
The cost is that a chatty role pushes a quiet role's old records out first; Q2 asks whether that is acceptable.

Rotation happens at write time, with no timer: a writer that sees the current file at or above the cap tries `flock(LOCK_EX | LOCK_NB)` on `trace/.lock`; on success it renames `.1` to `.2` (replacing it) and the current file to `.1`, and releases; on failure another process is rotating, and it appends and goes on.
A writer that held the old file open still writes into what is now `.1`, which is the right file for a record made a moment before; no writer keeps a descriptor between records, so this window is one `open` wide.

### D6. Many processes, one file, no lock on the hot path

The bridge, the dispatcher and each session's hook are separate processes.
A write is `os.open(path, O_WRONLY | O_APPEND | O_CREAT | O_NOFOLLOW, 0o600)`, one `os.write` of the whole line, `os.close`.
On a local file system an `O_APPEND` write of one buffer is placed at the end atomically, so concurrent writers never interleave bytes within a line as long as each line is written in one call; a record is capped at 4000 bytes (below the 4096 of `PIPE_BUF`, a conservative size that also holds on file systems that split larger writes) by cutting `preview` and `why` first.
No lock is taken to append: a lock would let a stuck process stall every other writer, which D7 forbids.
A network file system, where `O_APPEND` is not atomic, is the owner's own choice of state directory; the reader's rule below survives the damage.

The reader skips every line that does not parse as a JSON object with `v` and `code`; a torn line costs one record.
The test of D6 is three processes writing a thousand records each.

### D7. A logging failure never stops a delivery

The writer is `trace.record(code, **fields)` and nothing else; it wraps everything — building the record, redaction, the directory, the open, the write, the rotation — in one `except Exception` that returns.
It does no network call, starts no thread and no subprocess, and takes no lock it would wait for.
A failure is not lost silently: the first failure in an hour prints one line on the process's error stream (the bridge's service log, the dispatcher's), as the existing `log()` helpers do, naming the exception and the path.
A call site passes plain values and never the result of a call that could itself raise, so a bug in a field's computation cannot reach the delivery either; where a field needs one (the label's time for `mode-cli`), the call site wraps that and passes `None`.

The writer is on by default, off with `AIMOST_TRACE=0`; off makes `record` return at once.
Why on: the log answers questions about the past, and a log switched on after the symptom has no past; the cost is a small append per decision and a few MiB (Q1 asks the owners).

### D8. Redaction and what is stored

Records are about transport, not content.
The only text of a message is `preview`, at most 80 characters, taken from the post after whitespace is collapsed and after redaction; `AIMOST_TRACE_PREVIEW=0` drops it.
`why`, `data` and every other string pass the same redactor, since a reason can quote a value (a registry line, a bad `HOURS` text).
No record carries a launch argv, a wake prompt, an environment or a transcript path: a wake record has the kind, the adapter's name and the result, and an adapter's error text is cut to 200 characters and redacted.

The redactor replaces, with a marker:

- email addresses — `<email>`;
- URLs with credentials (`scheme://user:pass@host`) — the credentials part;
- the words of well-known token shapes (a `Bearer` word, `ghp_`, `glpat-`, `xox?-`, `sk-`, `AKIA…`, a JWT of three dot-separated base64 parts);
- `key=value` and `key: value` pairs whose key contains `token`, `secret`, `password`, `passwd`, `api_key`, `apikey`, `authorization` — the value;
- PEM blocks — the whole block;
- every value the bridge itself holds as a secret — the role tokens and the connection's secrets, loaded once per process, at least 8 characters — wherever they appear;
- any other run of 32 or more characters of `[A-Za-z0-9+/_-]` with both a digit and a letter, as a probable key (a post id is 26 characters and stays readable).

It is a net, not a proof: it is applied at write time and again at display time (`aimost trace`, the viewer), so a record written by an older redactor is cleaned by a newer reader.
The sender's login and the channel name are stored as chat gives them; the log is mode 0600 in the owner's own state directory, like the inbox it describes, and holds no more than the inbox already does.

### D9. `aimost trace`

The argument is a role, a post id or a thread id.
Ids have the shape `[a-z0-9]{26}` (the inbox's `THREAD_RE` allows 20–32); a role name matches `[A-Za-z0-9._-]{1,80}`, and a 26-character lowercase role name is possible.
Resolution: a role if the argument names a role with an inbox file and no record carries it as an id; an id if records carry it as `post` or `thread` and no inbox file bears the name; both — refused with exit 2, naming `--as role|id`.
Nothing found is exit 1 with the reason: "the log is off", "the log has no record in the last 24 h", "no record names this id".

A post's story reads the records with that `post` or `thread`, then the events: the inbox lines the `event-written` records name, the `wake-*` records of the same role whose `lines` cover those lines, the `read` records whose range covers them, and the role's cursor.
The cursor is the fallback for the case the log cannot know — the log was off, or a reader moved the cursor without the writer (an older version): a line at or below the cursor with no `read` record is shown as read, flagged `(from the cursor)`.
`read` is a record written at the one place the cursor moves, `Inbox.unread(ack=True)`, and not derived from a comparison of files (Q3).

The closing line is chosen from the newest fact, in this order: a `read` or a cursor past the line — "read"; a `held` with no `released` — "held until the hours open"; no `routed` and a `not-routed` — "not delivered: <reason>"; a `routed` and an `event-written` and the newest `wake-skipped` — "not woken: <reason in words>"; a `wake-sent` with a `wake-verdict` `not-read` — "woken at <time>, not read"; a `wake-sent` with no verdict yet or none at all — "woken at <time>, waiting for the check"; an event younger than one dispatcher pass — "waiting for the next dispatcher pass"; otherwise "unread; the log has no wake or skip record for it (it may predate the log)".
`mode-cli` is the case the ask was written for, so its sentence is the fullest: the role's mode, the source ("label set 03.12 14:02" or "default: no wake-list line, no own bot"), what that means ("the inbox does not wake it; events wait for `/inbox`"), and the command (`aimost inbox mode <role> chat`).

`--since` is `<N>m`, `<N>h`, `<N>d`, `HH:MM` (today) or `YYYY-MM-DD`; for a role the default is 24 h, for an id the whole log.
`--conn <name>` narrows to one connection, `--limit <N>` keeps the newest N lines (default 200), `--json` prints the matching records unchanged, one per line.
The command only reads: it opens no inbox for writing and does not call `Inbox` (whose constructor creates the directory); the present state comes from the files.

An example run — a person mentioned the bot of `alice`, whose session was started by hand and labelled `cli`:

```
$ aimost trace 7ge1w4xk9fnqijc8mzd5ro3tya
post 7ge1w4xk9fnqijc8mzd5ro3tya  thread 7ge1w4xk9fnqijc8mzd5ro3tya  in #planning  from bob (person)
  "alice, can you look at the nightly build when you have a minute"
03.12 14:20:11  link      routed         alice   mention
03.12 14:20:11  inbox     event-written  alice   line 41
03.12 14:20:16  dispatch  wake-skipped   alice   mode-cli: label set 03.12 09:02, lines 41-41
03.12 15:20:16  dispatch  (no change)    alice   still unread: 1 event
now: alice has 1 unread event (line 41), mode cli (label since 03.12 09:02), last wake none

=> not woken: alice's mode is cli (label since 03.12 09:02) — the inbox does not wake it, events wait for /inbox. Change it: aimost inbox mode alice chat
```

The `(no change)` row is not a record: it is the trace's own note that the same decision still holds and what the inbox says now, printed when the newest fact is older than the present state.
A role's view starts with the present state and then lists decisions:

```
$ aimost trace alice --since 2h
alice  mode cli (label since 03.12 09:02)  unread 1  last event 14:20  last wake none
14:20:11  link      routed         post 7ge1w4…  from bob  mention
14:20:11  inbox     event-written  post 7ge1w4…  line 41
14:20:16  dispatch  wake-skipped   mode-cli      lines 41-41
=> not woken since 14:20: mode cli (label since 03.12 09:02) — aimost inbox mode alice chat
```

### D10. The viewer, `aimost web`

A second step, in the same change, because the log is its data and its first reader is the command; it can be dropped or postponed without touching the first step.

Python's `http.server.ThreadingHTTPServer`, Python 3.8, no third-party code, in `src/aimost/web.py`; the command module `cli_web.py` parses `--port` (default 8731) and `--bind`.
It binds a loopback address only (`127.0.0.0/8` or `::1`); a `--bind` outside that is refused at parse time, so no flag turns the viewer into a network service.
It answers `GET` and `HEAD`; every other method is 405. It checks the `Host` header against the bound name and port (`127.0.0.1:<port>`, `localhost:<port>`, `[::1]:<port>`) and answers 403 otherwise: a page the owner has open in a browser can make the browser call `localhost`, and without the check a rebound DNS name would let that page read the viewer's answers.
It sends no `Access-Control-*` header, so the browser's same-origin rule keeps other pages out, and sets `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'`.

Pages (server-rendered HTML, one stylesheet inline, no script; a `<meta http-equiv="refresh">` of 10 s where a live view helps):

- `/` — the roles table: role; mode and its source; unread count; last event time; last wake time and how it ended (the `.woke`, `.verify` files and the last `wake-verdict`); live (`yes`, `no`, `unknown`).
  The rows come from the inbox directory's `*.jsonl` files; mode through a read-only form of `inbox.mode_of` that does not write its bot cache and does not ask the chat server (cache or "unknown source"); live from the dispatcher's own liveness query, cached 15 s, and `unknown` when it does not answer in 5 s.
- `/events` — the decision timeline, newest first, with a filter form (GET parameters `role`, `code`, `post`, `thread`, `since`, `q`), 200 rows a page.
- `/story/<id>` — what `aimost trace` prints for the id, with the same closing line, from the same code (`trace.story`), so that the two never disagree.
- `/logs` — the tail (200 lines) of the bridge's service logs: `journalctl --user -u <unit> -n 200 --no-pager -o short-iso` for each of `aimost-link.service` and `aimost-dispatch.service` (the names are the constants `install.CORE_UNITS`, never a request value), with a 5 s timeout, and the last 64 KiB of `dispatch.log`; without `journalctl` the page says so and shows the file.

Read-only means three things: the viewer creates, writes and touches no file of the state directory; it opens no connection to the chat server; it runs no command from a request.
Everything shown passes the redactor again and `html.escape`; posts are written by strangers, and a preview is text to display, never markup.

There is no authentication: the interface is the loopback address of the owner's machine, and the data is what the owner's own files already hold.
That is the weakest point of the design on a machine other users log in to: any local user can reach `127.0.0.1:8731`.
Q4 asks whether a start-up token is wanted.

### D11. What is not changed

No delivery, wake, hold or read behaves differently; the decision log only adds appends.
The existing stderr and `dispatch.log` lines keep their words (people grep them).
The edge's own logs stay on its host: the edge is a separate process on another machine, and a bridge reading them would need a second channel, so the first version is the owner's machine only.
The inbox files, the cursor and the registry are read, never written, by the command and the viewer.

## Open questions for the owners

- Q1. Is the log on by default (`AIMOST_TRACE=0` turns it off), as D7 proposes, or off until `aimost setup` or a flag turns it on?
- Q2. Retention: three files of 2 MiB by size only, as D5, or also a maximum age (`AIMOST_TRACE_DAYS`) applied at rotation?
  And is one log for all roles acceptable, with a chatty role evicting a quiet role's old records, or does each role need its own bound?
- Q3. The `read` record is written where the cursor moves (`Inbox.unread(ack=True)`), with the cursor as the fallback when no record exists.
  Is that enough, or should the trace also compare cursors on a timer — which would catch a reader that bypasses `Inbox.unread` (an old bridge version, a hand edit) at the cost of another process writing records?
- Q4. Does the viewer need a start-up token even on loopback (printed at start, required as a query parameter and kept in a cookie), given other local users on a shared machine, or is the loopback bind with the `Host` check enough?
- Q5. Does the dispatcher write its records itself, as designed, or only through the inbox (the dispatcher asks `Inbox` to record, so the inbox is the single writer)?
  The first is simpler and keeps the inbox free of wake knowledge; the second makes one writer to test.
- Q6. `preview` is on by default at 80 characters.
  Is a text of a message in a log file acceptable by default, or should the default be no preview and the owner turns it on while debugging?
- Q7. Should `no-rule` be recorded for every post that mentions a role and finds no rule, or only for the posts an owner or a peer wrote?
  The wider rule explains more and costs more lines.
- Q8. The default port 8731 and the name `aimost web`: do they collide with anything the owners run?
