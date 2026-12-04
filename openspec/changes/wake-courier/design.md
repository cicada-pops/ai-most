# Design: a deterministic courier for the idle wake

## Decisions

### D1. Replace the model, not the sender

The wake must be sent by the harness's own process: a session accepts a cross-session message only from a sender that holds the harness's token, and an outside process cannot hold it by design.
The harness process takes the address of its model from its settings, so the only replaceable part is the model.
The courier is that replacement for one scripted turn.
The same `claude -p` process executes the tool, so the sender authentication, the receiver's inbound review (`crossSessionInbound`) and the "message wake" log line behave exactly as today.

### D2. Where the courier runs: one thread in `dispatch serve`, one random port

| way | what it costs | what it gives |
| --- | --- | --- |
| a thread of the dispatcher, started on first use | a 0600 settings file rewritten when the port changes; a thread to watch | the verdict is in the dispatcher's own memory; no process start per wake; one port for concurrent wakes |
| a child per wake | a process start and a free-port handshake per wake, a verdict passed back through a pipe or a file | a crash of the courier cannot touch the dispatcher |

Chosen: the thread.
The courier is stateless per request — the target and the text are in the prompt line, the turn is derived from the request body — so one server serves any number of wakes at once, and the verdict table keyed by a wake id is the only state.
A crash of a stdlib handler is contained by the server's per-request thread, and a dead server thread is noticed on the next wake (`start()` checks it) and started again on a new port and a rewritten file.
The dispatcher is the bridge's own process on the owner's machine and holds no more power than the courier gives away.
A child per wake stays an option if the thread proves to leak (Q2).

The settings file lives in the bridge's private state directory, mode 0600, one file per dispatcher process (`courier-settings-<pid>.json`): a one-shot `aimost dispatch once` has its own port and key and must not overwrite the file of the running service (found in review 04.12).
A process removes its file when it exits and sweeps the files of processes that are gone when it starts a server.
A SIGTERM (a service stop) skips the exit hook, so that file stays — mode 0600, its key dead with the process — until the next start sweeps it.
The file holds `env.ANTHROPIC_BASE_URL=http://127.0.0.1:<port>`, a dummy `env.ANTHROPIC_API_KEY` minted per dispatcher start, `env.CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, every credential and provider switch of the harness set to the empty string (D3) and `NO_PROXY` for the loopback address (the owner's settings may carry a proxy), the model names that make the harness resolve one name to a stub name (`ANTHROPIC_DEFAULT_HAIKU_MODEL`, `model`), and `disableAllHooks` (Q4).
The file contains nothing a stranger could use: the key is valid only against the courier, and the courier accepts it only on loopback.

### D3. How the harness is made to accept a stub

- `--settings <file>` carries the `env` above; the base URL redirects every request, the dummy key satisfies the harness's wish for a credential, the traffic flag keeps it from calling anything else (updates, telemetry).
- The launch environment is the dispatcher's with every `ANTHROPIC_*` variable, `CLAUDE_CODE_OAUTH_TOKEN` and the cloud-provider switches removed, so no real credential is even offered to the courier through the process environment.
- The owner's own `~/.claude/settings.json` is the second door: its `env` is merged under `--settings`, so a variable the courier's file does not set survives.
  The courier closes it twice: the launch passes `--setting-sources project` (the owner's user settings are not read at all) and the file blanks every variable listed in the facts below.
- The model name is not one the harness knows; it prints a warning about an unrecognized model and goes on (verified 04.12).
  The warning is harmless and is not scraped.
- `--permission-mode bypassPermissions` stays: the sender's permission class is part of the receiver's inbound review, and the courier must not change it from what the model messenger had.
- The launch runs in the private wake directory, as today.

Facts recorded by task group 0 (04.12.2026, `claude` 2.1.329, requests kept in `tests/fixtures/wakecourier/`):

- The first tool list has `ToolSearch` and no `SendMessage` (12 tools); after the `ToolSearch` turn `SendMessage` is in the list (13 tools).
  The harness merges the two tool uses into one assistant message in the last request, and answers the `ToolSearch` use with a `tool_reference` result that has no text, so the courier reads only the result of the `SendMessage` use.
- The credential travels in the header `x-api-key` and nowhere else: no `Authorization` header is sent while the key is set, though the owner's settings carry an OAuth token and the machine is logged in — the subscription is ignored.
  The harness sends a request to `/v1/messages?beta=true`, streaming, with `anthropic-version: 2023-06-01`; it did not call `count_tokens` in this version, and that route stays for other versions.
- The owner's hooks and plugins do run in the courier turn: a plugin's `SessionStart` hook adds a message with the role `system` between the user messages, so the script reads messages by role and never assumes alternation.
  They cost about 0.9 s of 1.5 s per wake (1.5 s with them, 0.6 s without).
- The owner's settings can carry proxy variables and a token in their `env`; a request to the loopback address is not sent to a proxy while `NO_PROXY` covers it, and the courier's settings set it themselves.
- Q4 is decided: the courier's settings carry `disableAllHooks: true`, which works (three requests, the same turns, 0.6 s); the bare mode of the harness does not (`--bare` leaves no `SendMessage` and ends at once).
  The receiver's hooks are not affected: they run in the receiving session.
- The model name the harness does not know prints a warning on stderr and the wake goes on (a missing target answered `success: false`, 4.5 s cold, 0.6 s warm).

Facts recorded on 04.12.2026 for the owner's settings (`claude` 2.1.329, a throwaway `HOME` whose `.claude/settings.json` carries the variable, the target a name nobody has; each case run before and after the fix with the real binary, `tests/test_live_claude.py` Live.test_the_owners_settings_cannot_authenticate_or_redirect_the_courier):

- `ANTHROPIC_API_KEY` and `ANTHROPIC_BASE_URL` in the owner's `env` are overridden by the courier's file: no change was needed.
- `ANTHROPIC_AUTH_TOKEN` in the owner's `env` is not overridden: the harness sent it as a bearer token, the courier answered 401 eight times, and `claude -p` hung until its timeout with no verdict.
- `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX` and `CLAUDE_CODE_USE_FOUNDRY` with a base URL of the provider are not overridden: every request, the wake line included, went to that base URL and none to the courier, under `bypassPermissions`.
- Setting each of them to the empty string in the courier's `env` works: the harness treats it as unset (the bearer token, Bedrock, Vertex and Foundry cases each ended with the verdict `target` and no request at the provider trap).
- `--setting-sources project` works on its own: with the flag and without blanking the same cases also ended with `target`, and `--settings` still applies on top of the flag; the flag also leaves the rest of the owner's user settings out of the launch (that was not measured separately).
  Managed (policy) settings are read whatever the flag says; the courier cannot and does not try to avoid them.
- The courier keeps both: the flag does not depend on the list of variables being complete, and the blanking keeps the file safe if a later version reads the user settings another way.

### D4. The scripted turn

The prompt is one line the dispatcher writes, `AIMOST_WAKE {json}`, in the first user message, where the json is `{"id": <wake id>, "to": <session name>, "text": <the message>}`.
The `text` carries the wake prefix of the message the model messenger sends today (`turn_origin.WAKE_PREFIX`), so the receiver tells a wake from a message of a person exactly as before.

Request fields the courier reads, and nothing else: the path; `stream`; `model` (echoed back); `tools[].name`; `messages[].role` and `.content` (a string, or blocks of `text`, `tool_use` with `name`, `tool_result` with `content`).

The decision is a pure function of the body, in this order:

1. The first user message has no line starting with `AIMOST_WAKE ` whose rest is a json object with `id`, `to`, `text` — a side request of the harness: a short text answer, no verdict recorded.
2. An assistant message already holds a `SendMessage` tool use — the last user message's `tool_result` blocks are joined and read as json; `success` true gives the final text `done` and the verdict `ok`; `success` false gives `error: <result, first 300 characters>` and the verdict `target`; anything that is not json with a boolean `success` gives `error: <…>` and the verdict `protocol`.
3. `SendMessage` is in the tool list — a `tool_use` of `SendMessage` with input `{"to": <to>, "message": <text>}` (stop reason `tool_use`).
4. `ToolSearch` is in the tool list and was not used yet — a `tool_use` of `ToolSearch` with `{"query": "select:SendMessage", "max_results": 1}`.
5. Otherwise the final text `error: SendMessage is not available`, the verdict `protocol`.

Responses: for `stream: true`, the events `message_start` (a message with the usage `1`/`1`, the echoed model), `content_block_start` (an empty `text` block, or a `tool_use` block with id `toolu_stub_<name>` and empty input), `content_block_delta` (a `text_delta`, or an `input_json_delta` with the whole input as one fragment), `content_block_stop`, `message_delta` (stop reason `end_turn` or `tool_use`), `message_stop`; each as `event:` and `data:` lines, `Content-Type: text/event-stream`.
For a request without `stream`, the same message as one json body.
`POST /v1/messages/count_tokens` answers `{"input_tokens": 1}`.
A verdict is recorded when the turn ends in a final text of steps 2 and 5 (`ok`, `target`, `protocol`); the dispatcher reads it by the wake id after `claude -p` returns and forgets it.

### D4a. The observer seam

`wakecourier.observer` is a module variable, `None` in service, that the live check sets to a callable `(request body, turn)`; the handler calls it after the turn is decided and ignores whatever it raises.
It lets `tests/test_live_claude.py` watch what the real harness sends without a second server, and it is not part of the delivered behaviour.

### D5. Which failures are the courier's, and what happens

| what the dispatcher sees | whose fault | what it does |
| --- | --- | --- |
| verdict `ok` | — | the wake is done: success of kind `-p` and of kind `courier` |
| verdict `target` ("No agent named … is reachable") | the target's: no session, or it refuses | the wake failed, kind `-p`, no fallback — a model would meet the same refusal and spend tokens |
| verdict `protocol`, no verdict, a nonzero exit or a timeout without one | the courier's: the harness changed what it sends or expects, or never reached the server | kind `courier` failure, then the model messenger runs in the same pass with the role's flags |

A model fallback that succeeds hides a regression behind its own cost, so a courier fault is counted as a streak of its own and alerts at `AIMOST_WAKE_ALERT_N` like any kind, though the wake itself succeeded.
`AIMOST_WAKE_COURIER=model` skips the courier entirely and is the owner's escape while a fix is released; any other value, or none, is the courier.

### D6. The alert reaches the owner

The streak alert already writes an `ALERT` line and posts a direct message from the role's bot, but only when the last event of the role names a connection to post through, and a failed post is only logged.
On 04.12 that was a 40-minute outage the owner learned from the log.
The new rule: the role's bot first, as today; when it cannot (no connection named, or the post failed), the relay direct message `_dm_owner` that the registry alerts use.
The state is the existing one — the `alerted` mark in `wake-failures.json` — so the message goes once per streak and cooldown, and the mark is set when either path went out or after the attempt, as today.
Whether the role's bot should also always be followed by the relay message is Q1.

### D7. The version guard

The harness is a moving target: a tool may be renamed, `ToolSearch` may go away, the request shape may change.
The courier is coupled to the installed `claude`, and the coupling is checked, not trusted:

- `wake/courier.json` in the bridge's state directory records `{"version": "<claude --version output>", "verified": <time>}`, written on the first successful courier wake under a version.
- Once per dispatcher start and after every courier-kind failure the dispatcher reads `claude --version` (a bounded call, its failure is silent) and compares; a difference logs one line "claude changed from X to Y; the courier is unverified" and is remembered, so it is not repeated while the version stays.
- A courier fault while the remembered version differs from the verified one names it: the log line and the alert text say "after the claude change X → Y" as the likely cause.
- A change alone does not switch the path: the fallback already covers the breakage, and a model call for every wake after each update would spend what this change saves (Q5).

### D8. Security

The courier is a way to make a harness process send one message, so it is closed on every side:

- It binds 127.0.0.1 only; a configured bind address is not a setting.
  It does not resolve names, does not connect anywhere and imports no client: there is no network egress and nothing to forward a request to.
- It holds no real credential and reads none: it compares the key of a request to the dummy key by a constant-time compare and refuses (401) a request that carries any other credential, and it never writes a header value to a log.
- It answers only `POST /v1/messages` and `POST /v1/messages/count_tokens`; every other path or method gets 404 or 405, with no body of the request echoed.
- It refuses a `Host` header that is not the loopback address and port it serves (a page in a browser reaching a local port by a rebinding name), and a body over 16 MiB.
- It acts only on a prompt line of the shape above: `to` must match the session-name pattern the bridge accepts (no whitespace, no path characters), `text` must begin with the wake prefix and be one line under 300 characters; otherwise the turn is the final text `error: …` with the verdict `protocol`, and no tool use is ever produced.
  So a request that is not the dispatcher's own cannot make the harness send an arbitrary message to an arbitrary session.
- It serves at most 32 connections at once (`MAX_CONNECTIONS`): a connection over the cap is closed unanswered, with no thread and no descriptor kept, and a client has 5 s (`READ_TIMEOUT`) for its header and its body.
  Without the cap any local user could hold open sockets that send nothing and exhaust the dispatcher's descriptors, and the dispatcher had no listening socket before this change.
  A flood can still keep the courier busy while it lasts: the wakes then take the fault path to the model, and the dispatcher itself survives.
- A request with a second `Host`, `x-api-key`, `Authorization` or `Content-Length` header, or a negative length, is a 400, and a body that stops short is a 400 at once; a client that goes away mid-answer leaves no traceback in the journal.
- A tool result is read for one boolean and, on failure, at most 300 characters of it are echoed into the final text and the log; the stub never obeys an instruction in a tool result, a message or a tool list.

What it cannot protect: any local process can reach the port, but with the key unknown (it lives in the 0600 file and in the dispatcher's memory) it gets 401.

### D8a. A gap in the tests

The launch inside a `systemd-run` scope (`AIMOST_WAKE_NO_SCOPE` unset) is not covered: a test would need a live user unit, and the tests do not start units.
The courier launch passes its environment to the scope through the same `wake_run` as the model launch, and the live check ran without a scope.

### D9. What does not change

Closed-session launches, the registry and the adapters, the throttle (once in two minutes), the busy rules, "read / NOT read within N s" and the `crossSessionInbound` hint all stay: the courier is a drop-in for the one branch that called a model.
The idle branch's timeout becomes `wake_timeout()` (60 s) for the courier — a wake takes seconds — while the model fallback keeps its 120 s.

## Open questions for the owners

- Q1 (default taken 04.12, awaiting the owner).
  When the role's bot can speak, should the streak alert go to the relay direct message too, or is "the relay only when the role's bot cannot" enough?
  The design says the latter, so the owner gets one message, not two.
- Q2 (default taken 04.12, awaiting the owner).
  Is the dispatcher thread the right host (D2), or should the courier be a child per wake, keeping the dispatcher free of any listener at the price of a process start and a handshake per wake?
- Q3 (default taken 04.12, awaiting the owner).
  Should a courier fault fall back to the model automatically (D5), spending tokens and needing the provider, or only alert and leave the events waiting?
- Q4 (decided by the live check 04.12, awaiting the owner's word).
  Should the courier launch skip the owner's hooks and plugins (a bare mode of the harness) if the live check shows they load and cost time?
  The design left them as they are until group 0 showed a need; it did, and the answer is yes, with `disableAllHooks` (D3).
- Q5 (default taken 04.12, awaiting the owner).
  After a version change should the first wake go through the model once as a safe path, instead of only logging?
  The design says no: the fallback covers it and the guard names the cause.
- Q6 (default taken 04.12, awaiting the owner).
  Should the courier fault streak use the same threshold as the other kinds (`AIMOST_WAKE_ALERT_N`, 5), or alert at the first fallback that follows a version change?
