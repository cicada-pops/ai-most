# The guards' harness facts come from the harness's adapter: `guard-seam`

## In plain words

The rules of the guards are one for every harness: a peer's chat post makes a turn read-only, the [owner](../../../../docs/glossary.md#owner)'s typing hands it back, a dangerous command needs the owner's button.
But four facts under those rules are Claude Code's, written into the hook code: which tools write files (and which are known not to), who started the turn, how a refusal looks, and how a session's role is found.
After this change each harness's bundled [adapter](../../../../docs/glossary.md#adapter) names those four facts, the hook reads them from it, and the rules stay in one place.
The seam is that place: the one spot where the hook asks the harness's adapter for those facts instead of knowing them itself.
Example: Codex edits files with `apply_patch`, a name the guard does not know, so a peer's post can make Codex patch any file; with the seam, a tool the adapter did not list is refused in a peer's turn, and the Codex change only adds one line to the Codex adapter.
An MCP tool is the same: today it passes the peer guard unseen, and after this change it is refused in a peer's turn until someone lists it.
A harness left unguarded is named by `aimost setup --check` in plain words, and the check fails.

## Why

The authority policy is harness-neutral by its requirements, and the code is not.
`peer_guard` in `src/aimost/hooks.py` knows four tool names (`Bash`, `Edit`, `Write`, `NotebookEdit`) and returns at once for any other, so a harness whose file tool has another name passes unchecked: Codex's `apply_patch` today, and every MCP tool, which the plugin does not even register the hook for.
The origin of a turn is read from a Claude Code transcript by `turn_origin` and `claude_store`; Codex has no reader, so its peer guard rests on marks alone, and a mark set by a peer's post survives the owner's typing.
A refusal is built in `deny` by testing for `turn_id` in the input, which is the one place where a second harness changed the hook.
The adapter contract covers wake, liveness, nudge, sessions and the `LIFECYCLE` constant and says nothing of guards, so each new harness (the open Codex change [#101](https://github.com/lucard17/ai-most/pull/101), `codex-integration`; opencode and pi, which can deny a tool call and see a turn start, see `docs/harnesses.md`) would add more branches to the hook.
`LIFECYCLE` already settled how a harness fact reaches a hook that runs on every tool call: a constant of the bundled adapter, read without calling a discovered one.
The guard's facts need the same road.

## What changes

- A bundled adapter MAY name four guard facts, each optional, the first of them as two constants: the constants `WRITE_TOOLS` (tool name to how its written paths are read) and `READ_TOOLS` (tools known not to write), the function `role_of(hook_input)` (how the session's role is found: for `claude` `AIMOST_ROLE`, else the transcript title), the function `turn_origin(hook_input, since)` (`owner`, `owner_chat`, `peer` or `unknown`), and the function `refuse(reason)` (the hook output that refuses a tool call in that harness).
- The hooks read them from the bundled module of the harness whose hook asks, never from a shadowing file in the adapters directory, as `LIFECYCLE` is read.
- `peer_guard`, `confirm_guard` and the owner-typed rule keep one policy and ask the four facts instead of the Claude Code literals; `deny` calls the adapter's `refuse`.
- The bundled `claude` adapter takes today's behaviour as its facts (its four tools, the transcript reader, the `deny` JSON); the bundled `codex` adapter takes exit code 2 and answers `unknown` for the origin until a turn source exists.
- The plugin registers the peer guard for every tool (matcher `.*`), and every hook command carries `--harness <name>` in the registration of the harness it belongs to; without the flag the old inference (`turn_id` means Codex) stays.
- In a peer turn a `READ_TOOLS` tool passes, a `WRITE_TOOLS` tool is checked as today, and anything else — an MCP tool, an unknown tool — is refused with a reason naming the tool and what to add; a listed writing tool whose paths cannot be read is refused.
  Outside a peer turn every tool passes.
  This closes the unknown-tool hole for every harness at once, and the known limit "MCP tools pass unseen" leaves `docs/authority.md`.
  The cost is a hook start on every tool call, about 0.11 to 0.14 s each (measured 06.12), almost all Python start-up.
- The owner adds tools known not to write in `<config>/peer-tools`, as `<config>/peer-readonly` does for commands: they pass a peer turn, a `WRITE_TOOLS` tool named there stays checked, an unreadable file leaves the adapter's lists in force and `--check` says so.
  The file is trusted as it stands; whether the session itself can edit such owner files is the business of the separate proposal on forging the owner's word ([#124](https://github.com/lucard17/ai-most/pull/124), `owner-word-forgery`).
- Importing a bundled adapter module in a hook has a ceiling of 50 ms, held by a test.
- `claude` does not answer `owner_chat`: the `.chat` mark stays the source for Claude Code.
  Whether a mark can be trusted is the business of the separate proposal on forging the owner's word.
- `aimost setup --check` names, per bundled adapter and per adapter the wake registry names, which of the four facts are missing and what that leaves unguarded, and exits non-zero for a harness left unguarded, as for any other gap.
- `docs/adapters.md` (the interface table and the section "The bundled adapters, exactly") and `docs/harnesses.md` (the decision next to the `LIFECYCLE` one) describe the facts.

The relationship to [#101](https://github.com/lucard17/ai-most/pull/101): this change makes the seam, and `codex-integration` fills the Codex side.
Its requirements on the turn label (`CodexTurnSource`) and on `apply_patch` (`CodexPeerGuard`) stay its own: once both are merged the label reader is the codex adapter's `turn_origin` and the patch parser is the entry `apply_patch` of its `WRITE_TOOLS`.
Which lands first does not matter to behaviour; the order that avoids rework is this change first, then #101 putting its code where the seam says (design D7).

## Impact

- Affected specs: `authority` (the peer guard, the owner's words, the confirmation button's refusal modified), `delivery` (a new requirement for the adapter's guard facts; the setup check modified).
- Affected code: `hooks/hooks.json` (the peer guard's matcher and the `--harness` flag), `src/aimost/hooks.py` and its entry point (the literals become calls, the flag is read), `src/aimost/adapters/claude.py` and `codex.py` (the facts), `src/aimost/turn_origin.py` (the transcript reader stays, called from the `claude` adapter), `src/aimost/firstrun.py` (the check lines).
- Affected docs: `docs/adapters.md`, `docs/harnesses.md`, `docs/authority.md` (the known limit about MCP tools goes).
- Tests: `tests/test_hooks.py` (GuardSeam; PeerGuard, ConfirmGuard unchanged and green), `tests/test_adapters.py` (GuardFacts; BundledDocs), `tests/test_setup.py` (GuardCheck).
- Operators: nothing to do on Claude Code; a role on a harness whose adapter names no `WRITE_TOOLS` or no `role_of` sees the new line in `aimost setup --check`, and the check fails until it is named; an MCP tool a Claude Code role calls in a peer turn is refused until the owner names it in `<config>/peer-tools`, one tool name per line.
  A shadowing adapter file that today relies on the hook asking it nothing is unaffected, because the hook never asked it.

## Out of scope

- The Codex turn label and the `apply_patch` parser, which are the requirements of #101.
- Bundled adapters for opencode and pi; their entries in `docs/harnesses.md` say what such an adapter could name.
