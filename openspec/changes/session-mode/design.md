# Design — session-mode

## D1. The mode only from the owner

The automatic labels were a shortcut: writing `chat` once was cheaper than asking on every read whether the session is in the background.
The price is that the label outlives the fact it was written from.
The fact is cheap to read where it is needed: the session's own hook has its environment (`CLAUDE_CODE_SESSION_ATTENDED`, `CLAUDE_CODE_AGENT`, Codex), and the dispatcher already reads the adapter's `sessions()` rows.
`mode_of` takes it as an argument and derives; nothing is written.

## D2. The command answers without the model

Claude Code lets a `UserPromptSubmit` hook refuse a prompt with a reason: the reason is shown to the person, the prompt never reaches the model.
`/session-mode` uses exactly that, so the answer costs no model turn and cannot be retold wrongly.
The command file `commands/session-mode.md` exists so the command is listed and completed; its body only matters where the hook did not run.

## D3. Mode files written by earlier versions

A `chat` written automatically by an earlier version cannot be told apart from one the owner set: both are `chat <time>`.
`aimost setup --check` lists every `chat` mode file with its time and the command that returns it to `auto`; nothing is changed automatically, because a mode the owner set must survive the upgrade.
A missing file stays `auto`, so an installation without mode files needs no step.

## D5. `auto` is a value, not an absence

The owner reads `auto` as a choice — "let the bridge decide" — and the command shows it as one; the effective mode follows it on the same line.
Code that needs the effective mode calls `inbox.mode_of`, which keeps returning `chat` or `cli`; only the printed line and the file change.

## D4. `cli` stays refused for a live background session

The refusal holds even when the owner types `/session-mode cli` into that session's own terminal: after a detach the session would be cut off with nobody reading it, which is the case the rule exists for.
