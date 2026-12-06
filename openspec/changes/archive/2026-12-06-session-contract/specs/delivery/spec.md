## MODIFIED Requirements

### Requirement: A [harness adapter](../../../../../docs/glossary.md#adapter) owns the way its sessions launch
A harness [adapter](../../../../../docs/glossary.md#adapter) is named knowledge of one coding-agent harness: given a role name it returns the command that resumes that role's session (and the directory to run it in), and — only when the harness can say it — whether the session is live, which sessions of the harness are live, and how a live idle one is told to read its inbox.
The interface names what the bridge needs from a harness as capabilities, each one optional function: the state of the role's session (`live`, `sessions`), delivery to a live idle session (`nudge`), bringing back a closed one (`wake`), finding which harness session the role is (`find`), and the hint of how the owner starts it by hand (`hint`); a function an adapter does not have is a shape of its harness, never a failure.
Delivery at the end of a turn (the bridge's Stop hook holding the turn while events wait) is likewise a shape: a harness whose hooks cannot hold the stop gets its events at its next turn or by `nudge`.
The dispatcher asks what an adapter can do and MUST NOT branch on which harness it is, by name or by any property of one harness: not for liveness, not for the nudge, not for the list of sessions.
A harness with none of state, delivery and bringing back still works: its own hooks read the inbox on the role's next turn, the events are delivered fire-and-forget, and an adapter without `wake` answers a closed role as `None` does — "nobody to wake" with the adapter's hint.
`live(name)` answers `none`, `idle`, `busy` or `waiting`, or `None` when the query did not answer; `idle` is the adapter's word that the session may be told to read its inbox now, so an adapter whose harness shows a session busy after its turn ended answers `idle` for it.
`sessions()` answers the harness's live sessions as a list of rows, each with `name`, `status` (`idle`, `busy` or `waiting`), `waiting_for`, `cwd`, `background` (nobody reads its terminal) and `role_session` (it was started as an agent role), or `None` when the query did not answer; the bridge ignores a field it does not know, and a harness without `sessions` has no bot status, no waiting reminder and no `chat` default for its sessions, which is a shape.
`nudge(name, text, *, fallback=False)` tells a live idle session to read its inbox and answers `ok`, `target` (the session is not there) or `fault` (the way itself is broken), alone or with a one-line note for the owner's alert; the dispatcher calls it again with `fallback=True` after a `fault` when the adapter's signature accepts that, and an adapter without `nudge` leaves a live session to its own hooks.
How a nudge travels is the adapter's own: the contract names no mechanism, and the dispatcher MUST NOT start the courier, a model run or any harness's program to deliver one.
That a nudge worked is harness-neutral: the role's inbox cursor moved, judged by the dispatcher whatever the adapter answered.
The streaks, the alerts, the floors and the order of the two tries stay with the dispatcher.
The dispatcher MUST reach a session of any harness, Claude Code included, only through these functions: it MUST NOT read a harness's session list, registry or transcripts itself.
Whatever module discovery finds under a harness's name — a file in the adapters directory shadowing the bundled one included — is the one whose functions the dispatcher asks.
The dispatcher hands the entry's `model` and `args` and the count of unread events to the adapter, which maps them where its harness expects them (each harness names its model flag differently) and composes what the session is told to read — the adapter's own wake word, carried however that harness takes it: `claude` keeps today's bare `/inbox` launch line, the unread count rides in the words only of adapters whose wake word names it.
An adapter without liveness is fire-and-forget: the dispatcher relies on the session reading its inbox, and absence of liveness is a shape of a harness, not a failure.
A fire-and-forget launch is started detached: the dispatcher starts the command and does not await it or judge its exit code — the inbox cursor is the whole proof, and no launch timeout applies to it (the short timeout and its verdict stay with black-box `cmd` entries).
A detached launch reports only what is observable before the hand-off: the adapter pre-checks that its harness executable exists — its absence is an `adapter` wake failure of that role, named in the log — because enqueuing a transient unit whose process never starts reports success; after the hand-off the cursor verdict is the whole judge.
The streak counts launch failures, and one new cursor rule: for a harness that reports liveness today's rule holds — a resume that started and never read its inbox leaves the streak alone (only a failed launch counts); for a harness that cannot report liveness the cursor is the only evidence, so a detached `adapter` wake whose cursor did not move within the check window counts toward the streak as an `adapter` failure of that role.
The bridge SHALL bundle an adapter for every harness it ships support for, as the fallback that lets it work without any plugin: `claude` (the session registry and transcripts of Claude Code) and `codex` (the sessions recorded by that CLI, resumed with `codex exec resume`).
The bundled `claude` adapter keeps the bridge's own resume, liveness and nudge — the nudge is its private implementation, the courier and the model messenger, which work because Claude Code has a cross-session message tool, and no other adapter uses them — and takes on nothing from the life of a session — no work home, no tab, no choice of surface — which belongs to whoever installs an adapter of their own under that name.
The bundled set is minimal and stays minimal: a launch a `cmd` entry can express is expressed by a `cmd` entry, and an adapter — bundled or third-party — earns its place only by the answers a `cmd` cannot give (liveness, resolution of the role's name, the adapter's own hint); a launch surface a person chooses (a tab manager, a remote shell) is that person's adapter, discovered exactly like any other — the bridge ships no surface preferences.
The adapter resolves the role to the harness's own session only through what the bridge itself recorded, not through the harness's memory: the `codex` adapter keeps its own map of role to session under the bridge's state directory, and a resume resolves through that map alone.
The map has two writers: an adapter resume keeps the entry it resolved through, and a codex session joins the map when it first speaks to the bridge through its hook — the hook names the session and the role.
A session that never spoke to the bridge has no entry in the map and is no session of that name for the bridge.
A codex session is recorded in the directory it was started in and a resume sees it only from that directory, so a codex entry pins it in its `args` (e.g. `-C <dir>`) — a resume with no pinned directory is reported as no session of that name, not as a guess.
When the map holds no session for the role, the role is reported the way an unlisted role is — the "nobody to wake" direct message carrying the adapter's hint as the start command — and resuming whatever the harness recorded last would wake somebody else's session.
A role of a fire-and-forget harness is treated as closed — its events wait for its own hooks or for the closed launch.
Adapters are discovered in order: `$AIMOST_ADAPTERS_DIR`, then `~/.config/aimost/adapters/`, then the bundled ones; a third-party adapter needs no base class and no version pin.
An adapter that fails to load or raises SHALL leave its role unwoken with a one-line reason in the dispatch log and MUST NOT stop the dispatcher or other roles; the failure counts toward the streak that "A streak of the same wake failure alerts the owner once" DMs the owner about.

#### Scenario: a harness the bridge never heard of
- **WHEN** a wake entry names an adapter importable only from `$AIMOST_ADAPTERS_DIR`
- **THEN** the role is woken by that adapter's command, and no bridge code changed for it
Test: `tests/test_adapters.py` (FixtureAdapter)

#### Scenario: a harness with no live-session list
- **WHEN** a `codex` role is closed and gets unread events
- **THEN** the dispatcher runs the resume command once and relies on the inbox read, not on a liveness check
Test: `tests/test_adapters.py` (CodexAdapter)

#### Scenario: the harness has a capability the bridge never anticipated
- **WHEN** an adapter module carries optional capabilities the dispatcher does not implement (a context budget, a sandbox placement, anything added after this requirement)
- **THEN** the dispatcher uses what it knows and the adapter still loads and wakes; a capability becomes dispatcher-visible only when a new requirement names it
Test: `tests/test_adapters.py` (FixtureAdapter)

#### Scenario: no codex session behind the role's name
- **WHEN** a `codex` role is closed and the adapter's map of role to session holds no session for that name — it was never resumed by the adapter and never spoke to the bridge through its hook — whatever the harness itself recorded
- **THEN** the role is not woken and the owner's "nobody to wake" DM carries the adapter's hint; the harness's most recent session is never resumed in its place
Test: `tests/test_adapters.py` (CodexAdapter)

#### Scenario: a detached launch that started but never read
- **WHEN** a fire-and-forget adapter's wake launched cleanly and the inbox cursor stayed put within the check window, attempt after attempt
- **THEN** each such wake is an `adapter` failure of that role toward the streak, while a NOT-read resume of a liveness harness (a `claude` resume included) still leaves the streak alone
Test: `tests/test_dispatch.py` (WakeAlert)

#### Scenario: an adapter file shadows the bundled claude adapter
- **WHEN** `$AIMOST_ADAPTERS_DIR` holds a `claude.py` whose `live` answers `busy` for a role while `claude agents` shows it idle
- **THEN** the dispatcher treats the role as busy; and with a `claude.py` that has no `live` the role is treated as closed and fire-and-forget
Test: `tests/test_adapters.py` (Shadow)

#### Scenario: an unlisted role
- **WHEN** a role that is not in the wake registry has unread events, and the installation names no default adapter
- **THEN** its liveness is asked of the adapter discovery finds under the name `claude`, as for a listed role that names no adapter

#### Scenario: the installation's default adapter
- **WHEN** `AIMOST_DEFAULT_ADAPTER=codex` is set, a role `foo` is not in the wake registry and has unread events, and a second role `bar` is listed with no adapter named
- **THEN** both are asked of the adapter discovery finds under the name `codex`, and the "nobody to wake" DM of a closed `foo` carries the `codex` hint, never `claude -n foo`; an entry naming `claude` still uses `claude`
Test: `tests/test_adapters.py` (Shadow)

#### Scenario: the installation's default relaunch
- **WHEN** `AIMOST_DEFAULT_RELAUNCH=on` is set, and unread events arrive for two listed closed roles, one entry with no `relaunch`, the other with `relaunch = "warn"`
- **THEN** the first is resumed and the second is not launched and earns the "nobody to wake" DM with the start hint; with the setting absent the first is not launched either (`warn`); an unlisted role is never launched by this setting
Test: `tests/test_dispatch.py` (Wake) Test: `tests/test_adapters.py` (Shadow)

#### Scenario: five roles, one query
- **WHEN** five roles of the bundled `claude` adapter have unread events in one dispatcher pass
- **THEN** `claude agents --json` is run once, and the answers of `live` and `sessions` of that pass come from that one list
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the nudge verdicts
- **WHEN** an adapter's `nudge` answers `target`, then `fault`
- **THEN** the first is a failure of kind `-p` and nothing else is run; the second is a failure of kind `courier`, and `nudge(..., fallback=True)` is called when the adapter accepts the keyword
Test: `tests/test_dispatch.py` (Courier)

#### Scenario: a harness other than Claude Code has a nudge
- **WHEN** a live idle session of an adapter that is not `claude` and has `nudge` has unread events
- **THEN** the dispatcher asks that adapter's `nudge`, starts no courier and runs no `claude`, and judges the nudge by the inbox cursor
Test: `tests/test_dispatch.py` (Courier)

#### Scenario: a harness without a nudge
- **WHEN** a live idle session of an adapter that has `live` but no `nudge` has unread events
- **THEN** nothing is sent to it and the log says its own hooks deliver
Test: `tests/test_adapters.py` (FixtureAdapter)

### Requirement: Waking an idle or closed session
The dispatcher SHALL wake a live idle session through its adapter's `nudge` (for the bundled `claude` adapter, an inter-session message "N in inbox — /inbox"); leave a busy one alone — a session its adapter reports busy, and for Claude Code that means its turn has not ended and its transcript changed recently, the adapter reporting `idle` for one whose turn ended or whose transcript has been silent for `AIMOST_BUSY_QUIET_S` (120 s); resume a closed role listed in the wake registry with the launch its entry resolves to — the named adapter's command, the installation's default adapter when the entry names none (`AIMOST_DEFAULT_ADAPTER`, `claude` when it is not set; an unlisted role is asked of the same adapter), or the entry's own `cmd` when it carries one — and a closed role is launched only as its entry's `relaunch` allows: `on` resumes as just said; `off` never launches — the unread events wait in the inbox, a live session of the role is still nudged, the log names the leave-alone once an hour (today's rhythm of the `cli` mode note), and the "nobody to wake" telling is not spoken, the owner having chosen this silence; `warn` — what an absent value means, unless the installation's `AIMOST_DEFAULT_RELAUNCH` (`on`, `warn` or `off`) names another; the entry's own value always wins over it — launches nothing and does not keep that silence quiet: the owner is told with the same start hint as the "nobody to wake" DM, on its own stated rhythm — one direct message per batch of new events, never repeated by a timer (the unlisted role's note, not a listed role's timer repeat: a role whose relaunch stands at `warn` inherits the telling, not the 15-minute floor) — so a closed role teaches its owner the knob instead of leaving them to an evening of nothing.
The default is a cost decision: a resume spends the role's model on every stray message, and automation that costs is the owner's explicit promise, never a gift of the system.
The dispatcher MUST NOT wake a session that waits for a person (a permission prompt), and MUST NOT wake one session more often than once in 2 minutes.
The message of an idle wake by the bundled `claude` adapter SHALL be sent by the [courier](../../../../../docs/glossary.md#courier), not by a model (the requirement "The idle wake is sent through a local courier, not a model"); the model messenger remains the choice `AIMOST_WAKE_COURIER=model` and the fallback of a courier fault, and both are the `claude` adapter's, not the dispatcher's.
Which sessions are live — and which wait for a person — is what the registry and the adapters can tell, every adapter's `live()` the `claude` adapter's included, the dispatcher reading no harness's session list itself: the permission-prompt guard holds where liveness can tell the two apart, and for a role nobody can report on (a fire-and-forget harness, a black-box `cmd`) the wake-rate throttle is the whole bound.
One harness being silent does not gate the rest, and an unanswered query is not a closed session: when a liveness query fails this pass, that harness's roles are left alone this pass — resuming one that is live or waiting for a person is exactly what this requirement forbids, and a transient failure of the query must not gamble with it — while the pass proceeds for the roles whose launch needs no liveness (a `cmd`, an adapter that has none at all).
"Left alone" speaks of the closed launch only: the live-session paths (the message nudge, the busy check) read that same liveness answer and, without it, simply have no live list to act on — they behave as today.
Roles of a harness that cannot report liveness ever are the ones treated closed and bound by the throttle.
A launch of a harness without liveness is once per event batch — it is not repeated by timer while the inbox stays unread (the 15-minute floor presumes a harness that can say it ended).

#### Scenario: one harness goes silent, the rest are woken
- **WHEN** the live-session query of one harness does not answer this pass while a `cmd` entry and a fire-and-forget adapter's role both have unread events
- **THEN** that harness's roles wait for the next pass — never resumed blind — while the `cmd` and fire-and-forget wakes go on running; the pass does not abort
Test: `tests/test_dispatch.py` (Policy.test_a_silent_query_leaves_only_that_harness_roles)

#### Scenario: a session ended with unread events
- **WHEN** a session of a harness that can report its end has ended, its inbox has unread events, nothing new arrives (a fire-and-forget role is covered by the once-per-batch rule above, not by this floor)
- **THEN** it is resumed with the entry's adapter command; a repeated resume — not more often than every 15 minutes
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: "busy" after the turn ended
- **WHEN** the `claude` adapter's liveness shows the session busy (`claude agents` says so), but its transcript has been silent for more than 2 minutes or its turn has ended
- **THEN** the session is woken by a message
Test: `tests/test_dispatch.py` (Wake: busy), `tests/test_adapters.py` (Live: busy after the turn), `tests/test_turn_origin.py` (TurnEnded)

#### Scenario: a closed role that refused its relaunch
- **WHEN** unread events arrive for a listed role whose session has ended, one entry setting `relaunch = "off"`, another leaving the value absent
- **THEN** neither is launched: the `off` role waits in silence (a log line at most once an hour, no DM), the absent one earns the "nobody to wake" DM with the start hint; the same role, live and idle, is nudged by message exactly as any other
Test: `tests/test_dispatch.py` (Policy)

### Requirement: Session mode — chat or cli
A session's mode SHALL be `chat` (the inbox wakes it and delivers mid-turn, questions go to chat), `cli` (cut off from the inbox: woken only by a local peer's message, other events wait for `/inbox` typed by the owner, questions in the terminal), or `auto` — no label.
In `auto` delivery SHALL follow the derived mode (`chat` if the role is named in the wake registry or has its own bot, otherwise `cli`), and a blocking question SHALL go where the owner spoke last (authority spec).
Mode derivation needs only the name: when a registry is present but cannot be resolved into entries (a newer `version`, damage), a name a line-level scan of the file recovers in either shape's name syntax keeps its role in `chat` — a half-broken registry MUST NOT silently re-label roles to `cli`, which would change receipts and hook behavior along with waking; a damage so complete that no name is recoverable is indistinguishable from an unlisted role and derives as one, and the visible wake-off reason naming the file is what tells the owner that happened.
A live background session MUST NOT be labelled `cli` (nobody reads its terminal): `aimost inbox mode <role> cli` and `/agent mode <role> cli` SHALL refuse it with the same reason, the command line with exit code 3, and a session that is not live is not refused.
An unlabelled live session that its adapter's `sessions()` reports as `background` or `role_session` SHALL be labelled `chat`.
An explicit label (`aimost inbox mode <role> chat|cli`) SHALL win; `aimost inbox mode <role> auto` SHALL remove it.
A role, background or Codex session SHALL label itself `chat` on its first event if unlabelled (`--if-unset`); a launch MUST NOT override an explicit label.
In `cli` mode the dispatcher MUST NOT wake the session except for an unread local peer event (kind `message` or none, no `via`, not held), and then only a live idle session — it MUST NOT launch, resume or report as an orphan a closed one; the delivery hook MUST NOT deliver on PostToolUse nor block Stop and SHALL show the owner "📬 N new in inbox — /inbox"; `aimost inbox put` SHALL store the event and tell the sender the session answers on `/inbox`; the bridge SHALL react ⌨️ instead of 📬.
The peer guard MUST act in `cli` as in `chat`.

#### Scenario: a session started by hand
- **WHEN** the owner starts `claude`, names the session `foo`, it has no bot and is not named in the wake registry
- **THEN** `aimost inbox mode foo` prints `cli (auto: default)`; chat events do not wake it
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role with a bot
- **WHEN** `foo` has its own bot and no label
- **THEN** `aimost inbox mode foo` prints `chat (auto: own bot; questions where the owner spoke last …)` — the first word stays the delivery mode, callers read it
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: another session writes to a cli session
- **WHEN** a session calls `aimost inbox put foo --from hash "…"`, and `foo` is in `cli`
- **THEN** the event is stored, the sender sees "foo is in CLI mode — it is woken if idle and live, otherwise it answers when its owner runs /inbox", exit 0
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: the registry is broken, the role keeps its shape
- **WHEN** the registry file cannot be resolved into entries and `foo` was named in it
- **THEN** `foo` still derives `chat`, and the wake-off reason reaches the owner the registry requirement says
Test: `tests/test_wake_readers.py` (ModeOf)

#### Scenario: a peer's message wakes an idle cli session
- **WHEN** a session on the same machine puts a message into the inbox of an idle live `cli` session, along with a chat event
- **THEN** the dispatcher wakes it once with "1 new in inbox — /inbox" (the peer events only); the session reads its inbox itself
Test: `tests/test_dispatch.py` (CliPeerWake)

#### Scenario: a chat event does not
- **WHEN** only chat events (with `via`) or other kinds are unread in a `cli` inbox
- **THEN** nobody is woken and the decision log says `mode-cli`
Test: `tests/test_dispatch.py` (CliPeerWake, Trace)

#### Scenario: a closed cli session is left alone
- **WHEN** a peer's message waits for a `cli` session that is not live
- **THEN** nothing is launched or resumed, no direct message goes out, the log has one line an hour and the decision log says `cli-no-live`
Test: `tests/test_dispatch.py` (CliPeerWake)

#### Scenario: a background session is refused cli at the command line
- **WHEN** `aimost inbox mode ops cli` is run while a live background session named `ops` exists
- **THEN** exit code 3 with the reason, and no label is written; for a closed `ops` the label is written
Test: `tests/test_commands.py` (Mode), `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role session
- **WHEN** a live session named `ops` is reported with `role_session` by its adapter and has no label
- **THEN** `ops` is labelled `chat` by the dispatcher
Test: `tests/test_dispatch.py` (Wake)


## ADDED Requirements

### Requirement: A role is the session's name, and the name is the only key
A role SHALL be the name of a harness session (`-n`, `/rename`) that matches the inbox name pattern, and the role name SHALL be the one key of everything the bridge keeps for it: the inbox and its label files, the token file of its bot, the admission lists, the wake registry entry, the adapters' own maps and the activity files.
The login of a role's bot SHALL be derived from the role — `<prefix>-<role>`, or the bare role for a shared bot or after a prefix drop — and learned from the bot's token; the bridge MUST NOT derive a role from a login by removing a prefix.
The mapping from a role to its bot belongs to the bridge, and no other tool writes it.
A name another tool keeps for a different thing, such as the definition a session was started from, SHALL NOT be used as the role.

#### Scenario: a bot whose login lost its prefix
- **WHEN** a role's bot is renamed from `<prefix>-<role>` to `<role>`
- **THEN** the inbox, token file, wake entry and admission of the role are unchanged, and a mention of the new login reaches the same inbox
Test: `tests/test_connections.py` (Identity)

#### Scenario: a session started from a definition with another name
- **WHEN** a session is started from an agent definition `worker` and named `worker-2`
- **THEN** its role is `worker-2`; an inbox named `worker` is not its inbox
Test: `tests/test_hooks.py` (RoleName)

### Requirement: A role's session is the one whose latest name is the role
The session a role resolves to — for a resume, for the directory a resume runs in, and for any other lookup of a closed session by role — SHALL be the newest session whose latest name is the role.
A session that once carried the role's name and was renamed since MUST NOT be the role's session; a role with no such session is the "nobody to wake" case.
A transcript SHALL NOT be read whole to find the latest name.

#### Scenario: a session renamed away from the role
- **WHEN** a session titled `ops` is renamed to `ops-old`, and no other session is titled `ops`
- **THEN** the role `ops` has no session: the owner gets the "nobody to wake" message with the start hint, and the renamed session is not resumed
Test: `tests/test_adapters.py` (Find)

#### Scenario: a resumed copy
- **WHEN** a session titled `ops` was resumed into a new session that is a copy of it, and both transcripts end with the title `ops`
- **THEN** the newer of the two is the role's session
Test: `tests/test_adapters.py` (Find)

#### Scenario: the directory of a renamed-away session
- **WHEN** the directory of role `ops` is looked up and only a renamed-away session carries the title `ops`
- **THEN** the lookup finds no directory and does not answer from a cache older than its lifetime
Test: `tests/test_connections.py` (SessionCwd)

### Requirement: The bridge reads a harness's stores in one place
Everything the bridge reads from Claude Code's directories — the transcript path of a session id, the title, the first working directory, the session registry, the tail of a transcript, the parse of the session list — SHALL be read by one module, which honours `CLAUDE_CONFIG_DIR`; no other module of the bridge locates a transcript or parses the session list.
Hooks SHALL read through that module and not through the adapter discovery finds, so that an adapter file cannot slow or break a hook.
The module reads the title incrementally with a cache, never the whole transcript on a tool call.

#### Scenario: one reader
- **WHEN** the bridge's sources are scanned for a glob over `projects/*/<id>.jsonl` or a read of `sessions/*.json`
- **THEN** only the one module has them
Test: `tests/test_adapters.py` (Seam.test_only_one_module_reads_the_claude_stores)

#### Scenario: another config directory
- **WHEN** `CLAUDE_CONFIG_DIR` points to another directory
- **THEN** the hooks' role lookup, the dispatcher's directory lookup and the last-action reader all read it
Test: `tests/test_hooks.py` (RoleName), `tests/test_activity.py`

### Requirement: The bundled adapters are documented and their behaviour is the reference
`docs/adapters.md` SHALL hold one section, "The bundled adapters, exactly", that describes each adapter shipped with the bridge method by method: the command line it builds, the directory it runs in, the stores it reads, what it answers in each case, what it never does, and how it refuses or fails.
That section is the single description of the bundled adapters; no other document restates it.
The bundled adapters are peers, shown in one table of methods by harness with the same rows for each; a cell either says what the method does or says "Absent" with what the dispatcher does without it, and the cells that do not say "Absent" SHALL name exactly the functions the adapter module defines among `wake`, `live`, `find`, `hint`, `sessions`, `nudge`.
The section SHALL state that the dispatcher has one code path for every harness and name any place where the code still departs from it.

#### Scenario: the documented methods equal the code
- **WHEN** the methods named in the tables of the section are compared with the interface functions each bundled module defines
- **THEN** they are equal, and an added or removed function with the documentation unchanged is a red test
Test: `tests/test_adapters.py` (BundledDocs.test_the_documented_methods_equal_the_code)

#### Scenario: a bundled adapter without a document section
- **WHEN** a module is added to the bundled adapters
- **THEN** the table has a column for it, and its absence is a red test
Test: `tests/test_adapters.py` (BundledDocs.test_every_bundled_adapter_has_a_column)
