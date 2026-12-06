# Design: the guards' harness facts through the adapter

Facts below were read in the code of `main` at be14839: `src/aimost/hooks.py` (`deny`, `is_codex`, `peer_guard`, `confirm_guard`), `src/aimost/turn_origin.py` (`_harness_words`), `hooks/hooks.json` (the Claude Code matcher `Bash|Edit|Write|NotebookEdit`) and the archived `session-contract`.
The Codex side was read in the open change `codex-integration` (#101).

## The picture

```mermaid
---
title: A guard asks the adapter for its harness's facts
---
flowchart LR
    H["hook input<br/>tool_name, tool_input, cwd, transcript_path, turn_id"] --> W["which harness<br/>the --harness flag (D6)"]
    W --> A["bundled adapter module<br/>WRITE_TOOLS, READ_TOOLS,<br/>role_of, turn_origin, refuse"]
    A -->|"never a discovered adapter"| P
    subgraph P["one policy in hooks.py"]
        direction TB
        P1["weight of words, peer mark,<br/>read-only list, scratch directories,<br/>confirmation button"]
    end
    P -->|"allow"| OK["tool call runs"]
    P -->|"refuse(reason)"| R["the harness's refusal<br/>claude: deny JSON, codex: exit 2"]
    A -.->|"a fact missing"| C["aimost setup --check says<br/>what is unguarded"]
```

## Decisions

### D1. The four facts are the adapter's, and only the bundled module is asked

The rule: the facts (the tool constants `WRITE_TOOLS` and `READ_TOOLS`, the functions `role_of`, `turn_origin` and `refuse`) are read from the bundled module of the harness whose hook asks, imported the way `turn_origin._harness_words` imports `LIFECYCLE`; a discovered adapter, a shadowing file included, is never imported by a hook.
Why: the hook runs on every tool call, a slow or broken file must not slow or break it (the delivery requirement "The bridge reads a harness's stores in one place" already says so), and a guard must not be turned off by a file that says "nothing writes".
Otherwise: a plugin adapter named `codex` that carries an empty list would switch the peer guard off without a word.
Alternative rejected: a registry file of tool names the owner edits — it is the `lifecycle` file again, which may only add, and a guard fact cannot be only added to.

### D2. `WRITE_TOOLS` maps a tool name to how its paths are read, `READ_TOOLS` lists the tools known not to write

```python
WRITE_TOOLS = {"Bash": "shell", "Edit": paths_of("file_path"), "Write": paths_of("file_path"),
               "NotebookEdit": paths_of("notebook_path")}
```

A value is the marker `"shell"` (the input carries a command, which the bridge's read-only list judges: shell grammar is not a harness fact) or a function `(tool_input, cwd) -> list of paths or None`; `None` means "cannot read".
Why a mapping and not a set of names: the one thing that differs between Claude's `Edit` and Codex's `apply_patch` is where the paths are, and the policy needs exactly the paths.
Why the policy stays out: "every path inside the scratch directories" is the same sentence for both.
Alternative rejected: the adapter answers allow or deny itself — then the policy is in two adapters and the owner's `PEER_WRITABLE` has two readers.

`READ_TOOLS` is a tuple of tool names the harness documents as never writing a file or running a command (Decided 06.12 by the maintainer; D8 uses it).
For `claude`: `Read`, `Grep`, `Glob`, `LS`, `NotebookRead`, `WebSearch`, `WebFetch` (they reach the network but run no command and write no file), `TodoWrite`, `BashOutput`, `ExitPlanMode`, `AskUserQuestion`, `ToolSearch`, `ListAgents`.
Left out on purpose, so they are refused in a peer turn: `Task` and `Agent` (a subagent runs tools of its own, and the hook cannot be sure it sees them under the same peer mark), `Skill` and `SlashCommand` (they expand into instructions), `KillShell` (it stops a process) and every MCP tool (`mcp__*`).
The bundled `codex` adapter names an empty `READ_TOOLS` until the Codex tool list is read in #101. A tool must not be in both constants; a test holds that.

### D3. `turn_origin(hook_input, since)` answers four words and never raises

`owner` — the owner's words started the turn or were typed into it at or after `since` (the time of the peer mark, `0` when there is none); `owner_chat` — the owner's chat message started it; `peer` — a peer's post started it; `unknown` — the harness's record does not say.
For `claude` it is today's reader: the transcript's turn start and the owner's mid-turn typing, answering `owner` or `peer` and `unknown` for everything else.
Decided 06.12 by the maintainer: `claude` never answers `owner_chat`; the chat-started turn stays on the `.chat` mark for Claude Code for good.
Whether a mark can be trusted is the business of the proposal on forging the owner's word ([#124](https://github.com/lucard17/ai-most/pull/124)), not of this one.
For `codex` the turn label of #101 answers all four; until then `unknown`, which is today's behaviour.
How the policy uses the answer: `owner` passes the peer guard and clears the peer mark; `peer` holds the peer guard even if the mark is gone (a mark cleared or never written while the turn is still a peer's); `owner_chat` arms the confirmation guard; `unknown` falls back on the marks exactly as today.
Why `since` is a parameter: today's rule compares the turn start with the mark's time, and a reader that does not know it cannot tell the owner's turn after the mark from the peer's turn before it.
Otherwise (the bridge keeps `origin(path)` and asks the adapter for a transcript path): Codex has no transcript the bridge reads, and the adapter that owns the record is the one that can say what it holds.

### D4. `refuse(reason)` answers stdout, stderr and the exit code

`claude`: the `permissionDecision: deny` JSON on stdout, exit code 0; `codex`: the reason on stderr, exit code 2. `deny` calls it; the `turn_id` test leaves `hooks.py`.
A harness whose adapter has no `refuse` gets the Claude Code form.
It fails open: a harness that does not read it ignores the hook's stdout and runs the call, and `--check` names that harness as unguarded (D5); the exit code 2 form would be read by a harness that does not know it as a crash of the hook, which is no more of a refusal.
Plugin-based harnesses (opencode's `permission.ask`, pi's `tool_call` block) run no hook process; their plugin calls `aimost hook` as a subprocess and translates the answer, and `refuse` is the form that translation reads.

### D5. A harness that names none of the facts is not guarded, and the check says it and fails

The hook for such a harness lets the call through, as `peer_guard` lets through a session that is not a role; a line printed on every tool call would be noise.
The loud place is `aimost setup --check`: per bundled adapter and per adapter the wake registry names, one line per missing fact, in plain words — "the peer guard is not enforced for gemini sessions: its adapter names no WRITE_TOOLS" — and never a "guarded" line for a harness without `WRITE_TOOLS`.
Why not refuse everything in a peer turn when `WRITE_TOOLS` is missing: a harness whose hook is not even registered would be blocked by a rule it cannot reach, and a harness whose adapter is incomplete would stop working at all instead of working unguarded and named.
Why unguarded is acceptable at all: the alternative is no support for the harness, and the owner who runs one chose it; what is not acceptable is silence, which is the whole point of the line.
A harness whose adapter names no `role_of` is as unguarded as one without `WRITE_TOOLS`: no session is found to be a role, so every guard passes.
`turn_origin`, `READ_TOOLS` and `refuse` missing are lesser gaps and get their lines too: marks alone (fails closed, but a mark survives the owner's typing), every tool but the writing ones refused in a peer turn, and the Claude Code refusal form.
Decided 06.12 by the maintainer: `aimost setup --check` exits non-zero for a harness left unguarded, with the exit status of any other gap, and the plain line names what is unguarded.
Why: a person who runs `--check` in a script or a deploy must not read a green result over a harness that enforces nothing.
Cost: a machine with a half-finished adapter fails its check until the fact is named; that is the point.

### D6. Which harness is asking

Decided 06.12 by the maintainer: the hook command carries `--harness <name>` (`aimost-hook peer-guard --harness claude`), written in each harness's own hook registration; the plugin's `hooks/hooks.json` carries `--harness claude` on every guard.
Without the flag the old inference stays (`turn_id` in the input means Codex, its absence Claude Code).
An unknown name means "no facts" and D5. Why not an environment variable: a variable is inherited, so a Codex process started from a Claude Code session could apply Claude Code's facts to a harness that is not one; a flag sits in the registration of the one harness it names.
Cost: each harness's registration says its name once more; a registration without the flag still works as before.

### D7. The order with #101, and what each owns

This change owns: the interface, the four reads, the policy calling them, the `claude` facts, the `codex` `refuse`, `role_of` and `READ_TOOLS`, the check and the docs.
#101 owns: how Codex's turn label is written and read, and the `apply_patch` parser; both become entries in the codex adapter (`turn_origin` and `WRITE_TOOLS["apply_patch"]`) instead of branches in `hooks.py`.
Until #101, `codex` lists `Bash` only, so `apply_patch` in a peer turn is refused as an unlisted tool: stricter than today, and the strictness is the point.
If #101 merges first, its code sits in `hooks.py`, and the first task group here moves it into the adapter with its tests unchanged.
Duplicated requirements are avoided on purpose: the delta here says nothing of patch headers or of the label's storage.

### D8. In a peer turn only the listed tools pass; the hook sees every tool

Decided 06.12 by the maintainer.
The rule: the plugin registers the peer guard for every tool (matcher `.*`, or the harness's equivalent); in a peer turn a tool in `READ_TOOLS` or named by the owner in `<config>/peer-tools` passes, a tool in `WRITE_TOOLS` is checked as today, and anything else — an MCP tool, a tool the adapter has never heard of — is refused with a reason naming the tool and the adapter and saying what to add: a line with the tool's name in `<config>/peer-tools` if it never writes (the owner's file), or an entry in the bundled adapter's `WRITE_TOOLS` with its path reader if it does.
Outside a peer turn every tool passes as today.
A tool in `READ_TOOLS` passes before any role lookup or mark read, so it costs the hook only its start-up.
Why: a guard that passes what it does not know is the hole this change exists to close — `apply_patch` is the proof — and a wide matcher is what lets the hook see an MCP tool at all; this closes the known limit "MCP tools pass the peer guard unseen", and the task list drops that line from `docs/authority.md`.
What a wrong refusal costs: a harmless tool nobody listed is refused in a peer turn with a message that says what to add, one line in an adapter; a wrong allowance costs a peer's words writing into a repository.
What the wide matcher costs: the hook now starts on every tool call, not on four tools; measured 06.12 at about 0.11 to 0.14 s per call, almost all Python start-up (the adapter import is about 1 ms).
The other hook that already runs on every call (`inbox`, matcher `*`) pays the same price, so the added delay is one more start-up per call, not a new kind of cost: about 0.25 s of hooks per call instead of about 0.12 s.
Decided 06.12 by the maintainer: `<config>/peer-tools`, one tool name per line, blank lines and lines starting with `#` ignored, works like `<config>/peer-readonly` does for Bash commands.
A tool named there is added to the harness's `READ_TOOLS` for the peer guard, so it passes in a peer turn.
It only adds: it never removes a `WRITE_TOOLS` entry, and a `WRITE_TOOLS` tool named there stays checked as a writer.
A file that cannot be read leaves the adapter's lists in force, and `aimost setup --check` says so.
Why: an operator who relies on an MCP tool in a peer turn needs a way to say so without a code change, and the owner already has this road for commands.
Cost: the list is trusted as it stands, like `peer-readonly`; a name in it is believed to never write.
Whether the session itself can edit such owner files is the business of the separate proposal on forging the owner's word.
`Task` and `Agent` stay refused by default; the owner can name them there too.
Alternative rejected: allow unknown tools — the cost of being wrong is the asymmetric one.

### D9. The cost of reading an adapter on every call

`importlib.import_module` of an already imported module is a dictionary lookup, and a hook process imports once per call; the two bundled modules must import nothing heavy at module level.
Decided 06.12 by the maintainer: importing a bundled adapter module in a hook has a ceiling of 50 ms, held by a test that imports each bundled module in a fresh interpreter and compares its import time with the ceiling, so a later import of a big library into an adapter shows up as a red test and not as a slow shell.
The measured import is about 1 ms, so the ceiling leaves a wide margin and trips only on a real regression.

### D10. The role lookup is a fourth fact

Decided 06.12 by the maintainer: how a session's role is found is a fact of the harness, moved now.
The bundled adapter's function `role_of(hook_input)` answers the name the session carries or `None`; `hooks.role_of` asks it, then keeps the one rule that a name must be able to name an inbox (`inbox.role_name`).
For `claude`: `AIMOST_ROLE`, else the last custom title of the session's transcript, read by `claude_store` as `_title_of` does today.
For `codex`: `AIMOST_ROLE`, which its hook already uses to name the role to the bridge.
Why: the hook reads the title through `claude_store` for every harness today, which is a Claude Code transcript fact; a harness without such a transcript would find no role and be guarded by nothing.
A harness whose adapter has no `role_of` finds no role, so no guard applies to it, and `--check` says so (D5).
Cost: one more function per adapter, called on every guarded call; for `claude` the same read as today.

## Risks

- A `claude` fact that differs by a hair from today's behaviour weakens a guard quietly; the existing `PeerGuard`, `ConfirmGuard` and `turn_origin` tests are the oracle and must pass unchanged against the adapter's facts.
- The check's "which adapters" list reads the wake registry; a role whose adapter file fails to load is reported by the existing wake-failure alerts, not twice.
- A stand-in adapter in tests must go through the same bundled-module road, or the tests prove the wrong thing; D1's shadow test guards that road.
