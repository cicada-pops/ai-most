# Tasks — wake adapters and the registry

## 1. The registry: one file, one writer interface

Read and write the registry as TOML at `paths.wake_list()` (`$AIMOST_WAKE_LIST` still overrides); entries keep the
`version` (top-level, written by the CLI, absent = 1) and the
`name` / `adapter` / `model` / `args` / `cmd` / `relaunch` fields of the spec (`relaunch` is `on`|`off`|`warn`,
absent = `warn`, asked only of resumable entries), with `args` and
`cmd` as argv arrays; a newer `version` unloads the whole file with a visible reason. A file is the legacy line
shape only when
every non-comment line matches `<name>`, `<name> --model <m>` or `<name> cmd …` with `name` passing `NAME_RE` —
read such a file as lines (wakes as today), and treat anything else (half-written TOML included) as neither
shape: wake nobody, name the first offending `path:line` (the gate is tighter than today's parser, which swallowed
stray tokens — such lines stop waking until fixed); `mode_of` reads names from either shape, scanning lines for
name syntax where the file does not parse, interpreting nothing beyond `name = "…"` values that pass `NAME_RE`
where the file will not load. Add `aimost wake add|rm|show` as the only writer-facing interface (`--adapter`,
`--model`, repeatable `--args` and repeatable `--cmd`, `--relaunch on|off|warn` (refused for a `cmd` entry and for an
adapter the writer resolves without `live` — their launch is the wake itself), all passed through as argv
elements, never shell strings —
the CLI must reach every field the registry holds, the black-box `cmd` and `relaunch` included), writing by atomic
replace and migrating a legacy file in place before its
first write — behind the `setup --check` lag check: while the dispatch unit runs older code the migration
refuses naming `aimost setup --fix`, because a lagging reader parses the migrated TOML into garbage roles —
and refusing to write anything against a neither-shape file, naming the offending line and the
repair; a raw file edit stays reader-side only. Teach `aimost migrate` to convert the old line format
(bare name, `--model`, legacy `cmd` words) idempotently (a current-version TOML is a no-op, a newer version
refuses), stamping `relaunch = "on"` on every entry it converts (the line's listing means relaunching today, and
a migration stamps meaning, not a default), the legacy `cmd` carried verbatim under `["sh","-c",…]`
(the wake env `AIMOST_WAKE_ROLE`/`COUNT`/`PROMPT` stays handed to every black-box launch), refusing the whole
conversion and writing nothing when any line cannot be represented; several lines of one role merge into one
entry as today's parser merges them (first `cmd` wins, first `--model` passing `MODEL_RE` wins, a bare listing
keeps the role listed), a failing model migrates dropped as today's parser drops it and `wake add` refuses it;
`inbox.mode_of` and `firstrun` read and write the registry, not lines; `firstrun`'s `--check` names a registry
written in a shape the running dispatcher cannot read (`--fix` restarts it onto current code). A reader
error on the registry must reach the owner the way a broken adapter does — unwake with a reason, no silent stop.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_wake_registry -v` (argv safety: a name carrying a shell
metacharacter never executes; migration is idempotent and stamps the version; a bare entry resolves to the claude
adapter; an entry carrying an unknown field is not woken and the owner gets the reason; a newer version unloads the
file with the version-and-hint message; the legacy line file wakes as today and the first `wake add` migrates it,
a legacy `cmd` landing under `sh -c` with its shell text intact; duplicate role lines migrating to one entry with
the cmd and the first valid model; a `MODEL_RE`-failing model rejected by `wake add` and dropped by `migrate`; a
registry that is neither shape wakes nobody, names the offending `path:line`, keeps its scan-recoverable names in
`chat` mode, and refuses a CLI write naming the repair; a migration write blocked by a lagging dispatch unit;
an unreadable registry alerts once — an ALERT log line and one owner DM per unchanged file; `wake add --cmd`
writes a black-box entry as argv elements, `--relaunch` writes its value and is refused for a `cmd` and a `codex`
entry while an absent value reads as `warn`, `migrate` stamps `relaunch = "on"` on converted lines, and `--check`
names a registry the running unit cannot read)

## 2. Adapters: interface, discovery, the two bundled ones

Add `src/aimost/adapters/` with the duck-typed interface (`NAME`, `MODEL_FLAG`, `wake(name, *, model, args, flags, unread) -> argv and cwd`,
where `flags` carries the owner's `AIMOST_WAKE_ARGS` and the role's resolved `--settings` (the bundled `codex`
adapter applies neither and logs the drop once), and the adapter composes the launch text itself — its own wake
word: the bare `/inbox` exactly as today, the unread count only where the wake word names it; optional
`live(name)`, optional `find(name)`, optional `hint(name)`); discovery order
`$AIMOST_ADAPTERS_DIR` →
`~/.config/aimost/adapters/` → bundled. Move today's Claude mechanics (session registry print, `--bg --resume`,
transcript cwd scan, provider flags, the start hint) into the bundled `claude` adapter unchanged in behavior
(only the default hint's words about the wake list become `aimost wake add <role>` — the bridge's own DM must not
teach what this change bans). Add
the bundled `codex` adapter: it resolves the role to the harness's session recorded under that name and launches
`codex exec resume <session> <prompt>` detached (fire-and-forget is started, not awaited — no exit-code verdict,
no launch timeout; the inbox cursor is the proof; the session directory comes pinned in the entry's `args`
(e.g. `-C <dir>`) — with none pinned the role reports no session of its name), and where no session carries the
role's name it reports the "nobody to wake" DM with its hint as the start command —
never the harness's most recent session (`--last` is a stranger's session); the adapter pre-checks its harness
binary — the only synchronous failure a transient-unit launch can report, since enqueuing a unit whose process
never starts exits 0 — and a NOT-read adapter wake counts as its failure toward the streak, one that merely dies
later is never seen; no liveness,
`--model` mapped to the harness's own
override. A module that fails to import or raises marks its role unwake with a one-line reason in the dispatch log
and must not affect other roles or the dispatcher loop; the failure feeds the wake-failure streak alert.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_adapters tests.test_dispatch -v` (a fixture adapter loaded from
`AIMOST_ADAPTERS_DIR` wakes without core changes; a broken adapter unwakes only its role; an unresolved codex role
unwakes with the hint and resumes nothing; a missing codex binary unwakes with a streak-visible `adapter` failure)

## 3. The dispatcher keeps policy only

Rewire the closed-wake path to resolve an entry to an adapter command (or a black-box `cmd`) and execute it
in today's hygiene (the memory cap where systemd exists — a detached launch cannot ride `systemd-run --scope`,
which stays attached to the dispatcher, so it runs as a transient unit with the same `MemoryMax`; the wake log's
"read / NOT read", the 15-minute resume
floor, the 2-minute message floor, the permission-prompt guard, the "nobody to wake" hint now asked of the
adapter). An entry resolving to `relaunch = "off"` is never launched: its live session is nudged as any other,
when closed nothing runs, the "nobody to wake" hint is not asked, and the log names the leave-alone once an hour;
a `warn` (absent) value adds to that only the owner DM with the start hint. The
live-session list stops being a global gate: when `claude agents --json` does not answer, Claude
roles are left alone this pass — never resumed blind, that is what keeps live and waiting sessions safe —
while `cmd` and other-adapter wakes — which never consulted it —
go on running; the pass must not abort on it. The wake state keeps the two floors apart: the 15-minute resume
floor is for harnesses that report their end, fire-and-forget roles re-fire only per event batch. Remove the closed-launch mechanics from `dispatch.py` — the `customTitle` scan that finds the session to
resume and the transcript cwd scan (they move to the `claude` adapter). The message nudge of a live session — the
`claude -p` messenger, the busy-path transcript reads and the `crossSessionInbound` hint — stays in `dispatch.py`
as the bridge's Claude Code support (named as such in the module docstring); this change owns the closed launch,
not the nudge.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -v` (full unit set;
`grep -n "customTitle" src/aimost/dispatch.py` is empty; the busy-path wake tests still pass; a closed
`relaunch = "off"` role launches nothing and DMs nobody, an absent value warns the owner instead,
and a live session is still nudged)

## 4. Docs and the seam test

Write `docs/adapters.md` (the interface, the two bundled adapters and why the bundled set stays minimal,
the registry format, one worked third-party example — and let that example be a launch of a chosen surface
(resuming into a tmux tab), the first question the doc will be asked); link the glossary term from the docs and the spec; the repo test of task 2 (fixture adapter through
`AIMOST_ADAPTERS_DIR`) is the executable proof of the seam — reference it from the doc.

Verify: `python3 -m unittest tests.test_glossary tests.test_openspec_shape -v`
