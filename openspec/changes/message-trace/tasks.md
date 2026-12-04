# Tasks — message-trace

## 1. The record, the writer, redaction and rotation (red first)

- [ ] Write the failing tests first: `tests/test_trace.py` (Record, Redact, Rotation, Writer failure, Concurrent writers).
- [ ] Add `src/aimost/trace.py`: `record(code, **fields)` builds one record of schema version 1 (`design.md`, D3), redacts every string field, caps the line at 4000 bytes, and appends it with one `os.write` on a descriptor opened `O_APPEND | O_CREAT` mode 0600 under `paths.trace_dir()` (a new function: `$AIMOST_TRACE_DIR`, else `state_dir()/trace`, mode 0700); it catches every `Exception` and returns, naming the first failure of an hour on stderr.
- [ ] Add the redactor (`design.md`, D6): emails, credential-shaped words, `key=value` secrets, the bridge's own loaded tokens and connection secrets, URLs with credentials, PEM blocks; the preview is whitespace-collapsed and cut at 80 characters after redaction.
- [ ] Rotate by size at write time (`design.md`, D5): `decisions.jsonl` → `.1` → `.2`, under a non-blocking lock; a writer that cannot take the lock writes and goes on.
- [ ] Add the reader: files oldest first, a torn or non-JSON line skipped, filters by role, post id, thread id and time.
- [ ] `AIMOST_TRACE=0` turns the writers into no-ops; `AIMOST_TRACE_MAX_BYTES` and `AIMOST_TRACE_PREVIEW` retune the size and the preview.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_trace -v` — the check must catch: a record carrying a token, an email address or a message body longer than the preview; a writer that raises into its caller on a read-only directory, a full disk or a directory that is a file; two processes appending at once losing or splicing a line; a rotation that drops the newest records or leaves a file above the cap; a reader that stops at a torn line.

## 2. The writers in the bridge, the inbox, the dispatcher and the hooks (red first)

- [ ] Write the failing tests first: `tests/test_link.py` (Trace: one record per decision, every reason code), `tests/test_inbox.py` (Trace: event written with its line, held, read), `tests/test_dispatch.py` (Trace: every wake code, deduplicated per batch), `tests/test_hooks.py` (Trace: a peer post held back).
- [ ] Link: in `on_post`, after `relevant`, `edge_paused` and `loop_guard`, record `routed` with the matched reason word, or the `not-routed` code of the first rule that stopped the post (`design.md`, D4); posts nobody could have expected to be routed (talk between people, a bot's post that does not mention the role) record nothing; the per-start `excluded-role` records; the "unknown addressee" record from `warn_unrouted`.
- [ ] Inbox: `Inbox.put` records `event-written` with the line number it wrote and the held flag; `Inbox.unread(ack=True)` records `read` once per call with the line range and the reader (`hook`, `cli` or `service`, from the caller), after the cursor moved and outside the lock; a release of held events at the opening records `released`.
- [ ] Dispatcher: in `_one` and `pass_once` record `wake-sent` (kind and adapter, result `ok`, `failed` or `timeout`, no argv) and `wake-skipped` with the reason, once per role and unread batch (an in-memory memo of role, code and line count); `verify` records `wake-verdict` with `read` or `not-read` and the seconds.
- [ ] Hooks: the "N more from peers" note records `peer-deferred` once per batch, the CLI-mode Stop note records nothing (the dispatcher's record covers it).
- [ ] Every writer call is one line, passes plain values, and sits where a raise could not reach a delivery; none of the existing log lines changes.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_link tests.test_inbox tests.test_dispatch tests.test_hooks -v` — the check must catch: a delivery, a wake or an ack that changes its outcome when the trace directory is unwritable; a post with two roles recorded as one; a `cli` role's skipped wake recorded every five-second pass instead of once per batch; a record without the inbox line of the event it describes; a `read` record written before the cursor moved.

## 3. `aimost trace`: the story and the one-line why (red first)

- [ ] Write the failing tests first: `tests/test_trace_cli.py` (a post's story across two roles, a role's recent decisions, each why-not line, `--since`, `--json`, nothing found, trace off, ambiguous argument).
- [ ] Add `src/aimost/cli_trace.py`: one argument that is a role name, a post id or a thread id (decided as `design.md`, D8; `--as role|id` forces it), `--since` (`90m`, `6h`, `2d`, `HH:MM`, `YYYY-MM-DD`), `--conn`, `--limit`, `--json`.
- [ ] The story joins the post's records with the inbox events by line number, the wake records whose line range covers them, and the cursor; the final line is derived from the newest fact (`design.md`, D9), and for a post read before the log existed it says "read (the cursor is past it, no record)".
- [ ] A role's view starts with the role's present state (mode and its source, unread count, last event, last wake) read from the files, then the decisions.
- [ ] Exit code 0 when anything was found, 1 when nothing was (and whether the log is off, empty or has no such id), 2 on a usage error.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_trace_cli -v` — the check must catch: a `cli` role's unread post explained as anything but the mode, with the mode's source and the command that changes it; a post with no route explained without its reason code; a story that shows a message body or an unredacted preview; a role view that hides the present unread count; an argument that is both a role and an id treated silently as one of them.

## 4. Docs for the first step

- [ ] Add the `decision log` entry to `docs/glossary.md` (defined in the delivery spec) and link it from the new delivery requirements.
- [ ] A section "Why was it not delivered or woken" in the README or `docs/` with the three commands the owner types and the reason codes table, one sentence per line.
- [ ] After the first step merges, move the `delivery` and `status` deltas of groups 1–3 into canon with the archive step of the change flow.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: a glossary entry nothing links, a link to a missing entry, a requirement without a `Test:` line, a prose line that breaks mid-clause.

## 5. Second step: `aimost web`, the read-only viewer (red first)

- [ ] Write the failing tests first: `tests/test_web.py` (loopback only, host header, methods, each page, escaping, redaction, no writes, logs).
- [ ] Add `src/aimost/web.py` on `http.server.ThreadingHTTPServer` (Python 3.8, no dependency) and `src/aimost/cli_web.py` with `--port` (default 8731) and `--bind` (loopback addresses only, a non-loopback value refused with exit 2).
- [ ] Answer `GET` and `HEAD` only (405 otherwise), refuse a `Host` header that is not the bound loopback name and port (403), send no CORS header, and set `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and a `Content-Security-Policy` that allows no script and no remote resource.
- [ ] Pages: `/` the roles table, `/events` the timeline with `role`, `code`, `post`, `thread`, `since` and `q` filters, `/story/<id>` the story of `aimost trace`, `/logs` the tail of the bridge services' logs (`design.md`, D12); a plain `<meta http-equiv="refresh">` and no script.
- [ ] The roles table reads the state without writing it: add a read-only form of `inbox.mode_of` that neither writes its bot-cache file nor asks the chat server; the live column uses the dispatcher's liveness query, cached for 15 s, and shows "unknown" when it does not answer.
- [ ] Every value shown is redacted again and HTML-escaped; the log tail runs `journalctl` with fixed unit names and a timeout, and falls back to `dispatch.log` alone.
- [ ] Per the owners' answer to Q4, an optional token.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_web -v` — the check must catch: a server bound to any address but loopback; a request with a foreign `Host` answered; a `POST`, `PUT` or `DELETE` accepted; a post preview containing `<script>` rendered as markup; a token or email in a log line shown; any file in the state directory created or touched by a page view; a `journalctl` unit taken from the query string.

## 6. Live check

- [ ] On a disposable bridge (the fake chat of `tests/fakechat.py` and a temporary state directory — never a live container): deliver a post to a `cli` role, run `aimost trace <role>` and read the one-line why; start `aimost web`, open the three pages with `curl`, and compare with `aimost trace`.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_trace_cli tests.test_web -v` — the check must catch: the web timeline and `aimost trace` disagreeing about one story.
