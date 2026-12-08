# Codex sessions get their hooks from setup, a turn source, patch guarding and mid-turn delivery

## In plain words

Today an *owner* makes Codex read the chat by pasting a paragraph of the README into Codex's settings.
Codex then cannot tell the guards who started a turn, does not show the guards its file-editing tool, and hears about an urgent answer only when its turn ends.
After this change `aimost setup --codex` installs the hooks, each turn is told who started it, a peer's turn can no longer patch files, and an urgent answer reaches Codex after its next tool call.
Example: a colleague's chat post wakes the Codex role `builder`, and the model asks `apply_patch` to edit `src/app.py` — today the patch goes through, after this change it is refused; when the *owner* then types in the terminal, the turn is the *owner*'s and the same patch is allowed.

## Why

A Codex session reads the same inboxes as a Claude Code session, but only after the *[owner](../../../docs/glossary.md#owner)* copies a paragraph of the README into Codex's hooks configuration by hand.
Codex skips a hook until the *owner* trusts it, so a hand-copied block that was never trusted fails silently, the same half-configured first impression as a broken start.
On a live installation the hand-copied block registered the guard for `Bash` only, so `apply_patch` never reached it: the gap is real, not a reading of the code.
The *[adapter](../../../docs/glossary.md#adapter)* seam already lets the codex *adapter* name its harness's facts, but it names none that matter for a peer's turn: its `turn_origin` answers `unknown` for every turn, so the peer guard rests on marks alone — a *[peer mark](../../../docs/glossary.md#peer-mark)* set by a peer's post stays until a Stop with an empty inbox, and the *owner*'s own prompt typed in the terminal does not clear it — and `apply_patch` is refused in a peer turn as an unlisted tool, which also blocks the harmless edits in the *[scratch directories](../../../docs/glossary.md#scratch-directory)*.
The inbox hook returns nothing for a Codex `PostToolUse`, so an answer to a question the session asked waits for the end of the turn, while a Claude Code session gets it after the next tool call.

## What changes

- A probe on a real Codex comes first: a documented, re-runnable procedure records what the hook input carries (the session id and `turn_id` included), what a `Stop` answer `{"decision": "block"}` does, the `apply_patch` format, hook trust, whether a `PreToolUse` matcher `.*` reaches every Codex tool, and the answer format `PostToolUse` accepts; its answers are written into `design.md` before any code.
- `aimost setup --codex` writes the *[bridge](../../../docs/glossary.md#bridge)*'s hooks into Codex's user hooks file `$CODEX_HOME/hooks.json`: `UserPromptSubmit`, `PostToolUse` and `Stop` for the inbox, `PreToolUse` for the peer guard on every tool and for the confirmation and quote guards on `Bash`, each with `--harness codex`.
  The groups are appended after the *owner*'s own entries, never changing or reordering them, with a backup before every write, idempotent, and removable by `aimost setup --codex --remove`.
  The hooks call a stable *[shim](../../../docs/glossary.md#shim)* under the *bridge*'s config directory, so a plugin update does not change the hook commands and does not ask the *owner* to trust them again.
  `aimost setup --check` reports the Codex block — missing, stale, or half there — and, where it can read Codex's trust state, whether the block is trusted, and names `/hooks` in Codex as the step that trusts it; it also warns when a hand-copied *bridge* block is still in the hooks file next to the *bridge*'s own; the *bridge* never writes hook trust and never configures `--dangerously-bypass-hook-trust`.
- The *bridge*'s own `UserPromptSubmit` hook labels every Codex turn by its source (the *[turn label](../../../docs/glossary.md#turn-label)*) — the *owner*, the *owner*'s chat message, or a peer — keyed by the turn's `turn_id`, and the codex *adapter*'s `turn_origin` reads that label, so it answers `owner`, `owner_chat` or `peer` instead of `unknown`.
  A prompt that is not the dispatcher's wake prompt is the *owner*'s, and a peer's post is never handed into it; a continuation after a blocked `Stop` is no new prompt (Codex fires no `UserPromptSubmit` for it), so it keeps the turn's label and the events it was handed raise it.
  The marks decide only for a turn without a label.
- The codex *adapter* lists `apply_patch` in its `WRITE_TOOLS` with a reader of the paths a patch touches: in a peer turn a patch outside the scratch directories is refused, and so is a patch whose paths cannot be read.
- The inbox hook delivers the urgent events after a Codex tool call too, as `additionalContext`, the format Codex accepted on the probe; the skip for a Codex `PostToolUse` goes away.
  Whether the model acts on that context depends on the model, so an event handed after a tool call is handed once more at the same turn's `Stop`, marked as a repeat.
- A wake whose resume Codex refuses because an open terminal or the desktop app holds the session ("active writer") is read as a live session: the event stays unread and no wake failure is counted.

## Impact

- Builds on the archived changes `wake-adapters` (the `codex` *adapter*, its map of role to session) and `guard-seam` (the harness facts the guards read from the bundled *adapter*, the peer guard on every tool, `<config>/peer-tools`, `--harness` on the hook command); the guards' policy does not change.
- Affected specs: `delivery` (setup writes the Codex hooks; the Codex inbox is delivered after a tool call; the codex *adapter*'s facts), `authority` (the Codex turn source; the *owner*'s words clear the *peer mark*; `apply_patch` read through the *adapter*'s facts).
- Affected code: `src/aimost/adapters/codex.py` (the facts: `apply_patch`, `turn_origin`), `src/aimost/hooks.py` (the *turn label* written on a Codex `UserPromptSubmit`; the `PostToolUse` skip removed), `src/aimost/inbox.py` (the label next to the turn marks), `src/aimost/dispatch.py` (an "active writer" refusal is a live session), new `src/aimost/codex_setup.py`, `src/aimost/cli_setup.py`, `src/aimost/firstrun.py`.
- Affected docs: `docs/codex.md`, the Codex rows of `docs/authority.md` section 6, `docs/harnesses.md`, `docs/adapters.md`, `docs/glossary.md` (the terms `shim`, `turn label`, `peer mark` and `scratch directory`), `docs/backlog.md`, and the README paragraph that asks the *owner* to paste the hooks.
- Tests: `tests/test_codex_setup.py`, `tests/test_hooks.py` (CodexTurnSource, CodexPatchGuard, CodexPostToolUse), `tests/test_adapters.py`, `tests/test_setup.py`, `tests/test_dispatch.py` (CodexWake), and the probe `tests/probe/codex-hooks.sh` with `tests/test_codex_probe.py`, run only with `AIMOST_CODEX_PROBE=1`.
- Operators: a Codex role is set up again once — `aimost setup --codex`, then `/hooks` in Codex to trust the block; the hand-copied README block keeps working until it is removed, and `aimost setup --check` warns that both blocks call the inbox and offers to remove the hand-copied one; no event is handed twice, because the inbox is read through one cursor under a lock.

## Out of scope

- Steering a running Codex turn.
- *[Liveness](../../../docs/glossary.md#liveness)* of, and a nudge to, a live idle Codex session, which needs Codex's `app-server`.
