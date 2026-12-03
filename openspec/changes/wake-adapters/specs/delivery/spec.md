## ADDED Requirements

### Requirement: A [harness adapter](../../../../../docs/glossary.md#adapter) owns the way its sessions launch

A harness [adapter](../../../../../docs/glossary.md#adapter) is named knowledge of one coding-agent harness: given a role name it returns the command that resumes that role's session (and the directory to run it in), and — only when the harness can say it — whether the session is live.
The dispatcher hands the entry's `model` and `args` and the count of unread events to the adapter, which maps them where its harness expects them (each harness names its model flag differently) and composes what the session is told to read — the adapter's own wake word, carried however that harness takes it: `claude` keeps today's bare `/inbox` launch line, the unread count rides in the words only of adapters whose wake word names it.
An adapter without liveness is fire-and-forget: the dispatcher relies on the session reading its inbox, and absence of liveness is a shape of a harness, not a failure.
A fire-and-forget launch is started detached: the dispatcher starts the command and does not await it or judge its exit code — the inbox cursor is the whole proof, and no launch timeout applies to it (the short timeout and its verdict stay with black-box `cmd` entries).
A detached launch reports only what is observable before the hand-off: the adapter pre-checks that its harness executable exists — its absence is an `adapter` wake failure of that role, named in the log — because enqueuing a transient unit whose process never starts reports success; after the hand-off the cursor verdict is the whole judge.
The streak counts launch failures, and one new cursor rule: for a harness that reports liveness today's rule holds — a resume that started and never read its inbox leaves the streak alone (only a failed launch counts); for a harness that cannot report liveness the cursor is the only evidence, so a detached `adapter` wake whose cursor did not move within the check window counts toward the streak as an `adapter` failure of that role.
The bridge SHALL bundle an adapter for every harness it ships support for: `claude` (the session registry and transcripts of Claude Code) and `codex` (the sessions recorded by that CLI, resumed with `codex exec resume`).
The bundled set is minimal and stays minimal: a launch a `cmd` entry can express is expressed by a `cmd` entry, and an adapter — bundled or third-party — earns its place only by the answers a `cmd` cannot give (liveness, resolution of the role's name, the adapter's own hint); a launch surface a person chooses (a tab manager, a remote shell) is that person's adapter, discovered exactly like any other — the bridge ships no surface preferences.
The adapter resolves the role to the harness's own session only through what the bridge itself recorded, not through the harness's memory: the `codex` adapter keeps its own map of role to session under the bridge's state directory, and a resume resolves through that map alone.
The map has two writers: an adapter resume keeps the entry it resolved through, and a codex session joins the map when it first speaks to the bridge through its hook — the hook names the session and the role.
A session that never spoke to the bridge has no entry in the map and is no session of that name for the bridge.
A codex session is recorded in the directory it was started in and a resume sees it only from that directory, so a codex entry pins it in its `args` (e.g. `-C <dir>`) — a resume with no pinned directory is reported as no session of that name, not as a guess.
When the map holds no session for the role, the role is reported the way an unlisted role is — the "nobody to wake" direct message carrying the adapter's hint as the start command — and resuming whatever the harness recorded last would wake somebody else's session.
Nudging a live session to its inbox is not owned here: that nudge is the bridge's support for the harness whose live sessions it can see, and a role of a fire-and-forget harness is treated as closed — its events wait for its own hooks or for the closed launch.
Adapters are discovered in order: `$AIMOST_ADAPTERS_DIR`, then `~/.config/aimost/adapters/`, then the bundled ones; a third-party adapter needs no base class and no version pin.
An adapter that fails to load or raises SHALL leave its role unwoken with a one-line reason in the dispatch log and MUST NOT stop the dispatcher or other roles; the failure counts toward the streak that "A streak of the same wake failure alerts the owner once" DMs the owner about.

#### Scenario: a harness the bridge never heard of
- **WHEN** a wake entry names an adapter importable only from `$AIMOST_ADAPTERS_DIR`
- **THEN** the role is woken by that adapter's command, and no bridge code changed for it
Test: `tests/test_adapters.py` (FixtureAdapter) — NEW

#### Scenario: a harness with no live-session list
- **WHEN** a `codex` role is closed and gets unread events
- **THEN** the dispatcher runs the resume command once and relies on the inbox read, not on a liveness check
Test: `tests/test_adapters.py` (CodexAdapter) — NEW

#### Scenario: the harness has a capability the bridge never anticipated
- **WHEN** an adapter module carries optional capabilities the dispatcher does not implement (a context budget, a sandbox placement, anything added after this requirement)
- **THEN** the dispatcher uses what it knows and the adapter still loads and wakes; a capability becomes dispatcher-visible only when a new requirement names it
Test: `tests/test_adapters.py` (FixtureAdapter) — NEW

#### Scenario: no codex session behind the role's name
- **WHEN** a `codex` role is closed and the adapter's map of role to session holds no session for that name — it was never resumed by the adapter and never spoke to the bridge through its hook — whatever the harness itself recorded
- **THEN** the role is not woken and the owner's "nobody to wake" DM carries the adapter's hint; the harness's most recent session is never resumed in its place
Test: `tests/test_adapters.py` (CodexAdapter) — NEW

#### Scenario: a detached launch that started but never read
- **WHEN** a fire-and-forget adapter's wake launched cleanly and the inbox cursor stayed put within the check window, attempt after attempt
- **THEN** each such wake is an `adapter` failure of that role toward the streak, while a NOT-read resume of a liveness harness (a `claude` resume included) still leaves the streak alone
Test: `tests/test_dispatch.py` (WakeAlert) — NEW

### Requirement: The wake registry belongs to the bridge and is written through its CLI

The entries the dispatcher may wake SHALL live in one registry owned by the bridge at `paths.wake_list()` (`$AIMOST_WAKE_LIST` overrides), holding per entry: `name` (required), `adapter`, `model`, `args`, `cmd`, `relaunch`; `args` and `cmd` are argv arrays, never shell strings; `relaunch` takes `on`, `off` or `warn` (absent = `warn`) and says what a closed role's session gets: `on` resumes it, `off` leaves its events waiting in silence, `warn` launches nothing and does not keep that silence quiet (the waking requirement owns the behavior).
The field is asked only of entries that can be resumed — those whose launch is an adapter reporting liveness; a `cmd` entry and an adapter with no liveness are woken by their very launch, so `relaunch` is never asked of them.
An entry's `cmd` takes the launch from any `adapter` it also names.
The role is the key — each role names its own adapter and its own launch arguments; the dispatcher holds no launch parameters of its own beyond the owner-wide session flags of the permissions requirement.
The registry file SHALL carry a schema `version` at its top level (this requirement introduces version 1; a file written without it is version 1); a reader SHALL load only versions it knows, and a file of a newer version SHALL stay entirely unloaded with a visible reason ("the registry is version N, this bridge reads up to M — update the bridge") rather than being read ahead (a newer file is beyond `aimost wake migrate`, which converts the old line format and never downgrades — pointing at it would be the half-configuration this paragraph exists to prevent).
The file layout is fixed here so the reader, the writer and the name-recovery scan below all speak one shape: entries are tables appended to a `[[entry]]` array of tables, and the schema `version` is a top-level key, never inside an entry — an entry that cannot be resumed (a `cmd`, an adapter with no liveness) simply carries no `relaunch` key:

```toml
version = 1

[[entry]]
name = "worker"
adapter = "claude"
relaunch = "on"

[[entry]]
name = "builder"
adapter = "codex"
args = ["-C", "/srv/builder"]

[[entry]]
name = "fetch"
cmd = ["ssh", "host", "fetch-inbox"]
```

The field set grows by addition within a version as behavior for a new field lands, and a reader encountering a field it does not know SHALL wake nothing for that entry and tell the owner why — silence over an unknown field is a half-configuration, not a compatibility; the dispatcher runs every few seconds, so such a telling is not a per-pass message: the ALERT line appears at most once an hour for the role, and the DM goes once per entry until the file's content changes — changed is decided by the content hash of the file, not by its mtime, which a touching writer resets for no reason.
A registry the bridge cannot read at all (a newer version, neither shape) is an owner-level failure, not a per-role one — there is no role or wake kind to hang the streak on: the dispatcher writes an ALERT line in the log and sends the owner one DM naming the file and the reason, through the connection's relay bot (there is no role here whose bot could speak), the ALERT and the DM returning only after the file's content changes — by hash, not by mtime.
The name recovery the session-mode derivation performs on such a file is not reading ahead: it interprets no fields beyond recovering `name = "…"` values that pass `NAME_RE` from either shape's syntax, and where that yields nothing the role derives as unlisted — with the visible wake-off reason telling the owner the file is why.
`aimost wake add|rm|show` SHALL be the only writer-facing interface, refusing a `name` outside `NAME_RE` (an entry that could never name an inbox is the silence this requirement bans), refusing an `--adapter` value the discovery order cannot resolve (a typo in the registry would wake that role nothing forever, and the writer knows now what the dispatcher would only learn as a streak of failures), and SHALL be able to write every field the registry holds — the black-box `cmd` included (an entry shape the spec keeps and the only writer cannot create is a contradiction that would drive writers back to raw edits) and `relaunch` through `wake add --relaunch on|off|warn`, which the writer refuses for a `cmd` entry and for an adapter the writer can resolve without liveness — their launch is the wake itself, so the question does not reach them, and not listing the role is what honestly says "never woken"; writing atomically (a replace, never a truncate-and-fill — the dispatcher reads this file every pass) and serialized on a lock file beside it (two writers, e.g. `wake add` racing `setup --fix`, must not lose one another); the file it writes is TOML, and a file that is not TOML yet (the line format written before this requirement) SHALL be read as those lines and wake its roles as today until migrated — as today within the gate below: what the gate stops waking is named there.
The two shapes are told apart before parsing: a file is the line shape only when every non-comment line matches `<name>`, `<name> --model <m>` with `<m>` any token, or `<name> cmd` followed by at least one word, and `name` passes `NAME_RE` — the gate checks nothing else, because a model is validated where values are written and read (`wake add` refuses one failing `MODEL_RE`, `wake migrate` drops it as today), while a `cmd` line with no command behind it is not a launch at all (today its `sh -c ""` exits 0 and logs a wake of nothing as a success).
Anything else (half-written TOML above all) is neither shape, wakes nobody, and names the path and number of the first offending line (a half-written TOML is the half-configuration this requirement exists to prevent).
This tightening is deliberate and visible: today's parser swallowed any line and ignored stray tokens, so a file holding a line like `role --bg` or an inline comment behind the name stops waking every role until the named line is fixed — the safety against a torn TOML read as lines is worth more than the permissiveness.
A file that is valid TOML is TOML even when it holds no entries.
A write through the CLI against a legacy file SHALL migrate it in place first, behind the lag check of `aimost setup --check`, and the check has one decidable reference: `install.unit_version` of the dispatch unit compared with this CLI's `__version__`.
While that comparison says the dispatch unit runs older code, and equally when it cannot say anything at all (no unit file, launchd, a dispatcher started by hand), the migration refuses and names `aimost setup --fix` — fail closed, because a migrated file under a reader the writer cannot prove current is worse than the legacy file, whose TOML lines the old parser reads as garbage roles while the real roles lose their listing (the lagging unit is a normal state this spec already admits, so the migration must not leave it behind, and a reader of unknown version is the same risk wearing a different coat).
Against a file of neither shape the write SHALL refuse, writing nothing and naming the offending line and the repair (fix that line, or retire the file and rebuild it with `aimost wake add` — the only sanctioned writer stays the only way in).
Against a valid TOML file of a newer `version` the writer SHALL refuse in that same form — write nothing, name the version and the repair (update the bridge): a writer that read such a file and wrote its own view back would silently downgrade it, dropping the fields of the version it was told not to read.
`aimost wake migrate` SHALL convert the old line format (bare name, `--model`, legacy `cmd` words) idempotently — a valid current-version TOML is a no-op, a newer version refuses — or refuse the whole conversion writing nothing and naming the line it cannot represent (a line in an admitted shape is always representable, a failing model dropping as today — so the refusal can only name a line the shape gate never admitted, in a file that already wakes nobody; the refusal names that line rather than promising a wake that has stopped, and entries are never silently dropped); several lines of one role convert as one entry, merging as today's parser merges them — the first `cmd` wins, the first `--model` passing `MODEL_RE` wins, a bare listing keeps the role listed — and a `--model` value failing `MODEL_RE` migrates dropped the way today's parser drops it, where `wake add` refuses such a value the way it refuses a name outside `NAME_RE` (an unvalidated model would reach `--model` where today it never does, breaking the "wakes as before" promise for exactly such a line).
The importer command `aimost migrate` (the `chat-*` histories) is not this converter and stays untouched by this change; a legacy wake file that importer brought into place migrates through the first write by the `wake` writer, as the writer paragraph above promises.
A legacy `cmd` carries shell text today, so `wake migrate` writes it as the `sh -c` argv that runs the same command under the same wake environment (`AIMOST_WAKE_ROLE`, `AIMOST_WAKE_COUNT`, `AIMOST_WAKE_PROMPT`, which every black-box `cmd` launch keeps receiving).
An entry naming neither `adapter` nor `cmd` SHALL wake through the bundled `claude` adapter — an entry written before this requirement wakes exactly as before.

#### Scenario: the writer is foreign code
- **WHEN** any harness tooling registers a role with `aimost wake add`
- **THEN** the dispatcher wakes it on the next pass, reading only its own registry
Test: `tests/test_wake_registry.py` (CliWriter) — NEW

#### Scenario: a value carries shell metacharacters
- **WHEN** an entry's `args` or `cmd` holds an element containing `; rm` or a quote (the fields carry no validator; a `name` or `model` with such text is refused by the writer instead)
- **THEN** that element reaches the launch as one argv element, unexecuted
Test: `tests/test_wake_registry.py` (ArgvSafety) — NEW

#### Scenario: the registry is newer than the bridge
- **WHEN** the file says `version = 2` and the bridge reads version 1
- **THEN** no role is woken from it and the owner sees the version and the hint; a file with no version key reads as version 1
Test: `tests/test_wake_registry.py` (Versioning) — NEW

#### Scenario: the writer meets a newer registry
- **WHEN** `wake add` runs against a valid TOML file that says `version = 2`
- **THEN** the write refuses, nothing is written, and the message names the version and the repair (update the bridge) — no silent downgrade
Test: `tests/test_wake_registry.py` (Versioning) — NEW

#### Scenario: the writer refuses what could never wake
- **WHEN** `wake add` is given a name outside `NAME_RE` or an `--adapter` the discovery order cannot resolve
- **THEN** the write refuses naming the reason and writes nothing
Test: `tests/test_wake_registry.py` (CliWriter) — NEW

#### Scenario: two writers on one registry
- **WHEN** `wake add` races another writer of the same file (e.g. `setup --fix`)
- **THEN** both entries land: the writers serialize on the lock file beside the registry and each write is an atomic replace, so a reader never sees a half-written file and a writer never loses another
Test: `tests/test_wake_registry.py` (CliWriter) — NEW

#### Scenario: two roles of one harness launch differently
- **WHEN** one role's entry carries `args = ["--permission-mode", "acceptEdits"]` and another's carries none
- **THEN** the first role resumes with those elements in its launch and the second without them
Test: `tests/test_wake_registry.py` (PerRoleArgs) — NEW

#### Scenario: reviving a closed session is the owner's promise
- **WHEN** `wake add <role> --relaunch off` registers a role for the `claude` adapter, another add registers a second role with no such flag, and a third names the bundled `codex` adapter with `--relaunch on`
- **THEN** the first entry carries `relaunch = "off"` (named by `wake show`), the second carries no value and reads as `warn`, `wake migrate` stamps `relaunch = "on"` on every entry it converts from the legacy lines except a `cmd` one — a converted `cmd` entry is never asked the question and gets no `relaunch` key (that is what the line's listing means today for entries that can be resumed, and a migration stamps meaning, not a default) — and the codex add refuses `--relaunch`: its launch is the wake itself
Test: `tests/test_wake_registry.py` (CliWriter) — NEW

#### Scenario: the old lines are not migrated yet
- **WHEN** the registry file is still the line format (passing the shape gate above), and a role with unread events is listed in it
- **THEN** the role wakes as today; the first `aimost wake add` migrates the file in place, keeping every entry's meaning, including a legacy `cmd`'s shell text under `sh -c`
Test: `tests/test_wake_registry.py` (LegacyFormat) — NEW

## MODIFIED Requirements

### Requirement: Codex uses the same inboxes
For Codex (hook input with `turn_id`) the role name SHALL come from `AIMOST_ROLE`, and the inbox SHALL be handed over at the start of the turn (UserPromptSubmit) and at its end (Stop).

An agent outside Claude Code SHALL be woken through the wake registry: by a [harness adapter](../../../../../docs/glossary.md#adapter) that names its harness — the bundled `codex` one — or by its own `cmd` entry (which gets the role, the number of events and a prompt) where the bridge ships no adapter for the harness.
Where the hook format differs (PostToolUse in Codex) events MUST NOT be swallowed silently.

#### Scenario: a Codex turn starts
- **WHEN** a role runs on Codex and starts a turn
- **THEN** unread inbox events are part of the turn's context
Test: `tests/test_hooks.py` (InboxHook: codex, ConfirmGuard: codex), `tests/test_dispatch.py` (OwnCommand)

### Requirement: Setup checks and fixes the first-run chain
`aimost setup --check` SHALL verify the first-run chain of the bridge on this machine and print one line per failure, each naming the command that fixes it: the plugin installed and enabled in Claude Code and at its newest cache version; each running bridge service started from the same code the plugin cache points at; the role admitted in `SESSIONS` and listed in the wake registry; the role's session settings accepting inbound messages (`crossSessionInbound`).
`--check` SHALL also name it when the registry is written in a shape the running dispatcher cannot read (a migrated file under lagging code — exactly the state the registry requirement refuses to create at write time, which a later unit or cache rollback recreates), with `aimost setup --fix` as the repair.
The comparison has the registry requirement's reference — `install.unit_version` of the dispatch unit against `__version__` — and the shape the running dispatcher cannot read has a fixed floor: the first release whose dispatcher reads a TOML registry, named in the check code as the constant `TOML_REGISTRY_FIRST_RELEASE` (the release that ships this change), not re-derived at run time; where the unit's version is unknown (no unit, launchd, a hand-run dispatcher) `--check` says it cannot tell rather than guessing.
`aimost setup --fix` SHALL perform the idempotent half — rewrite a lagging service unit to the current code line and restart it, and add a missing wake-registry entry through the same write as `aimost wake add` (the registry keeps exactly one writer) — and then print what it MUST NOT do for the person (writing Claude Code settings, the connection file, the bot token, server-side registration) as the exact commands to run.

#### Scenario: the units lag behind the plugin
- **WHEN** a service unit runs `PYTHONPATH` of an older release than the plugin cache
- **THEN** `--check` names the mismatch and `aimost setup --fix` rewrites the unit and restarts the service, once more `--check` passes
Test: `tests/test_setup.py` (a stale unit fixture)

#### Scenario: a wake word nobody ships
- **WHEN** `--check` runs on a machine without the plugin, or enabled but older than its cache
- **THEN** the failure line names the plugin install or update command
Test: `tests/test_setup.py` (a bare-install fixture)

#### Scenario: the session holds inbound messages
- **WHEN** the role's session settings leave inbound messages for a person to review
- **THEN** `--check` says so and names `crossSessionInbound` and the file to set it in; `--fix` does not write there
Test: `tests/test_setup.py` (a settings fixture)

#### Scenario: what fix refuses to do
- **WHEN** the role has no connection or no wake-registry entry
- **THEN** `--fix` adds the registry entry and prints the connection step as the exact command, touching no token and no connection file
Test: `tests/test_setup.py`

### Requirement: Waking an idle or closed session
The dispatcher SHALL wake a live idle session with an inter-session message "N in inbox — /inbox"; leave a busy one alone if its transcript changed recently, otherwise wake it as idle; resume a closed role listed in the wake registry with the launch its entry resolves to — the named adapter's command, the adapter `claude` when the entry names none, or the entry's own `cmd` when it carries one — and a closed role is launched only as its entry's `relaunch` allows: `on` resumes as just said; `off` never launches — the unread events wait in the inbox, a live session of the role is still nudged, the log names the leave-alone once an hour (today's rhythm of the `cli` mode note), and the "nobody to wake" telling is not spoken, the owner having chosen this silence; `warn` — what an absent value means — launches nothing and does not keep that silence quiet: the owner is told with the same start hint as the "nobody to wake" DM, on its own stated rhythm — one direct message per batch of new events, never repeated by a timer (the unlisted role's note, not a listed role's timer repeat: a role whose relaunch stands at `warn` inherits the telling, not the 15-minute floor) — so a closed role teaches its owner the knob instead of leaving them to an evening of nothing.
The default is a cost decision: a resume spends the role's model on every stray message, and automation that costs is the owner's explicit promise, never a gift of the system.
The dispatcher MUST NOT wake a session that waits for a person (a permission prompt), and MUST NOT wake one session more often than once in 2 minutes.
Which sessions are live — and which wait for a person — is what the registry and the adapters can tell: the permission-prompt guard holds where liveness can tell the two apart, and for a role nobody can report on (a fire-and-forget harness, a black-box `cmd`) the wake-rate throttle is the whole bound.
One harness being silent does not gate the rest, and an unanswered query is not a closed session: when a liveness query fails this pass, that harness's roles are left alone this pass — resuming one that is live or waiting for a person is exactly what this requirement forbids, and a transient failure of the query must not gamble with it — while the pass proceeds for the roles whose launch needs no liveness (a `cmd`, an adapter that has none at all).
"Left alone" speaks of the closed launch only: the live-session paths (the message nudge, the busy check) read that same liveness answer and, without it, simply have no live list to act on — they behave as today.
Roles of a harness that cannot report liveness ever are the ones treated closed and bound by the throttle.
A launch of a harness without liveness is once per event batch — it is not repeated by timer while the inbox stays unread (the 15-minute floor presumes a harness that can say it ended).

#### Scenario: one harness goes silent, the rest are woken
- **WHEN** the live-session query of one harness does not answer this pass while a `cmd` entry and a fire-and-forget adapter's role both have unread events
- **THEN** that harness's roles wait for the next pass — never resumed blind — while the `cmd` and fire-and-forget wakes go on running; the pass does not abort
Test: `tests/test_dispatch.py` (Wake) — NEW

#### Scenario: a session ended with unread events
- **WHEN** a session of a harness that can report its end has ended, its inbox has unread events, nothing new arrives (a fire-and-forget role is covered by the once-per-batch rule above, not by this floor)
- **THEN** it is resumed with the entry's adapter command; a repeated resume — not more often than every 15 minutes
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: "busy" after the turn ended
- **WHEN** `claude agents` shows the session busy, but its transcript has been silent for more than 2 minutes
- **THEN** the session is woken by a message
Test: `tests/test_dispatch.py` (Wake: busy), `tests/test_turn_origin.py` (TurnEnded)

#### Scenario: a closed role that refused its relaunch
- **WHEN** unread events arrive for a listed role whose session has ended, one entry setting `relaunch = "off"`, another leaving the value absent
- **THEN** neither is launched: the `off` role waits in silence (a log line at most once an hour, no DM), the absent one earns the "nobody to wake" DM with the start hint; the same role, live and idle, is nudged by message exactly as any other
Test: `tests/test_dispatch.py` (Wake) — NEW

### Requirement: A resumed session is the same session, with the owner's permissions
The dispatcher SHALL hand the owner's session flags (`AIMOST_WAKE_ARGS`, empty by default) to the adapter that builds a closed launch: they are flags for the harness they were written for, so an adapter of a claude-family harness passes them through verbatim, while the bundled `codex` adapter applies none of them and logs the drop once — a foreign flag would kill a fire-and-forget launch whose exit nobody ever sees, the quietest silence this change knows.
For the `claude -p` messenger of an idle wake the flags, and the `--settings` file that `AIMOST_WAKE_SETTINGS` resolves for the role, apply as today — resolved by the bridge's own Claude Code support; the wake then runs on the provider the role's own sessions live on, not on whatever subscription the dispatcher's environment happens to pick.
A resumed session SHALL run in its own directory, under its own name.
The dispatcher MUST NOT start a second copy of a live session — as the adapter says; a harness the adapter cannot report on (fire-and-forget) and a black-box `cmd` entry carry no liveness, the dispatcher has no way to know, and the throttle is the only bound — for such a role an overlapping launch is an accepted consequence of the harness's shape, not a violation of this MUST NOT, and the wake log's cursor verdict is how the owner learns of it.
When there is nothing to wake and the entry does not keep the role closed at `relaunch = "off"` (above), it SHALL tell the owner in a direct message "nobody to wake" with the command to start the role (the adapter's own start hint; `AIMOST_WAKE_HINT`, when set, overrides any adapter hint — the owner's words about starting win, as today), instead of waking into the void.

#### Scenario: the role is not in the wake registry
- **WHEN** a closed role has unread events, and it is not listed
- **THEN** the owner gets "nobody to wake" with the start command in a direct message
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the role lives on another provider and is idle
- **WHEN** `AIMOST_WAKE_ARGS` carries a provider's `--settings` (or `AIMOST_WAKE_SETTINGS` resolves one for the role) and the dispatcher wakes an idle session by message
- **THEN** the `claude -p` launch carries those flags, and the wake is not billed to the dispatcher's own subscription
Test: `tests/test_dispatch.py` (Wake.test_idle_wake_is_provider_aware_too)

### Requirement: A streak of the same wake failure alerts the owner once
A single wake failure is ordinary and stays in the log.
When the same kind of wake (`-p`, resume, own command, adapter) fails for the same role `AIMOST_WAKE_ALERT_N` times in a row (5 by default, counted across dispatcher restarts) with no success between, the dispatcher SHALL log an `ALERT` line naming role, kind and streak, and post the owner one direct message from the role's bot; the same kind SHALL NOT re-alert sooner than `AIMOST_WAKE_ALERT_COOLDOWN_S` (3600 s).
A successful wake of that kind SHALL reset the streak.
Failing to post the alert MUST NOT stop the dispatcher.
A wake an adapter could not build (it failed to load, or raised) is an `adapter` failure; a role the adapter cannot resolve is not a failure — it is the "nobody to wake" case.

#### Scenario: the provider is down for the messenger
- **WHEN** the `-p` wake fails five passes in a row for a role with unread events
- **THEN** an `ALERT` line names the role, `-p` and the streak, and the owner gets one DM from the role's bot
- **AND** the sixth failure adds no message before the cooldown, while a success clears the streak
Test: `tests/test_dispatch.py` (WakeAlert)

#### Scenario: an adapter nobody can load
- **WHEN** a role's entry names an adapter that fails to import, wake attempt after wake attempt
- **THEN** the ALERT line names the kind `adapter` and the one-line reason, and the owner gets one DM
Test: `tests/test_dispatch.py` (WakeAlert) — NEW

### Requirement: Session mode — chat or cli
A session's mode SHALL be `chat` (the inbox wakes it and delivers mid-turn, questions go to chat), `cli` (cut off from the inbox: never woken, events wait for `/inbox` typed by the owner, questions in the terminal), or `auto` — no label.
In `auto` delivery SHALL follow the derived mode (`chat` if the role is named in the wake registry or has its own bot, otherwise `cli`), and a blocking question SHALL go where the owner spoke last (authority spec).
Mode derivation needs only the name: when a registry is present but cannot be resolved into entries (a newer `version`, damage), a name a line-level scan of the file recovers in either shape's name syntax keeps its role in `chat` — a half-broken registry MUST NOT silently re-label roles to `cli`, which would change receipts and hook behavior along with waking; a damage so complete that no name is recoverable is indistinguishable from an unlisted role and derives as one, and the visible wake-off reason naming the file is what tells the owner that happened.
An explicit label (`aimost inbox mode <role> chat|cli`) SHALL win; `aimost inbox mode <role> auto` SHALL remove it.
A role, background or Codex session SHALL label itself `chat` on its first event if unlabelled (`--if-unset`); a launch MUST NOT override an explicit label.
In `cli` mode the dispatcher MUST NOT wake the session, the delivery hook MUST NOT deliver on PostToolUse nor block Stop and SHALL show the owner "📬 N new in inbox — /inbox"; `aimost inbox put` SHALL store the event and tell the sender the session answers on `/inbox`; the bridge SHALL react ⌨️ instead of 📬.
The peer guard MUST act in `cli` as in `chat`.

#### Scenario: a session started by hand
- **WHEN** the owner starts `claude`, names the session `foo`, it has no bot and is not named in the wake registry
- **THEN** `aimost inbox mode foo` prints `cli (auto: default)`; no wake-ups
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role with a bot
- **WHEN** `foo` has its own bot and no label
- **THEN** `aimost inbox mode foo` prints `chat (auto: own bot; questions where the owner spoke last …)` — the first word stays the delivery mode, callers read it
NEW. Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: another session writes to a cli session
- **WHEN** a session calls `aimost inbox put foo --from hash "…"`, and `foo` is in `cli`
- **THEN** the event is stored, the sender sees "foo is in CLI mode — it answers when its owner runs /inbox", exit 0
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: the registry is broken, the role keeps its shape
- **WHEN** the registry file cannot be resolved into entries and `foo` was named in it
- **THEN** `foo` still derives `chat`, and the wake-off reason reaches the owner the registry requirement says
Test: `tests/test_inbox.py` (SessionMode) — NEW

### Requirement: The wake log records reading, not launching
The wake log SHALL record whether the inbox cursor moved ("read / NOT read within N s").
The exit code of a wake MUST NOT count as success; the dispatcher MUST NOT retry a failed wake by itself.
When a **message** wake did not land, the log line SHALL name the receiver's inbound-message review (`crossSessionInbound`) as the first suspect and say what clears it (the receiver accepts inbound messages, or runs in the sender's permission mode class): a held inbound message is neither delivered nor refused, and without the hint the operator debugs the transport instead of one setting.
An `adapter` wake checks the cursor the same way and carries the bare line of a resume — a detached fire-and-forget launch has no exit to judge by, and the cursor is the whole verdict.

#### Scenario: the wake did not land
- **WHEN** a session was woken, and its inbox cursor did not move within the check window
- **THEN** the log says "NOT read within N s", no retry
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the receiver holds the wake for review
- **WHEN** a message wake went to a session whose Claude Code settings hold inbound inter-session messages for a person
- **THEN** the "did not land" line names `crossSessionInbound` and how to clear it; resume, adapter and command wakes keep the bare line (there is no inbound message to hold there); no retry
Test: `tests/test_dispatch.py` (Wake) — NEW
