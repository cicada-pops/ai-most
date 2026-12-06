## ADDED Requirements

### Requirement: A launch of an adapter starts in an environment the dispatcher chose
The dispatcher SHALL start every launch of an [adapter](../../../../../../docs/glossary.md#adapter), closed or detached, in one environment built by one rule, chosen by the owner with `AIMOST_LAUNCH_ENV`: `all` (the default) — the dispatcher's whole environment except the provider and credential variables of the adapters in use and the names or prefixes the owner lists in `AIMOST_LAUNCH_ENV_DROP`; `listed` — only the bridge's own variables (`PATH`, `PYTHONPATH`, `AIMOST_*`), the owner's session environment (`HOME`, `USER`, `LOGNAME`, `SHELL`, `LANG`, `LC_*`, `TZ`, `TMPDIR`, `XDG_*`, `SSH_AUTH_SOCK`, `DBUS_SESSION_BUS_ADDRESS`, `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY` and the proxy variables `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` in either case) and the names or prefixes the owner lists in `AIMOST_LAUNCH_ENV_KEEP`.
In both, `AIMOST_ROLE` names the role, and a provider or credential variable of an adapter in use is never passed, even when a keep list names it.
A name list is separated by commas or spaces, and a name ending in `*` is a prefix.
The default passes everything else because a [harness daemon](../../../../../../docs/glossary.md#harness-daemon) that such a launch starts passes its environment on to every session it hosts later, the owner's own included, and what a session needs differs between machines (an ssh agent, a proxy, a company's certificates, a temporary directory); `listed` is for an owner who wants nothing unlisted to pass.
`docs/adapters.md` SHALL state both rules, the default lists and examples of variables a machine may need to keep.
The provider a role's session runs on SHALL be selected by the role's settings (`--settings`, the file that `AIMOST_WAKE_SETTINGS` resolves for the role, `AIMOST_WAKE_ARGS`), never by process variables of the launch: a harness that hosts the session in a harness daemon does not pass the launching process's gateway variables on to the session.
The entry's own `cmd` keeps the dispatcher's environment with the `AIMOST_WAKE_*` variables (its documented shape), and the launches of the messenger and the courier keep the environments the requirements about them give.
An adapter MAY name its harness's provider and credential variables (`PROVIDER_ENV`, names and prefixes; the bundled `claude` names `ANTHROPIC_*`, `CLAUDE_CODE_USE_*`, `AWS_BEARER_*` and `CLAUDE_CODE_OAUTH_TOKEN`); when the dispatcher's own environment carries such a variable of an adapter in use, it SHALL log once at start the names — never the values — and that launches of adapters do not pass them on.

#### Scenario: a gateway in the dispatcher's unit
- **WHEN** `AIMOST_LAUNCH_ENV` is not set, the dispatcher's environment carries `ANTHROPIC_BASE_URL`, `ANTHROPIC_API_KEY`, `SSH_AUTH_SOCK` and an unrelated unit variable, and a closed `claude` role is resumed
- **THEN** the process the launch starts has neither `ANTHROPIC_*` variable, holds `SSH_AUTH_SOCK`, the unrelated variable and `AIMOST_ROLE` with the role's name, and the start-up log named the two provider variables without their values (the `claude` adapter names them)
Test: `tests/test_dispatch.py` (LaunchEnv)

#### Scenario: the owner drops a variable
- **WHEN** `AIMOST_LAUNCH_ENV_DROP` is `DISPLAY, GTK_*` and the dispatcher's environment carries `DISPLAY` and `GTK_MODULES`
- **THEN** the launched process has neither
Test: NEW (`tests/test_dispatch.py` LaunchEnv)

#### Scenario: only the listed variables
- **WHEN** `AIMOST_LAUNCH_ENV` is `listed`, `AIMOST_LAUNCH_ENV_KEEP` is `NODE_EXTRA_CA_CERTS, ANTHROPIC_BASE_URL`, and the dispatcher's environment carries both, `SSH_AUTH_SOCK` and an unrelated variable
- **THEN** the launched process holds `NODE_EXTRA_CA_CERTS` and `SSH_AUTH_SOCK`, and neither the unrelated variable nor `ANTHROPIC_BASE_URL`
Test: NEW (`tests/test_dispatch.py` LaunchEnv)

#### Scenario: the two launch paths agree
- **WHEN** one role is launched by a liveness adapter and another by a fire-and-forget adapter
- **THEN** the two processes' environments are the same mapping except for `AIMOST_ROLE`
Test: `tests/test_dispatch.py` (LaunchEnv.test_closed_and_detached_launches_share_one_environment)

#### Scenario: an own command keeps its environment
- **WHEN** a role's entry carries a `cmd`, `AIMOST_LAUNCH_ENV` is `listed`, and the dispatcher's environment holds a variable outside the list
- **THEN** the command sees that variable and the `AIMOST_WAKE_*` variables
Test: `tests/test_dispatch.py` (LaunchEnv.test_an_own_command_keeps_the_dispatcher_environment)

### Requirement: A role that cannot start is reported at once, by its own bot
For an adapter that reports liveness, the dispatcher SHALL ask the adapter's `live` once a settle time after a resume (`AIMOST_WAKE_SETTLE_S`, 60 s by default), on its first pass after that time; an answer `none` with the inbox cursor not moved SHALL make the resume a failure of the role, reported at once — not after a streak.
The report SHALL come from the role's own bot: a reply in the thread of every unread chat post that waits for the role, saying that the role could not start and that its owner is told, and one direct message to the owner naming the role, the post it could not answer and the adapter's hint for starting the role by hand.
A repeated failure SHALL NOT repeat the report until new events arrive for the role; the retries keep their floor of the requirement "Waking an idle or closed session", and the failure counts toward the streak as before.
A role whose session is live at the settle time (idle, busy or waiting for a person), and a liveness query that does not answer, SHALL NOT be reported: the former is starting or working, the latter gives no verdict, and the check window judges it as today.
A role without its own bot reports through the relay's direct message to the owner only.

#### Scenario: the session is stopped at once
- **WHEN** a colleague mentions `ops`, the dispatcher resumes it, and the harness stops the session within seconds
- **THEN** about a minute after the resume the bot of `ops` replies in the colleague's thread that `ops` could not start and its owner is told, and the owner gets one direct message from the same bot with the start hint
Test: NEW (`tests/test_dispatch.py` DeadResume)

#### Scenario: no new events, no new report
- **WHEN** the next resume of `ops` fails the same way and no new event has arrived
- **THEN** no new reply and no new direct message is sent
Test: NEW (`tests/test_dispatch.py` DeadResume)

#### Scenario: the session lives but has not read yet
- **WHEN** at the settle time the adapter says the role is idle, busy or waiting, or the query does not answer
- **THEN** nothing is reported and the check window judges the wake as today
Test: NEW (`tests/test_dispatch.py` DeadResume)

### Requirement: The memory cap applies to what it bounds
A launch whose command is the session itself (a detached adapter unit, a `cmd` entry, the messenger, the courier) SHALL run under the memory cap `AIMOST_WAKE_MEM`.
A launch of an adapter that declares `HANDS_OFF = True` — its command only hands the session to a harness daemon and exits — SHALL run in a scope of its own, out of the dispatcher's service cgroup, without a memory cap: the scope holds the client and not the session, so a cap claimed there would bound nothing or, where the client started the harness daemon, bound unrelated sessions together.
The bundled `claude` adapter declares it.

#### Scenario: the client of a hands-off launch
- **WHEN** a role of the `claude` adapter is resumed where a user systemd exists
- **THEN** the launch runs under `systemd-run --scope` with neither `MemoryMax` nor `MemorySwapMax`
Test: `tests/test_dispatch.py` (Scope.test_a_hands_off_launch_has_no_cap)

#### Scenario: the session is the process
- **WHEN** a role of a fire-and-forget adapter is launched, or a `cmd` entry runs
- **THEN** the transient unit or scope carries `MemoryMax=4G` and `MemorySwapMax=0` (or `AIMOST_WAKE_MEM`)
Test: `tests/test_dispatch.py` (Scope.test_a_session_that_is_the_process_keeps_its_cap)

### Requirement: A role with two live sessions is not woken, and its owner is told at once which is which
When an adapter's `sessions()` reports more than one live session named after a role that has unread events, the dispatcher MUST NOT nudge or resume the role: the events SHALL wait in the inbox, and a live session of the role takes them through its own hooks on its next turn.
At the first pass that sees it, the owner SHALL get one direct message from the role's own bot telling the sessions apart, one line each from the adapter's rows: the `session_id`, whether it is in the background or in a terminal, its `cwd`, when it started and when it was last active, as far as the adapter gives them, and which one to keep — the one active last — and that the others are to be stopped; the message repeats only when new events arrive and the role still has more than one session.
The decision log SHALL record `wake-skipped` with the reason `ambiguous`.
A row of `sessions()` MAY carry `session_id`, `started_at` and `last_active_at`; the bundled `claude` adapter gives them.
`aimost setup --check` SHALL list such a role as a failure naming its sessions.
An adapter without `sessions()` cannot tell, and its roles are woken as before.

#### Scenario: a session and its copy
- **WHEN** `sessions()` reports two live rows named `ops` — one in a terminal active a minute ago, one in the background idle for an hour — and a chat message arrives for `ops`
- **THEN** no nudge and no resume is sent, the bot of `ops` sends the owner one direct message with a line per session and the advice to keep the one in the terminal, and the decision log has `wake-skipped` with `ambiguous`
Test: NEW (`tests/test_dispatch.py` Ambiguous)

#### Scenario: no new events
- **WHEN** the next pass finds the same two rows and no new events
- **THEN** no second message is sent
Test: NEW (`tests/test_dispatch.py` Ambiguous)

#### Scenario: one session again
- **WHEN** one of the two sessions is stopped and a new event arrives
- **THEN** the role is woken as before
Test: NEW (`tests/test_dispatch.py` Ambiguous)
