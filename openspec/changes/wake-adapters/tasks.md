# Tasks — wake adapters and the registry

## 1. The registry: one file, one writer interface

- [ ] Read and write the registry as TOML at `paths.wake_list()` (`$AIMOST_WAKE_LIST` still overrides); entries keep the `version` (top-level, written by the CLI, absent = 1) and the `name` / `adapter` / `model` / `args` / `cmd` / `relaunch` fields of the spec (`relaunch` is `on`|`off`|`warn`, absent = `warn`, asked only of resumable entries), with `args` and `cmd` as argv arrays; a newer `version` unloads the whole file with a visible reason.
- [ ] Tell the two shapes apart before parsing: a file is the legacy line shape only when every non-comment line matches `<name>`, `<name> --model <m>` with `<m>` any token, or `<name> cmd` followed by at least one word, with `name` passing `NAME_RE` (the gate checks no model — validated by `wake add` and `wake migrate` downstream; a `cmd` line with no command is not a launch: today its `sh -c ""` logs a successful wake of nothing) — read such a file as lines (wakes as today); treat anything else (half-written TOML included) as neither shape: wake nobody, name the first offending `path:line` (the gate is tighter than today's parser, which swallowed stray tokens — such lines stop waking until fixed).
- [ ] `mode_of` reads names from either shape: scanning lines for name syntax where the file does not parse, interpreting nothing beyond `name = "…"` values that pass `NAME_RE` where the file will not load.
- [ ] Add `aimost wake add|rm|show` as the only writer-facing interface: `--adapter`, `--model`, repeatable `--args` and repeatable `--cmd`, `--relaunch on|off|warn` (refused for a `cmd` entry and for an adapter the writer resolves without `live` — their launch is the wake itself), all passed through as argv elements, never shell strings — the CLI must reach every field the registry holds, the black-box `cmd` and `relaunch` included; refuse a `name` outside `NAME_RE` and an `--adapter` the discovery order cannot resolve (a typo would wake the role nothing forever); refuse the write against a valid TOML file of a newer `version` too (no silent downgrade — same refusal form as neither-shape, naming the version and the update); write by atomic replace, serialized on the lock file, and migrate a legacy file in place before its first write.
- [ ] Sequence the migration behind the `setup --check` lag check, whose reference is `install.unit_version` of the dispatch unit against the CLI `__version__`: while that says the unit is older, or cannot say anything at all (no unit file, launchd, a hand-run dispatcher), the migration refuses naming `aimost setup --fix` (fail closed — a lagging or unknown reader parses the migrated TOML into garbage roles); refuse to write anything against a neither-shape file, naming the offending line and the repair; a raw file edit stays reader-side only.
- [ ] Add `aimost wake migrate` converting the old line format (bare name, `--model`, legacy `cmd` words) idempotently (a current-version TOML is a no-op, a newer version refuses), stamping `relaunch = "on"` on every entry it converts except a `cmd` one (the line's listing means relaunching for entries that can be resumed, and a migration stamps meaning, not a default; a converted `cmd` entry is never asked and carries no `relaunch`); carry a legacy `cmd` verbatim under `["sh","-c",…]` (the wake env `AIMOST_WAKE_ROLE`/`COUNT`/ `PROMPT` stays handed to every black-box launch); refuse the whole conversion and write nothing when any line cannot be represented.
  The `aimost migrate` importer of the `chat-*` files stays untouched; a legacy wake file it imported migrates with the first `wake` write.
- [ ] Merge several lines of one role into one entry as today's parser merges them (first `cmd` wins, first `--model` passing `MODEL_RE` wins, a bare listing keeps the role listed); a failing model migrates dropped as today's parser drops it, and `wake add` refuses it.
- [ ] Make `inbox.mode_of` and `firstrun` read and write the registry, not lines; `firstrun`'s `--check` names a registry written in a shape the running dispatcher cannot read (`--fix` restarts it onto current code; the TOML floor is a named constant — `TOML_REGISTRY_FIRST_RELEASE`, the release that ships the TOML reader — and an unknown unit version is reported as unknown, not guessed).
- [ ] Let a reader error on the registry reach the owner the way a broken adapter does — unwake with a reason, no silent stop.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_wake_registry -v` — the check must catch:

- argv safety: an `args` or `cmd` element carrying `; rm` or a quote reaches the launch as one argv element, unexecuted (a `name` or `model` with such text never gets in — refused).
- the writer refuses a `name` outside `NAME_RE`, an unresolvable `--adapter`, and a valid TOML file of a newer `version`, each time writing nothing.
- two writers do not lose each other: `wake add` racing `setup --fix` leaves both entries, the file replaced atomically under the lock.
- migration is idempotent and stamps the version.
- a bare entry resolves to the claude adapter; an entry carrying an unknown field is not woken and the owner gets the reason (ALERT line at most once an hour, DM once per entry until the file's content hash changes).
- a newer version unloads the file with the version-and-hint message.
- the legacy line file wakes as today and the first `wake add` migrates it, a legacy `cmd` landing under `sh -c` with its shell text intact; duplicate role lines migrate to one entry with the cmd and the first valid model.
- a `MODEL_RE`-failing model is rejected by `wake add` and dropped by `wake migrate`.
- a registry that is neither shape wakes nobody, names the offending `path:line`, keeps its scan-recoverable names in `chat` mode, and refuses a CLI write naming the repair.
- a migration write is blocked by a lagging dispatch unit — and by one whose version cannot be determined (no unit file: fail closed).
- `--check` says it cannot tell when the unit's version is unknown (launchd, no unit file), rather than guessing.
- a `<role> cmd` line with no command behind it fails the shape gate and stops the migration, not a `sh -c ""` "success".
- an unreadable registry alerts once — an ALERT log line and one owner DM per changed file content (decided by hash, not mtime), the DM through the relay bot.
- `wake add --cmd` writes a black-box entry as argv elements; `--relaunch` writes its value and is refused for a `cmd` and a `codex` entry while an absent value reads as `warn`; `wake migrate` stamps `relaunch = "on"` on converted entries but a `cmd` one; `--check` names a registry the running unit cannot read.

## 2. Adapters: interface, discovery, the two bundled ones

- [ ] Add `src/aimost/adapters/` with the duck-typed interface: `NAME`, `MODEL_FLAG`, `wake(name, *, model, args, flags, unread) -> argv and cwd`, where `flags` carries the owner's `AIMOST_WAKE_ARGS` and the role's resolved `--settings` (the bundled `codex` adapter applies neither and logs the drop once); the adapter composes the launch text itself — its own wake word: the bare `/inbox` exactly as today, the unread count only where the wake word names it; optional `live(name)`, `find(name)`, `hint(name)`.
- [ ] Discover adapters in order: `$AIMOST_ADAPTERS_DIR` → `~/.config/aimost/adapters/` → bundled.
- [ ] Move today's Claude mechanics (session registry print, `--bg --resume`, transcript cwd scan, provider flags, the start hint) into the bundled `claude` adapter unchanged in behavior — only the default hint's words about the wake list become `aimost wake add <role>` (the bridge's own DM must not teach what this change bans).
- [ ] Add the bundled `codex` adapter: keep the adapter's own map of role to session under the bridge's state directory, written by two — a resume it launches keeps the entry, and a codex session joins the map when it first speaks to the bridge through its hook, which names the session and the role — and launch `codex exec resume <session> <prompt>` detached resolving through that map alone — fire-and-forget is started, not awaited (no exit-code verdict, no launch timeout; the inbox cursor is the proof); a session that never spoke to the bridge has no entry in the map and is no session of that name; the session directory comes pinned in the entry's `args` (e.g. `-C <dir>`) — with none pinned the role reports no session of its name; where the map holds no session for the role, report the "nobody to wake" DM with its hint as the start command — never the harness's most recent session (`--last` is a stranger's session).
- [ ] Pre-check the harness binary in the adapter — the only synchronous failure a transient-unit launch can report, since enqueuing a unit whose process never starts exits 0; a NOT-read fire-and-forget `adapter` wake counts as its failure toward the streak, a new feed (one that merely dies later is never seen; fire-and-forget only feeds the streak by cursor — a liveness harness's NOT-read resume never does).
- [ ] No liveness for codex; map `--model` to the harness's own override.
- [ ] A module that fails to import or raises marks its role unwake with a one-line reason in the dispatch log, must not affect other roles or the dispatcher loop, and feeds the wake-failure streak alert.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_adapters tests.test_dispatch -v` — the check must catch:

- a fixture adapter loaded from `AIMOST_ADAPTERS_DIR` wakes without core changes.
- a broken adapter unwakes only its role.
- an unresolved codex role unwakes with the hint and resumes nothing: the adapter resumes only a session in its own map — a session that never spoke to the bridge and was never resumed stays absent from it.
- a missing codex binary unwakes with a streak-visible `adapter` failure.
- a fire-and-forget `adapter` wake whose cursor never moves feeds the streak; a liveness harness's NOT-read resume never does.
- a codex role resolves through the map to the session its hook named: a session that first spoke to the bridge through its hook resumes; a silent one (never hooked, never resumed) reports no session of that name.

## 3. The dispatcher keeps policy only

- [ ] Rewire the closed-wake path to resolve an entry to an adapter command (or a black-box `cmd`) and execute it in today's hygiene: the memory cap where systemd exists (a detached launch cannot ride `systemd-run --scope`, which stays attached to the dispatcher, so it runs as a transient unit with the same `MemoryMax`); the wake log's "read / NOT read"; the 15-minute resume floor; the 2-minute message floor; the permission-prompt guard; the "nobody to wake" hint now asked of the adapter.
- [ ] Honor `relaunch`: an entry resolving to `relaunch = "off"` is never launched — its live session is nudged as any other, when closed nothing runs, the "nobody to wake" hint is not asked, and the log names the leave-alone once an hour; a `warn` (absent) value adds to that only the owner DM with the start hint — one DM per batch of new events, never repeated by a timer (the unlisted role's note, not a listed role's timer repeat).
- [ ] Stop treating the live-session list as a global gate: when `claude agents --json` does not answer, Claude roles are left alone this pass — never resumed blind, that is what keeps live and waiting sessions safe — while `cmd` and other-adapter wakes (which never consulted it) go on running; the pass must not abort.
- [ ] Keep the two floors apart in the wake state: the 15-minute resume floor is for harnesses that report their end; fire-and-forget roles re-fire only per event batch.
- [ ] Remove the closed-launch mechanics from `dispatch.py` — the `customTitle` scan that finds the session to resume and the transcript cwd scan (they move to the `claude` adapter).
- [ ] Keep the message nudge of a live session — the `claude -p` messenger, the busy-path transcript reads and the `crossSessionInbound` hint — in `dispatch.py` as the bridge's Claude Code support (named as such in the module docstring); this change owns the closed launch, not the nudge.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -v` — the check must catch:

- the full unit set green; `grep -n "customTitle" src/aimost/dispatch.py` is empty.
- the busy-path wake tests still pass.
- a closed `relaunch = "off"` role launches nothing and DMs nobody, an absent value warns the owner instead (once per event batch, not by timer), and a live session is still nudged.
- a silent live-session query leaves only that harness's roles for the pass: a `cmd` and a fire-and-forget wake still run, the pass does not abort, and no Claude role is resumed blind.

## 4. Docs and the seam test

- [ ] Write `docs/adapters.md`: the interface, the two bundled adapters and why the bundled set stays minimal, the registry format, one worked third-party example — and let that example be a launch of a chosen surface (resuming into a tmux tab), the first question the doc will be asked.
- [ ] Link the glossary term from the docs and the spec.
- [ ] The repo test of task 2 (fixture adapter through `AIMOST_ADAPTERS_DIR`) is the executable proof of the seam — reference it from the doc.

Verify: `python3 -m unittest tests.test_glossary tests.test_openspec_shape -v`
