# Design — session-mode

## D1. A label only from the owner

The automatic labels were a shortcut: writing `chat` once was cheaper than asking on every read whether the session is in the background.
The price is that the label outlives the fact it was written from.
The fact is cheap to read where it is needed: the session's own hook has its environment (`CLAUDE_CODE_SESSION_ATTENDED`, `CLAUDE_CODE_AGENT`, Codex), and the dispatcher already reads the adapter's `sessions()` rows.
`mode_of` takes it as an argument and derives; nothing is written.

## D2. The command answers without the model

Claude Code lets a `UserPromptSubmit` hook refuse a prompt with a reason: the reason is shown to the person, the prompt never reaches the model.
`/session-mode` uses exactly that, so the answer costs no model turn and cannot be retold wrongly.
The command file `commands/session-mode.md` exists so the command is listed and completed; its body only matters where the hook did not run.

## Questions for the owner

- **Q1. Labels the bridge already wrote.** On a machine running today's code, the labels written automatically cannot be told apart from the owner's own: both are `chat <time>`.
  Options: (a) `aimost setup --check` lists every `chat` label with its time and the owner removes what the owner did not set (`/session-mode auto`); (b) the release drops every `chat` label once; (c) leave them.
  Proposed: (a) — nothing the owner set is removed behind the owner's back.
- **Q2. `cli` in a background session the owner is typing into.** The rule "a live background session is never `cli`" holds because nobody reads its terminal; when the owner types `/session-mode cli` into that session's own terminal, somebody evidently does.
  Options: (a) keep refusing; (b) accept it from the session's own terminal only.
  Proposed: (a) — after a detach the session would be cut off with nobody reading, which is the case the rule exists for.
