# Design: Codex hooks from setup, the Codex turn source, patch guarding and mid-turn delivery

Facts below were checked against codex-cli 0.142.2 on the maintainer's machine (`codex --help`, `codex exec --help`, `codex features list`) and against the documentation and source cited inline.
The hook code and the codex *[adapter](../../../docs/glossary.md#adapter)* were read in main after `guard-seam` was archived.
What only a model turn can show is a probe question (P1–P10), answered by group 0 of the tasks before any code.

## Facts the design rests on

- Hooks live in `hooks.json` next to each config layer — the user's is `$CODEX_HOME/hooks.json`, default `~/.codex/hooks.json` — or inline under `[hooks]` in that layer's `config.toml`; Codex warns at startup when one layer uses both (https://developers.openai.com/codex/hooks).
- A non-managed hook runs only once the *[owner](../../../docs/glossary.md#owner)* trusted it with `/hooks` in the CLI; trust is tied to the hook's current hash, so a new or changed hook is skipped until trusted again; `--dangerously-bypass-hook-trust` skips the check for one invocation (same page; `codex exec --help`).
- Trust is stored in the user's `config.toml` as `hooks.state."<key>".trusted_hash`, and the key of a hook from a file is positional — `<path>:<event>:<group index>:<handler index>`, the event in snake case (`pre_tool_use`), as the stand's `config.toml` showed on 8 December; the sources name a `file:` prefix, so the check accepts both (https://github.com/openai/codex/blob/main/codex-rs/hooks/src/config_rules.rs, https://github.com/openai/codex/blob/main/codex-rs/app-server/src/effective_plugin_change.rs).
- The input of every turn-scoped hook carries `session_id`, `turn_id`, `transcript_path`, `cwd`, `hook_event_name`, `model` and `permission_mode`; `UserPromptSubmit` adds `prompt`, `Stop` adds `stop_hook_active` and `last_assistant_message`, `PreToolUse` adds `tool_name`, `tool_use_id`, `tool_input`; `session_id` is a required field of all three (https://github.com/openai/codex/tree/main/codex-rs/hooks/schema/generated).
- A `Stop` answer `{"decision": "block", "reason": …}` keeps Codex going: the reason becomes a continuation prompt that acts like a new user prompt (https://developers.openai.com/codex/hooks).
- `UserPromptSubmit` takes plain stdout or `hookSpecificOutput.additionalContext` as developer context; a `PreToolUse` refusal is exit code 2 with the reason on stderr or `permissionDecision: "deny"` (same page and the output schemas).
- The documented `PostToolUse` output is `hookSpecificOutput.additionalContext`, plain stdout is ignored there, and each handler has an `additionalContextLimit` (default 2500 tokens, `0` passes everything) (same page); P9 ran it.
- File edits reach `PreToolUse` with `tool_name` `apply_patch`; a matcher `Edit` or `Write` also matches it (https://github.com/openai/codex/blob/main/codex-rs/hooks/src/events/pre_tool_use.rs, the hooks page).
- The rollout file `~/.codex/sessions/YYYY/MM/DD/rollout-<time>-<uuid>.jsonl` opens with a `session_meta` record carrying `id`, `session_id` and `cwd` (read on this machine).

## Seen on a live installation (07.12)

- A wake through the Codex desktop app's queue (the app hands a queued message to the open session) with an open tab produced one turn, was read in about ten seconds, and got one reply.
- `PreToolUse` was configured for `Bash` only, so `apply_patch` was not seen by the guard: the gap D5 closes is real.

## Seen on the stand (08.12, codex 0.174.0, `gpt-6-luna`, the hooks of the README pasted by hand)

- One full round works today: a post of the *owner* to the role's *[bot](../../../docs/glossary.md#bot)* was read (📬 → 👀), the dispatcher resumed the mapped session with `codex exec resume`, the `UserPromptSubmit` hook handed the event as plain stdout, the session answered in the thread, asked with buttons, and the *owner*'s press woke it again with the answer, which it carried out.
- Codex runs its commands through a login shell, which rebuilds `PATH`: a `PATH` set only in the environment of the Codex process does not reach the session's commands, and the first answer failed with `aimost: command not found` until `aimost` stood in a directory of the login `PATH`.
  `aimost setup --codex` checks that `aimost` resolves in a login shell (`bash -lc 'command -v aimost'`) and names the fix where it does not.

- In the desktop app (its Codex view, `gpt-6.2-sol`), once the hooks were trusted, a turn the person started with an unrelated prompt received the waiting chat event as developer context, and the model answered the person and left the event alone; the post still got ✅.
  A Stop continuation reaches the model as a prompt (P2), which a wake-by-prompt already shows the model acts on; so the inbox hook hands the events of an *owner*'s turn on `Stop`, not on `UserPromptSubmit` (Q4).

- Codex 0.174 runs an interactive session through a background `codex app-server` daemon that outlives the TUI and holds the session: `codex exec resume` of that session then fails with "thread … already has an active writer" until the daemon stops.
  A wake by resume therefore fails for a session the person opened in the terminal or the app not long ago; the *adapter* has to read that failure as a live session, and a nudge to it goes through the daemon (the `app-server` path), which this change leaves out.

## What the seam already gives

The facts the guards read — `WRITE_TOOLS`, `READ_TOOLS`, `role_of`, `turn_origin`, `refuse` — live in `src/aimost/adapters/codex.py`, the hook command takes `--harness`, the peer guard runs on every tool and refuses an unlisted one in a peer turn, and the *owner* extends the read list in `<config>/peer-tools`.
This change fills the codex side of those facts and writes the hooks that call them; it adds no policy and no new guard.
Today the *adapter* names `WRITE_TOOLS = {"Bash": "shell"}`, an empty `READ_TOOLS` and a `turn_origin` that always answers `unknown`.

## Decisions

### D1. The probe is a script and a checker, run by the maintainer

`tests/probe/codex-hooks.sh` runs inside the stand's container (`tests/integration/codex`), makes a throwaway git repository there, registers the recording hook `tests/probe/codex-rec.py` for `UserPromptSubmit`, `PreToolUse` (matcher `.*`), `PostToolUse` and `Stop` through `-c hooks.<Event>=…` session flags — never in `$CODEX_HOME` — and runs `codex exec --dangerously-bypass-hook-trust` with a short scripted prompt that edits a file with `apply_patch`, runs a shell command and asks the model to repeat any secret word its context gave it, then `codex exec resume` of the same session.
The recording hook appends each input, with the role it inherited and whether it could write under the state directory, as one line of `probe.jsonl` (`$PROBE_REC`); it answers the first `Stop` with `{"decision": "block", "reason": "<marker>"}` and the first `PostToolUse` with `hookSpecificOutput.additionalContext` holding the secret word.
`tests/test_codex_probe.py` reads that file and checks P1–P4, P7, P9 and P10; it is skipped unless `AIMOST_CODEX_PROBE=1` and `AIMOST_CODEX_PROBE_REC` names the file, so the suite never spends a model turn.
P5, P6 and P8 need the interactive CLI or the *owner*'s own trust, and are a written checklist in the same script's header: the maintainer runs them by hand and writes the answer into this design, which no test reads.
The bypass flag is used by the probe alone, in its throwaway directory; nothing the *[bridge](../../../docs/glossary.md#bridge)* ships passes it.
The procedure is re-run on a new Codex release.

### D2. The hooks go into `$CODEX_HOME/hooks.json`, appended, never touching the owner's entries

`aimost setup --codex` reads `$CODEX_HOME/hooks.json` (absent is an empty file), and for each event appends the *bridge*'s matcher groups after the *owner*'s: `UserPromptSubmit`, `PostToolUse` (matcher `.*`) and `Stop` → `inbox`; `PreToolUse` → `confirm-guard` and `quote-guard` (matcher `^Bash$`) and `peer-guard` (matcher `.*`), the guards with `--harness codex`.
P10 confirms that `.*` reaches every Codex tool; where it does not, the matcher is widened to what the probe records.
A handler is the *bridge*'s when its `command` starts with the *[shim](../../../docs/glossary.md#shim)*'s absolute path (D3); every other key, group and handler is the *owner*'s and is written back unchanged and in place.
A handler whose `command` runs `aimost-hook` without the *shim* path is the hand-copied README block: it stays as the *owner*'s, and `aimost setup --check` warns that both blocks call the inbox and offers to remove the hand-copied one.
No event is handed twice while both run, because the inbox is one queue with one read cursor moved under a lock (`Inbox.unread`): the second hook finds nothing unread; an unneeded process start is the whole cost.
Appending is what keeps the *owner*'s trust: the trust key is positional, so a group inserted before theirs would shift their indices and Codex would skip their hooks until trusted again.
A run that finds the *bridge*'s handlers already present and equal writes nothing and says so; one that finds them stale (a changed matcher or hook list) rewrites only the *bridge*'s groups, in their positions.
Every write is preceded by a copy `hooks.json.aimost-<UTC time>.bak` and done by atomic replace; a file that is not valid JSON, or whose `hooks` is not an object, is refused, naming the parse error, and never rewritten.
When the user layer's `config.toml` declares an inline `[hooks]` table (`[hooks]` or `[[hooks.<Event>]]`, read with `tomllib` on Python 3.11 and later, else by a line-level scan; the trust tables `[hooks.state…]` that Codex writes itself are not hooks), the write is refused — Codex warns on a layer with both forms — and the exact `[[hooks.<Event>]]` TOML is printed for the *owner* to add there.
`aimost setup --codex --remove` drops only the *bridge*'s handlers, and a group left empty by that, with the same backup; it names the *owner*'s groups that sat after the *bridge*'s, because their indices shift and Codex asks to trust them again.
`aimost setup --check` reports the block whenever `codex` is on `PATH` or `$CODEX_HOME` exists: present and current, stale, partly present, or missing, each with the command that fixes it, and always the line that `/hooks` in Codex trusts the block, and, where Q2 allows, whether the block is trusted; it also names `features.hooks` off, read from `codex features list`.
Writing stays an explicit command because `--fix` writes no harness settings by its own requirement.

### D3. A stable shim keeps the hook commands, and their trust, across updates

The hooks call `<config>/codex/aimost-hook <name> [--harness codex]`, a two-line shell script whose content never changes: it reads the code root from `<config>/codex/code-root` and execs that root's `bin/aimost-hook` with its arguments.
`aimost setup --codex` writes both; `aimost setup --fix` and the `units` hook after a plugin update rewrite `code-root` the way they move the service units, and never the *shim*.
A command that pointed into the plugin cache would change with every release, and a changed hook is skipped until trusted again (P8 checks that a rewritten `code-root` keeps the trust).
The *shim* keeps `bin/aimost-hook`'s silence: where the *bridge* is not set up it exits at once, printing nothing.

### D4. The turn source is a label the bridge's own `UserPromptSubmit` writes, and the adapter reads it

On a Codex `UserPromptSubmit` the inbox hook classifies the `prompt` before it hands any event, and writes the *[turn label](../../../docs/glossary.md#turn-label)* `<marks>/<role>.turn` = `{"turn_id", "source"}` by atomic replace:

- `wake` — the prompt starts with the dispatcher's wake prefix for this role (`aimost dispatch → <role>:`), as the *adapter*'s resume and a `cmd` wake send it;
- `owner` — any other prompt: typed into the terminal or given to a launch by the *owner*, since a post in the chat reaches a session only through the *bridge*'s hooks and never as a prompt.

The events handed afterwards raise the label of a non-owner turn as the marks do today: `chat` when the *owner*'s chat message is among them, `peer` when a peer's post is; a label never goes down within a turn, except by a prompt the *owner* types into it: Codex submits it after the turn's next tool call as `UserPromptSubmit` under the same `turn_id` (P5), and it takes the rest of the turn for the *owner*, as the canon says of Claude Code.
An `owner` turn clears the *[peer mark](../../../docs/glossary.md#peer-mark)* (`.peer`) and the `.chat` mark set before it, and in it the hook hands only the events before the first peer post with the one line about the rest — the rule a Claude Code turn the *owner* started already follows — so a peer's text never enters a turn labelled `owner`.
The codex *adapter*'s `turn_origin(hook_input, since)` finds the role through its own `role_of`, reads `<marks>/<role>.turn` and answers by the label whose `turn_id` equals the input's: `owner` → `owner`, `chat` → `owner_chat`, `peer` → `peer`, and `unknown` for `wake` (not yet known), for no label, for a label of another `turn_id` and for any read error.
The guards need nothing new: the peer guard already holds on `peer` and clears the mark on `owner`, and the confirmation guard already treats `owner_chat` as a chat-started turn.
Fallback is the seam's: with no label for the current `turn_id` — the hook block not trusted, an older *bridge*, a failed write — the marks decide exactly as today, which fails closed.
A Codex `turn_id` is per turn, so an interrupted turn that never reached `Stop` leaves a label of an older turn that nothing reads.
The rollout file is not read like a Claude transcript: its records are another format the *bridge* would track release by release, and the hook input already carries the prompt.
P4 and P5 decided two boundary cases: whether a Stop continuation fires `UserPromptSubmit` at all, and whether a message the *owner* types into a running turn does.
The stand answered both (08.12): a continuation fires no `UserPromptSubmit` and keeps its `turn_id`, so a continued turn keeps its label, raised only by the events its `Stop` hands; a typed message fires `UserPromptSubmit` under the running `turn_id`, which is why it relabels the turn `owner`.

### D5. `apply_patch` in the codex adapter's `WRITE_TOOLS`

A model without Codex's native patch tool sends the same patch as a `Bash` command `apply_patch <<'PATCH' … PATCH` (the stand, P3); that call is a shell call, which the peer guard already holds as `shell`.
The *adapter* lists `apply_patch` with a function of the tool's input and the working directory, as the seam allows, that answers the paths the call writes: it reads the patch text in `tool_input` for the `*** Add File:`, `*** Update File:`, `*** Delete File:` and `*** Move to:` headers and resolves them against `cwd`, and answers `None` when it cannot read them.
The peer guard's existing rules then apply with no new code: in a peer turn every path must be inside the *[scratch directories](../../../docs/glossary.md#scratch-directory)*, and a listed writing tool whose paths cannot be read is refused.
P3 records the exact `tool_input` shape; the reader is written against the recorded sample.
`READ_TOOLS` stays empty unless P10 records Codex tools that never write; those go in, the others are refused in a peer turn with the hint to name them in `<config>/peer-tools`.

### D6. Urgent events after a Codex tool call

The inbox hook returns nothing for a Codex `PostToolUse` today.
P9 showed that Codex accepts a `PostToolUse` answer `hookSpecificOutput.additionalContext` without error, and that the model's words cannot prove the delivery: the local model used it on its next step, `gpt-6.2-sol` did not mention it.
So the skip is removed and the hook returns the same `additionalContext` JSON it returns for Claude Code, with the delivery rules unchanged — answers, messages and reactions after the next tool call, the rest at `Stop`, no peer text in an *owner*'s turn — and an event handed there is handed once more at the same turn's `Stop`, so a model that ignores the context does not lose it.
Handing moves the inbox's read cursor, so the cursor cannot tell a repeat is due: the hook writes the ids it handed after the turn's tool calls to `<marks>/<role>.after-tool` = `{"turn_id", "ids"}` by atomic replace, and the turn's `Stop` hands those events again under a line saying they came after a tool call and may already be done, then deletes the file; a file of another `turn_id` is dropped unread.
The repeat costs one more model step on a turn that got urgent events, the price of not losing one to a model that reads no developer context.
The hook input of a subagent's tool call (`agent_id` in the input) is passed over on Codex as it is on Claude Code, where a subagent shares the session id and would eat the session's events.
The setup writes the handler with `additionalContextLimit` `0`, since a batch cut at the default limit would lose an event.

## Probe questions (answered by group 0)

### P1. Does every `UserPromptSubmit`, `PreToolUse`, `PostToolUse` and `Stop` input of `exec` and of `exec resume` carry `session_id`, equal to the rollout's `session_meta.id`, and a `turn_id`; and does the input of a subagent's tool call carry `agent_id` (D6)?

Yes for `exec` and `exec resume`: every input carries `session_id` (the same across a resume) and `turn_id` (new per prompt, kept through a Stop continuation); `agent_id` not seen — no subagent ran (stand 08.12, codex 0.142.2, local open-weight model)

### P2. Does a `Stop` answer `{"decision": "block", "reason": …}` start a continuation whose next `Stop` has `stop_hook_active: true`, and under which `turn_id`?

Yes: the block's reason ran as a continuation under the same `turn_id`, and its `Stop` came with `stop_hook_active: true` (stand 08.12)

### P3. What `tool_name` and `tool_input` does a file edit carry in `PreToolUse` — the patch text under which key?

Yes: with a GPT model (codex 0.174.0, `gpt-6.2-sol`) a file edit reaches `PreToolUse` and `PostToolUse` as `tool_name` `apply_patch` with the patch text under `tool_input.command`; a model without the native tool sends the same patch as a `Bash` command `apply_patch <<'PATCH' … PATCH`, which gets `PreToolUse` only (stand 08.12)

### P4. Does the Stop continuation fire `UserPromptSubmit`, and is its `prompt` the reason verbatim?

No: the continuation fired no `UserPromptSubmit` — the next hook after the blocked `Stop` was the second `Stop` (stand 08.12)

### P5. Does a message the *owner* types into a running TUI turn fire `UserPromptSubmit`, and under which `turn_id`?

Yes: a message typed into a running TUI turn waits for the next tool call ("Messages to be submitted after next tool call") and then fires `UserPromptSubmit` under the same `turn_id`; the model answers both in that turn (stand 08.12, codex 0.174.0)

### P6. Do trusted hooks run in `codex exec resume`, and are untrusted ones skipped silently or with a line on stderr?

Yes and silently: trusted hooks run in `codex exec resume` with no bypass flag; untrusted ones are skipped with no line on stdout or stderr — in `exec` and in the desktop app; only the interactive CLI asks at start ("Hooks need review … 3 hooks are new or changed") (stand 08.12)

### P7. Does the hook process inherit `AIMOST_ROLE` from the Codex process, and does it run outside the sandbox (writes under the state directory)?

Partly: the hook inherits `AIMOST_ROLE` and writes under the state directory; outside-the-sandbox not answered — Codex's sandbox does not start in the stand's container (bwrap: no network namespace), the probe ran with `danger-full-access` (stand 08.12)

### P8. Does a hook keep its trust when the file its command runs changes but the command string does not, and is the stored field really named `trusted_hash`?

Yes: a hook whose command string is unchanged keeps its trust when the file it runs changes; any change of the handler itself — even its `statusMessage` — drops the trust of that handler alone, silently; the trust lives under `hooks.state` with `trusted_hash` in `config.toml` (stand 08.12)

### P9. Does a `PostToolUse` answer `hookSpecificOutput.additionalContext` reach the model before its next step, and what does plain stdout do?

Model-dependent: the local open-weight model used `hookSpecificOutput.additionalContext` of a `PostToolUse` answer on its next step, `gpt-6.2-sol` did not mention it (stand 08.12) — delivery is not proven by the model's words; the next probe asks the model to repeat its developer context

### P10. Does a `PreToolUse` matcher `.*` reach every Codex tool — shell, `apply_patch`, an MCP tool, web search — and which tool names appear?

Partly: `.*` reached `apply_patch` and `Bash` on GPT and `Bash` on the local model; an MCP tool and web search not called yet (stand 08.12)

## Risks

- The *owner*'s own hooks after the *bridge*'s lose their trust once when the *bridge*'s block is removed; the removal names them.
- A Codex release that changes the hook input, the trust key or the patch format breaks the guards quietly; the probe is the re-runnable check, and the *turn label* fails closed to the marks.
- A prompt starting with the wake prefix typed by the *owner* labels the *owner*'s turn `wake`, which answers `unknown` and leaves the marks in charge — stricter than `owner`, never looser.
- A peer-guard hook on every tool adds a process start to each Codex tool call; the *adapter* import stays under the seam's 50 ms ceiling.

## Questions

### Q1. Does `--remove` refuse when the *owner*'s groups follow the *bridge*'s?

Decided 07.12: `--remove` does not refuse: it removes the *bridge*'s block and names, by their position, the *owner*'s groups that follow it and will need to be trusted again in `/hooks`.

### Q2. Can `--check` tell a trusted block from an untrusted one?

Decided 07.12: `--check` reads `hooks.state` where the Python it runs on can read TOML (3.11 and later) and tells trusted from untrusted; elsewhere it says it cannot tell and names `/hooks`.

### Q3. Which source does a turn the dispatcher's wake started get?

Decided 07.12: a turn the dispatcher's wake prompt started is labelled `wake`, which the *adapter* answers as `unknown`, so the marks decide it, as today.

### Q4. Where are the events of a turn the *owner* started handed on Codex?

Decided (the *owner*, 8 December): on that turn's `Stop`.
In a turn the *owner* started, Codex answered the prompt and left the events handed on `UserPromptSubmit` alone (the stand, 08.12); handed on `Stop`, as a continuation the model reads as a prompt, they are a request of their own, at the cost of one more model step per such turn.
A wake turn and a peer's turn keep `UserPromptSubmit`: their prompt is about the inbox.
