# Tasks — Codex hooks from setup, the Codex turn source, patch guarding and mid-turn delivery

Builds on main, where `wake-adapters` and `guard-seam` are archived (the `codex` adapter, the guards' facts read from it, `--harness` on the hook command).

## 0. Probe a real Codex before any code (answers design P1–P10)

- [x] Write `tests/probe/codex-hooks.sh` and its recording hook `tests/probe/codex-rec.py`: run in the stand's container (`tests/integration/codex`), a throwaway git repository, the hook registered only through `-c hooks.<Event>=…` session flags for `UserPromptSubmit`, `PreToolUse` (matcher `.*`), `PostToolUse` and `Stop`, one `codex exec --dangerously-bypass-hook-trust` turn that edits a file with `apply_patch`, runs a shell command and repeats any secret word its context gave it, then one `codex exec resume` of the same session; the hook appends each input as one line of `probe.jsonl` (`$PROBE_REC`), blocks the first `Stop` with a marker reason and answers the first `PostToolUse` with `additionalContext` holding the secret word.
- [x] The script's header holds the manual checklist for P5, P6 and P8 as they were run on 08.12 (the TUI driven through `tmux` in the container, `/hooks` → Trust all, a changed file behind an unchanged command), each with the command to run and what to record.
- [x] Write `tests/test_codex_probe.py`, skipped unless `AIMOST_CODEX_PROBE=1` and `AIMOST_CODEX_PROBE_REC` names a `probe.jsonl`: it checks P1–P4, P7, P9 and P10 on the records; P5, P6 and P8 are answered by the maintainer from the checklist and written into `design.md` by hand.
- [x] Run the probe (08.12: codex 0.142.2 and 0.174.0, a local model and `gpt-6.2-sol`), record each answer with the Codex version in `design.md`, and adjust D2, D4, D5 and D6: the `continuation` source is gone (P4), an *owner*'s mid-turn prompt takes the turn (P5), group 4 stays with the answer handed again at `Stop` (P9).

Verify: `AIMOST_CODEX_PROBE=1 AIMOST_CODEX_PROBE_REC=<probe.jsonl> python3 -m unittest discover -s tests -t tests -k test_codex_probe` — the check must catch: an input without `session_id` or `turn_id`, or with a `session_id` that differs from the rollout's `session_meta.id`, a blocking `Stop` that does not continue the turn, an edit whose `tool_name` is not `apply_patch` or whose patch text is not where the reader looks, a hook that did not inherit `AIMOST_ROLE`, a `PostToolUse` answer `additionalContext` that Codex rejected (an error in the run, or no `PostToolUse` record after the edit) — whether the model repeats the marker is recorded, not checked, since the model's words do not prove delivery (P9), and a tool call the `.*` matcher missed.

## 1. `aimost setup --codex` writes the hooks block (red first)

- [x] Write the failing tests first: `tests/test_codex_setup.py` (HooksFile: empty, the owner's entries kept in place and order, twice is a no-op, stale block rewritten in place, invalid JSON refused, inline `[hooks]` in `config.toml` refused with the TOML printed, backup before every write, remove keeps the owner's entries and names the shifted ones, `PreToolUse` of the peer guard matches every tool and every bridge hook carries `--harness codex`, `test_handlers_are_named`, `test_login_shell_path`, `test_update_keeps_commands`), `tests/test_setup.py` (CodexCheck: missing, stale, partial, current, trusted or not, a hand-copied block warned, hooks feature off, no Codex on the machine).
- [x] `src/aimost/codex_setup.py`: read `$CODEX_HOME/hooks.json`, append the bridge's groups per event after the owner's, recognize the bridge's handlers by the shim path, write by atomic replace after a `.aimost-<UTC time>.bak` copy, refuse what does not parse.
- [x] Every handler the setup writes carries a `statusMessage` naming it (`aimost: inbox`, `aimost: peer guard`, …): the desktop app lists hooks as "Hook N" and shows only that message (the stand, 08.12); test `HooksFile.test_handlers_are_named`.
- [x] `aimost setup --codex` and `--check`: `aimost` must resolve in a login shell (`bash -lc 'command -v aimost'`), since Codex runs commands through one; where it does not, name the fix (the stand, 08.12); test `HooksFile.test_login_shell_path`.
- [x] The shim `<config>/codex/aimost-hook` (constant content) and `<config>/codex/code-root`; `aimost setup --fix` and the `units` hook rewrite `code-root`, never the shim.
- [x] `cli_setup`: `--codex` and `--codex --remove`; the module docstring names both.
- [x] `firstrun.check`: the Codex lines only where `codex` is on `PATH` or `$CODEX_HOME` exists — the block state with its fixing command, whether the block is trusted (read from `hooks.state` on Python 3.11 and later, "cannot tell" elsewhere), the warning about a hand-copied block next to the bridge's own, `features.hooks` from `codex features list`, and the `/hooks` trust line.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_codex_setup -k test_setup` — the check must catch: a changed value or a moved position of any of the owner's groups or handlers, a second run that writes, a write without a backup, an unparseable file rewritten, a write next to an inline `[hooks]` table, a removal that drops an owner's handler, a hook command that points into the plugin cache or lacks `--harness codex`, a peer-guard matcher that is not `.*`, a handler without its `statusMessage`, an `aimost` the login shell cannot find left unnamed, a plugin update that changes a hook command, and a check that stays silent about a missing block on a machine with Codex.

## 2. The Codex turn source (red first)

- [x] Write the failing tests first: `tests/test_hooks.py` (CodexTurnSource: owner prompt clears the peer mark, wake prompt, a blocked `Stop` raises the label, the owner typing mid-turn takes the turn, peer post raises the label, owner turn gets no peer text, no label falls back on the marks), `tests/test_adapters.py` (CodexFacts: `turn_origin` answers `owner`, `owner_chat`, `peer`, and `unknown` for a wake label, no label, a label of another `turn_id` and an unreadable file; the import stays under the ceiling).
- [x] `inbox_hook` on a Codex `UserPromptSubmit`: classify the prompt (`wake`, `owner`; a prompt under a `turn_id` already labelled is the *owner* typing mid-turn and relabels it `owner`), write `<marks>/<role>.turn` by atomic replace, clear `.peer` and `.chat` for `owner`, and hand an `owner` turn only the events before the first peer post with the one line about the rest.
- [x] On a blocking Codex `Stop`, raise the label from the events handed (`chat`, `peer`), never lower it.
- [x] `adapters/codex.py`: `turn_origin` reads the label as the design says; the docstring of the module drops "no turn source".

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_hooks -k test_adapters` — the check must catch: a peer mark that survives the owner's typed prompt, a peer's post text in a turn labelled `owner`, a wake prompt labelled `owner`, a label that goes down within a turn other than by the *owner*'s typed prompt, an adapter that answers from a label of another turn, and a Codex turn without a label that is not guarded by the marks.

## 3. `apply_patch` in the adapter's `WRITE_TOOLS` (red first)

- [x] Write the failing tests first: `tests/test_hooks.py` (CodexPatchGuard: patch into the scratch directory passes, patch into the repository refused, a move out of scratch refused, an unreadable patch refused, an owner turn passes) and `tests/test_adapters.py` (the path reader on the `tool_input` samples recorded by group 0).
- [x] `adapters/codex.py`: `apply_patch` in `WRITE_TOOLS` with the path reader — the headers of the patch, resolved against `cwd`, `None` when unreadable; `READ_TOOLS` filled only from the tools group 0 records as never writing.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_hooks -k test_adapters` — the check must catch: a patch outside scratch let through in a peer turn, a `Move to:` target ignored, a patch the reader cannot read let through, and `apply_patch` refused as an unlisted tool.

## 4. Urgent events after a Codex tool call, and a session held elsewhere (red first)

- [x] Write the failing tests first: `tests/test_hooks.py` (CodexPostToolUse: an answer in the inbox comes back as `additionalContext` of the recorded shape, a peer's post in an owner's turn is not handed, a subagent input (`agent_id`) is passed over, the rest waits for `Stop`, an event handed after a tool call is handed once more at that turn's `Stop` and not at a later turn's).
- [x] `inbox_hook`: remove the Codex skip for `PostToolUse`; the answer shape is the one P9 recorded; the ids handed there go to `<marks>/<role>.after-tool` by `turn_id`, and that turn's `Stop` hands those events once more, marked as a repeat, and deletes the record; `codex_setup` writes the `PostToolUse` handler with `additionalContextLimit` `0`.
- [x] `inbox_hook` (Q4): in a Codex turn labelled `owner`, `UserPromptSubmit` hands nothing and the turn's `Stop` is blocked with the waiting events; a wake or peer turn keeps `UserPromptSubmit`; the test `CodexInbox.test_the_owners_turn_gets_its_events_at_stop` red first.
- [x] `adapters/codex.py` and the dispatcher: a resume refused with "active writer" is a live session — events stay unread, one log line, no wake failure; test `tests/test_dispatch.py` (CodexWake.test_an_active_writer_is_a_live_session).

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_hooks -k test_dispatch` — the check must catch: an urgent event that waits for `Stop` on Codex, a peer's post text in an owner's turn after a tool call, plain stdout used where `additionalContext` is required, an event handed after a tool call and not repeated at that turn's `Stop` (or repeated at a later turn's), a `PostToolUse` handler written without the context limit lifted, and an "active writer" refusal counted as a failed wake.

## 5. Documents

- [x] `docs/codex.md` (written by hand on 08.12 for today's manual setup) moves to the setup command: what the block holds, the trust step (`/hooks` in the CLI; Settings → Hooks → Trust all in the desktop app, where an untrusted hook is skipped silently), how the turn label, the patch guard and mid-turn delivery work, how to remove, the probe and when to run it again (a new Codex release).
- [x] The Codex rows of `docs/authority.md` section 6 and the Codex gaps in section 7, `docs/harnesses.md`, `docs/adapters.md` (the codex facts) and the README paragraph on Codex now point at `aimost setup --codex`.
- [x] `docs/glossary.md`: the entries `shim`, `turn label`, `peer mark` and `scratch directory`, each pointing at the spec that owns it, and linked from the documents that use them.
- [x] Run `python3 -I bin/reformat-prose --check openspec docs README.md`.

Verify: `python3 -m unittest discover -s tests -t tests -k test_glossary -k test_openspec_shape -k test_prose_lines -k test_adapters` — the check must catch: a broken link, a requirement without its test line, prose that is not one sentence per line, and a bundled fact missing from `docs/adapters.md`.
