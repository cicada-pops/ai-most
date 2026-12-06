# Design — bg-launch-defects

## The picture

Who starts whom on a closed launch of the `claude` adapter, today: the whole environment of the dispatcher's service reaches the client, the client may start the daemon with it, and the 4 G cap holds only the client, which exits at once.

```mermaid
---
title: Closed launch of the claude adapter, today
---
flowchart LR
    D1[aimost dispatch<br/>service] -->|whole environment<br/>of the service| S1["scope<br/>MemoryMax=4G"]
    S1 --> C1["claude --bg --resume id<br/>client, exits at once"]
    C1 -->|starts it if absent,<br/>with the same environment| H1[Claude daemon]
    H1 --> R1[role session]
    H1 --> T1[every other background<br/>session, tabs included]
```

After this change: one environment on every adapter launch, built by the rule the owner chooses — by default everything but the provider variables — no cap where it bounds nothing, the cap kept where the unit is the session.

```mermaid
---
title: Closed launch of the claude adapter, after this change
---
flowchart LR
    D2[aimost dispatch<br/>service] -->|"all (default): everything<br/>but provider variables<br/>listed: only a named list"| S2["scope, no cap<br/>(HANDS_OFF adapter)"]
    S2 --> C2["claude --bg --resume id"]
    C2 --> H2[Claude daemon]
    H2 --> R2["role session<br/>provider from --settings only"]
    D2 -->|the same rule| U2["unit, MemoryMax=4G<br/>(adapter without liveness:<br/>the unit is the session)"]
```

A role that cannot start, after this change: the person who waits is told in the same thread a minute later, from the role's own bot, and so is the owner.

```mermaid
---
title: A role that cannot start is reported at once
---
sequenceDiagram
    actor P as Colleague
    participant MM as Mattermost
    participant L as aimost link
    participant I as ops inbox
    participant D as aimost dispatch
    participant A as claude adapter
    participant S as role session
    actor O as Owner
    P->>MM: @ops please look
    MM->>L: post
    L->>I: the post as an event
    D->>I: every pass: unread events?
    I-->>D: 1 unread for ops
    D->>A: ops has no live session: wake(ops)
    A-->>D: the command: claude --bg --resume id
    D->>S: runs it
    S--xS: stopped by the harness within seconds
    Note over D: 60 s later (AIMOST_WAKE_SETTLE_S)
    D->>A: live(ops)
    A-->>D: none, inbox not read
    D->>MM: reply in the post's thread, from the ops bot:<br/>ops could not start, its owner is told
    D->>O: direct message from the ops bot:<br/>role, the post, how to start it by hand
    Note over D: retries every 15 min stay silent<br/>until a new event arrives
```

## Findings

### 1. The provider environment of a closed launch

A daemon-hosted session gets its environment from the daemon and the settings files; the harness's own message says a gateway set in a shell is not passed to a session opened elsewhere, and that the gateway belongs in the settings file's `env` block.
The bridge's launches, by their environment:

| Launch | Environment today |
|---|---|
| closed launch of a liveness adapter (`claude`), `wake_run` | `env=None`: the dispatcher's whole environment |
| detached launch of an adapter without liveness, `wake_detached` | `_detached_env`: `PATH`, `PYTHONPATH`, `HOME`, `LANG`, `AIMOST_*`, `XDG_*`, `AIMOST_ROLE` |
| a `cmd` entry | the dispatcher's whole environment plus `AIMOST_WAKE_*`, documented as a black box |
| the courier's `claude -p` | `wakecourier.launch_env`: everything but the provider and credential variables |
| the model messenger | `env=None` by design: it runs on the role's provider through `--settings` |

The one launch that may start the daemon inherits everything, and the daemon serves every later session until it exits.

### 2. A resume is judged by the client's exit code

`claude --bg` exits 0 once the daemon took the session; the dispatcher calls `wake_ok(name, "resume")` at that moment, and `adapters.feed_streak` deliberately never counts a not-read resume of a liveness adapter.
A session that dies at once therefore resets the streak every fifteen minutes.

### 3. The memory cap of a hands-off launch

`wake_run` wraps the client in `systemd-run --user --scope -p MemoryMax=4G`.
The scope bounds the processes inside it; the client exits at once and the sessions are the daemon's.
The reason for the scope — leaving the dispatcher's service cgroup and its cap — stays right; the 4 G cap on it bounds the wrong thing.

### 4. Two live sessions under one name

`dispatch.status` and the `claude` adapter's `live` read the first row of the role in `claude agents --json`, and the nudge is addressed by name.
With two rows the state is of an arbitrary one and the message goes wherever the harness sends a message for that name.
`sessions()` already lists every row with its `session_id`; nothing reads the count.
A closed role is not affected: the requirement "A role's session is the one whose latest name is the role" picks the newest transcript.

## Decisions

### D1. One environment for adapter launches

`wake_run` takes `env` from the same builder as `wake_detached` when the launch is an adapter's; `AIMOST_ROLE` is set on both.
A `cmd` entry keeps the whole environment: it is the owner's command, and a provider of its own is a reason to write one.
The model messenger and the courier stay as the canon has them.

Two rules, chosen by the owner (`AIMOST_LAUNCH_ENV`), because no single list fits every machine.
`all`, the default, passes the dispatcher's environment except the provider variables the adapters name and what the owner drops (`AIMOST_LAUNCH_ENV_DROP`).
`listed` passes only the bridge's variables, the owner's session environment and what the owner keeps (`AIMOST_LAUNCH_ENV_KEEP`).

Why `all` is the default: a harness daemon passes its own environment on to every session it hosts later, the owner's tabs included, so a variable the launch drops is gone from those sessions too.
What a session needs differs between machines and cannot be listed in advance — an ssh agent, a network proxy, a company's certificates (`NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE`), `TMPDIR` on macOS, `XAUTHORITY` under X11, a signing agent, a version manager's variables.
A variable missing from an allowlist breaks a tool on someone's machine in a way that is hard to trace; a provider variable missing from the adapter's list can reach the dispatcher's environment only by a mistake of setup, and the start-up line names it.
`listed` stays for an owner who wants nothing unlisted to pass, with the session list as its base, and in both rules a provider variable is never passed, even when the keep list names it.
The two lists and examples live in `docs/adapters.md`, so an owner whose tool broke finds the knob there.

The names of provider variables are the adapter's (`PROVIDER_ENV`, a tuple of names and prefixes, optional), because the dispatcher MUST NOT know any harness's variables; `claude` names the courier's list, one constant shared.
The start-up note is a log line only: a provider variable in the dispatcher's own environment harms nothing once no adapter launch passes it on.

### D2. A role that cannot start is reported at once, by its own bot

A person who wrote to a role and sees nothing for five minutes already assumes it works; the report must come before that, where the person waits.
So the verdict is not left to the end of the check window: one `live` query a settle time after the resume (`AIMOST_WAKE_SETTLE_S`, 60 s — long enough for a session either to start or to be stopped), on the dispatcher's first pass after it, with no timer of its own.
`none` with the cursor not moved is a failure reported at once from the role's own bot: a reply in each waiting post's thread and one direct message to the owner with the start hint.
The report does not repeat until new events arrive, so retries every fifteen minutes do not spam; the streak still counts the failures for the existing alert.
Any other answer, or none, leaves the check window to judge as today.

### D3. The scope of a hands-off launch has no cap

An adapter module may define `HANDS_OFF = True`, an optional constant of the adapter contract like `LIFECYCLE`.
Its launch runs in `systemd-run --user --scope` as today, without `MemoryMax` and `MemorySwapMax`.
Launches that are the session keep `AIMOST_WAKE_MEM`: the detached unit, a `cmd` entry, the messenger and the courier.
The memory bound of daemon-hosted sessions is the daemon's cgroup, which the bridge does not choose; starting the daemon in a capped unit of the bridge's own would move every session of the machine there, tabs included, and is not part of this change.

### D4. Two live sessions: wake none, tell the owner at once which is which

The dispatcher counts the rows of `sessions()` named after the role before it asks `live`.
With two or more it wakes none: guessing could send the owner's message to a copy the owner has left.
The owner is told at the first pass that sees it, from the role's own bot, one line per session from the adapter's rows — background or terminal, directory, start, last activity, id — with the advice to keep the one active last.
The analysis is the bridge's code over the adapter's rows, not a model's reading: it must arrive even when no agent is there to look.
An adapter without `sessions()` cannot tell, which is a shape of its harness.

### D5. What is not changed

The relaunch policy, the 15-minute floor, the courier, the registry shape and the detached unit of an adapter without liveness (its cap is real: the unit is the session).
