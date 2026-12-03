# The dispatcher wakes harnesses through adapters, not through Claude Code's CLI

## Why

The dispatcher wakes closed sessions by knowing Claude Code's internals by heart: `claude --bg --resume`, its session registry print, and a transcript scan for the launch directory.
That knowledge is the bridge's own liability — delivery is harness-agnostic (any reader can pull the inbox), waking is not, and a person running a second harness today gets silence, the same half-configured first impression a broken start is.
The same embedded mechanics broke twice in the field: three launchers of the same job grew apart (a background session that died at once read as "started", a provider's environment poisoned the child) because no seam said who owns a launch.
The bridge bundles the [adapter](../../../docs/glossary.md#adapter) set everyone needs, and keeps the seam that lets anyone add the rest.

## What changes

- The wake list gains one more shape: a registry entry names an adapter (`adapter = "claude" | "codex" | <name>`) or carries a black-box launch (`cmd = [...]`), as argv arrays — never shell strings.
  Liveness belongs to the adapter, not the entry.
  An entry naming neither is today's entry and keeps waking through Claude Code exactly as before.
  Reviving a closed session becomes the owner's explicit promise, not a gift: a per-entry `relaunch` (`on`, `off`, `warn`; an absent value is `warn`) says what a closed role gets — `warn` launches nothing and tells the owner with the start hint instead of leaving them in silence — while converting the legacy lines stamps `on` on the entries the question reaches (a converted `cmd` entry is never asked and gets no field), so no existing installation changes its wakes.
- Two adapters ship in the distribution: `claude` (today's mechanics, moved out of the dispatcher) and `codex` (`codex exec resume` of the session held in the adapter's own map of role to session — an adapter resume keeps the entry, and a codex session joins the map when it first speaks to the bridge through its hook, which names the session and the role — started detached; a session that never spoke to the bridge has no entry there, and never is whatever the harness recorded last; a harness with no live-session registry is a fire-and-forget adapter, not a failure).
  Third-party adapters load from two directories, unversioned duck typing; a broken adapter unwakes its role with a reason, never the dispatcher.
- `aimost wake add|rm|show` becomes the only writer-facing interface of the registry; the file carries a schema `version` (a reader never reads ahead of its own), writes land atomically, and the old line file keeps waking its roles until `aimost wake migrate` converts it — the registry belongs to its writer, so the converter is a `wake` subcommand, `aimost migrate` stays the chat importer it is (a legacy file it imported migrates with the first `wake` write), and the first write through the CLI migrates the file in place, a legacy `cmd` verbatim under `sh -c`.
- The dispatcher keeps policy — whom, when, the rate limits, the permission-prompt guard, the "nobody to wake" hint, the wake log's "read / NOT read" — and executes what an entry resolves to in its own hygiene (the memory cap of a transient systemd unit where systemd exists).
  The message nudge of a *live* session stays the bridge's Claude Code support in this change: the adapter seam owns the closed launch, and a role of a fire-and-forget harness is woken per event batch whenever its inbox holds unread (the bridge cannot know whether such a harness is closed; between turns its own hooks may also deliver).
  One harness's silence stops being a global gate: when Claude Code's live list does not answer, its own roles wait for the next pass (never resumed blind — what today's whole-pass abort guaranteed), while `cmd` and other-adapter wakes go on running.

## Impact

- Affected specs: `delivery` (adapters and the registry added; the two wake requirements reworded around adapters; the session-mode derivation, the Codex wake and the setup fix — which today read, wake and write through their own paths — brought to the registry; the wake-failure streak names the `adapter` kind; the wake log's cursor verdict covers the detached `adapter` launch).
- Affected code: `src/aimost/dispatch.py` (mechanics leave), new `src/aimost/adapters/`, `paths.py` (registry), `cli_wake.py` (the writer and the `wake migrate` converter; `cli_migrate.py`, the chat importer, stays untouched), `inbox.py` (the `chat (auto)` derivation reads the registry, not lines), `firstrun.py` (the setup check and fix speak to the registry), `tests/test_adapters.py`, `tests/test_wake_registry.py`, `docs/adapters.md`.
- Out of scope: nothing here is mistaken for missing — remote launches are shell-string `cmd` entries today (e.g. over ssh, run under `sh -c`), a machine-resident session agent is its own change when a `cmd` entry stops being enough.
- Operators: writers of wake entries (session harnesses) move to the CLI; the line file in its documented shapes keeps working until migrated (a stray line stops waking with the update that introduces the shape gate — the reason names it); on each host the dispatcher upgrades before the first migration write — `aimost setup --fix` sequences this.
  No chat-facing behavior changes.
