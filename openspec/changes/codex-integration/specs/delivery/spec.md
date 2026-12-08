## MODIFIED Requirements

### Requirement: Codex uses the same inboxes
For Codex (hook input with `turn_id`) the role name SHALL come from `AIMOST_ROLE`, and the inbox SHALL be handed over at the start of the turn (UserPromptSubmit) — except in a turn the *owner*'s own prompt started (*[turn label](../../../../../docs/glossary.md#turn-label)* `owner`), whose events SHALL wait for that turn's `Stop` and be handed there as a continuation, so the model takes them as a request of their own and not as context beside the *owner*'s prompt — after a tool call where the urgent events of the delivery rule apply (PostToolUse), and at its end (Stop).
After a tool call the hook SHALL answer in the shape the probe recorded Codex hands to the model (`hookSpecificOutput.additionalContext`); whether the model acts on it is the model's, so an event handed there SHALL be handed once more at the same turn's `Stop`, under a line saying it came after a tool call; because handing moves the read cursor, the hook SHALL keep the ids it handed after the turn's tool calls, by `turn_id`, and drop a record of another turn unread.
The hook input of a subagent's tool call (`agent_id` in the input) is passed over, as it is on Claude Code.

An agent outside Claude Code SHALL be woken through the *[wake registry](../../../../../docs/glossary.md#wake-registry)*: by a *[harness adapter](../../../../../docs/glossary.md#adapter)* that names its harness — the bundled `codex` one — or by its own `cmd` entry (which gets the role, the number of events and a prompt) where the *bridge* ships no *adapter* for the harness.
Where the hook format differs, events MUST NOT be swallowed silently.
A resume that Codex refuses because another process holds the session ("active writer" — an open terminal or app keeps it through `codex app-server`) SHALL be read by the codex *adapter* as a live session: the events stay unread, the dispatcher logs one line naming the session as held, and it does not count as a failed wake.

#### Scenario: the owner's own turn on Codex
- **WHEN** the *owner* types a prompt into a Codex session while a chat event waits in its inbox
- **THEN** the turn's `UserPromptSubmit` hands nothing, the model answers the *owner*, and the turn's `Stop` is blocked with the event, which the model then answers as a request of its own
Test: `tests/test_hooks.py` (CodexInbox.test_the_owners_turn_gets_its_events_at_stop) — NEW

#### Scenario: a Codex turn starts
- **WHEN** a role runs on Codex and starts a turn
- **THEN** unread inbox events are part of the turn's context
Test: `tests/test_hooks.py` (InboxHook: codex, ConfirmGuard: codex), `tests/test_dispatch.py` (OwnCommand)

#### Scenario: the session is open in the terminal or the app
- **WHEN** a Codex role's session is held by an open terminal or the desktop app, and an event for the role arrives
- **THEN** the dispatcher's resume is refused with "active writer", the log names the session as held, the event stays unread, and no wake failure is counted
Test: `tests/test_dispatch.py` (CodexWake.test_an_active_writer_is_a_live_session) — NEW

#### Scenario: an answer arrives while a Codex session works
- **WHEN** a Codex role is working, and an `answer` arrives in its inbox
- **THEN** it is in the session's context after its next tool call, in the shape Codex's `PostToolUse` accepts, a peer's post in an *owner*'s turn is not handed over, and at the same turn's `Stop` the answer is handed once more, marked as a repeat; at the `Stop` of a later turn it is not
Test: `tests/test_hooks.py` (CodexPostToolUse) — NEW

### Requirement: An adapter names the harness facts the guards rest on
A bundled *[adapter](../../../../../docs/glossary.md#adapter)* MAY name the four facts of its harness that the authority guards rest on (the first fact, which tools write and which only read, is two constants), which the hooks read from the bundled module of the harness whose hook asks — as they read `LIFECYCLE` — without calling a discovered *adapter* and never from a shadowing one, because a hook runs on every tool call, and importing a bundled *adapter* module in a hook MUST take at most 50 ms:
- `WRITE_TOOLS`, a mapping of the harness's tool names that write files or run commands to how their paths are read — the marker `"shell"` for a tool whose input carries a shell command, or a function of the tool's input and the working directory that answers the list of paths the call writes, or `None` when it cannot read them, and `READ_TOOLS`, the names of the tools known not to write; no name is in both;
- `role_of(hook_input)`, which answers the role name the session carries, or `None` — for `claude` the variable `AIMOST_ROLE`, else the session transcript's title;
- `turn_origin(hook_input, since)`, which answers who started the current turn from what the harness's own record shows — `owner`, `owner_chat`, `peer` or `unknown` — and never raises;
- `refuse(reason)`, which answers the hook output that makes the harness refuse a tool call, as a stdout text, a stderr text and an exit code.
The bundled `claude` *adapter* SHALL name them with the behaviour the guards had before the interface existed (the writing tools `Bash`, `Edit`, `Write` and `NotebookEdit`; the origin read from Claude Code's transcript, never `owner_chat`; the `permissionDecision: deny` JSON; the role from `AIMOST_ROLE` or the title) and a `READ_TOOLS` of the tools Claude Code documents as never writing (`Read`, `Grep`, `Glob`, `LS`, `NotebookRead`, `WebSearch`, `WebFetch`, `TodoWrite`, `BashOutput`, `ExitPlanMode`, `AskUserQuestion`, `ToolSearch`, `ListAgents`; not `Task`, `Agent`, `Skill`, `KillShell`, `SendMessage`, `Monitor`, the scheduling tools or an MCP tool), and the bundled `codex` *adapter* with its exit code 2 refusal, its role from `AIMOST_ROLE`, the writing tools `Bash` and `apply_patch` (the paths of a patch read from its headers), a `READ_TOOLS` of only the tools known not to write, and the origin read from the label the *bridge*'s prompt hook writes for the turn, `unknown` where there is none.
Any of the four is optional and a missing one is a shape of the harness, never a failure; what each missing one leaves unguarded is said by `aimost setup --check`.
A function that raises or does not answer within 1 s MUST be treated as a missing one for that call, and the guard decides on what remains (the marks, the refusal of the Claude Code form).
The policy these facts feed — the weight of words, the *[peer mark](../../../../../docs/glossary.md#peer-mark)*, the read-only list, the scratch directories and the confirmation button — is one for every harness and is not in an *adapter*.

#### Scenario: the facts are read from the bundled module
- **WHEN** an *adapter* file in the *adapters* directory shadows `codex` and defines its own `WRITE_TOOLS`, `turn_origin` and `refuse`
- **THEN** the hooks answer with the bundled *adapter*'s facts and the shadowing file is not imported by a hook
Test: `tests/test_hooks.py` (GuardSeam.test_a_shadowing_adapter_is_not_asked)

#### Scenario: a function of the facts raises
- **WHEN** the bundled *adapter*'s `turn_origin` raises for a hook input
- **THEN** the guard decides on the marks and the hook does not fail
Test: `tests/test_hooks.py` (GuardSeam.test_a_raising_origin_is_unknown)

#### Scenario: the bundled facts are documented
- **WHEN** a bundled *adapter* defines `WRITE_TOOLS`, `READ_TOOLS`, `role_of`, `turn_origin` or `refuse`
- **THEN** `docs/adapters.md` names it in the section "The bundled *adapters*, exactly", and the interface table lists the four
Test: `tests/test_adapters.py` (BundledDocs.test_the_constants_outside_the_interface_are_named_in_the_section, GuardFacts.test_the_interface_table_lists_the_guard_facts)

#### Scenario: the import stays cheap
- **WHEN** a bundled *adapter* module is imported in a fresh interpreter, as a hook does
- **THEN** the import takes at most 50 ms
Test: `tests/test_adapters.py` (GuardFacts.test_a_bundled_import_stays_under_the_ceiling)

#### Scenario: a tool is in only one list
- **WHEN** a bundled *adapter* names both `WRITE_TOOLS` and `READ_TOOLS`
- **THEN** no tool name is in both
Test: `tests/test_adapters.py` (GuardFacts.test_no_tool_is_both_read_and_write)

#### Scenario: the role is found through the adapter
- **WHEN** a session of the bundled `claude` *adapter* has `AIMOST_ROLE` unset and a custom title `dev` in its transcript, and again with `AIMOST_ROLE=ops` set
- **THEN** the role is `dev`, and `ops` the second time; for an *adapter* that names no `role_of` no role is found and no guard applies
Test: `tests/test_hooks.py` (GuardSeam.test_the_role_is_found_through_the_adapter)

#### Scenario: the codex adapter names its facts
- **WHEN** the bundled `codex` *adapter* is asked for its facts
- **THEN** `WRITE_TOOLS` lists `Bash` and `apply_patch`, `turn_origin` answers from the turn's label, and the import stays under the ceiling
Test: `tests/test_adapters.py` (CodexFacts) — NEW

#### Scenario: the hook command names its harness
- **WHEN** a guard runs as `aimost-hook peer-guard --harness codex`, and again without the flag with `turn_id` in the input, and with `--harness unknown-name`
- **THEN** the first and the second use the bundled `codex` *adapter*'s facts, the third has no facts and passes the call
Test: `tests/test_hooks.py` (GuardSeam.test_the_harness_flag_names_the_adapter)

#### Scenario: Claude Code behaves as before
- **WHEN** the existing peer-guard, confirm-guard and turn-origin tests run against the bundled `claude` *adapter*'s facts
- **THEN** they pass unchanged
Test: `tests/test_hooks.py` (PeerGuard, ConfirmGuard), `tests/test_turn_origin.py`

## ADDED Requirements

### Requirement: Setup writes the Codex hooks next to the owner's own
`aimost setup --codex` SHALL write the *[bridge](../../../../../docs/glossary.md#bridge)*'s hooks into Codex's user hooks file `$CODEX_HOME/hooks.json`: `inbox` for `UserPromptSubmit`, `PostToolUse` and `Stop`, `confirm-guard` and `quote-guard` for `PreToolUse` of `Bash`, and `peer-guard` for `PreToolUse` of every tool, the guards with `--harness codex`, and the handler of `PostToolUse` with `additionalContextLimit` `0` so that a batch is not cut, each calling the *bridge*'s *[shim](../../../../../docs/glossary.md#shim)* `<config>/codex/aimost-hook`, whose command does not change when the *bridge* is updated.
The *bridge*'s groups SHALL be appended after the *[owner](../../../../../docs/glossary.md#owner)*'s own for each event; every key, group and handler that is not the *bridge*'s MUST keep its content and its position, because Codex keys a hook's trust by its position.
A run that finds the *bridge*'s handlers present and current SHALL write nothing and say so; one that finds them stale SHALL rewrite only the *bridge*'s groups.
Every write SHALL be preceded by a copy `hooks.json.aimost-<UTC time>.bak` and done by atomic replace; a file that is not valid JSON MUST NOT be rewritten, and while the user's `config.toml` declares inline `[hooks]` the write SHALL be refused with the same block printed as TOML for the *owner* to add.
`aimost setup --codex --remove` SHALL remove only the *bridge*'s handlers and the groups that leaves empty, with the same backup, naming the *owner*'s groups whose position shifted.
Every handler SHALL carry a `statusMessage` naming it (`aimost: inbox`, `aimost: peer guard`, …), the only label Codex shows for a hook.
The *bridge* MUST NOT write hook trust and MUST NOT configure `--dangerously-bypass-hook-trust`; the result and `aimost setup --check` SHALL name the step that trusts the block — `/hooks` in the CLI, Settings → Hooks → Trust all in the desktop app — and say that an untrusted hook is skipped without a word.
`aimost setup --codex` and `--check` SHALL check that `aimost` resolves in a login shell, since Codex runs a session's commands through one, and name the fix where it does not.
Where `codex` is on `PATH` or `$CODEX_HOME` exists, `aimost setup --check` SHALL report the block as current, stale, partly present or missing, and `features.hooks` turned off, each with the command that fixes it; where the Python it runs on can read TOML (3.11 and later) it SHALL also say which of the block's handlers have a `trusted_hash` under `hooks.state` in `config.toml` — the *bridge* cannot recompute Codex's hash, so a handler with an entry is reported as trusted once, to be trusted again after any edit — and elsewhere say that it cannot tell.
A *bridge* handler copied into the hooks file by hand, without the *shim*, SHALL be kept as the *owner*'s, and `aimost setup --check` SHALL warn that both blocks call the inbox and offer to remove the hand-copied one. Test: `tests/test_codex_setup.py` (HooksFile), `tests/test_setup.py` (CodexCheck) — NEW

#### Scenario: the owner already has a hook
- **WHEN** `hooks.json` holds the *owner*'s `PreToolUse` group with matcher `^Bash$` and their own command, and the *owner* runs `aimost setup --codex`
- **THEN** the *owner*'s group keeps its content and key order and is still first under `PreToolUse`, the *bridge*'s groups follow it — the peer guard with matcher `.*` and `--harness codex` — a `.bak` copy of the old file exists, and the output names `/hooks` in Codex
Test: `tests/test_codex_setup.py` (HooksFile.test_owner_entries_kept) — NEW

#### Scenario: run twice
- **WHEN** `aimost setup --codex` runs a second time on the file it wrote
- **THEN** nothing is written, no new backup appears, and the output says the block is current
Test: `tests/test_codex_setup.py` (HooksFile.test_twice_is_a_no_op) — NEW

#### Scenario: a file the bridge cannot read
- **WHEN** `hooks.json` is not valid JSON, or the user's `config.toml` has a `[[hooks.Stop]]` table
- **THEN** the write is refused naming the parse error, or the inline table with the block printed as TOML; the file is unchanged
Test: `tests/test_codex_setup.py` (HooksFile.test_invalid_json_refused, HooksFile.test_inline_hooks_refused) — NEW

#### Scenario: remove
- **WHEN** the *owner* runs `aimost setup --codex --remove` and one of their `Stop` groups follows the *bridge*'s
- **THEN** only the *bridge*'s handlers are gone, the *owner*'s groups are unchanged in content, and the output names the `Stop` group whose position shifted and says `/hooks` asks to trust it again
Test: `tests/test_codex_setup.py` (HooksFile.test_remove_keeps_owner_entries) — NEW

#### Scenario: an update does not ask for trust again
- **WHEN** the plugin is updated and `aimost setup --fix` runs
- **THEN** `<config>/codex/code-root` names the new code and the hook commands in `hooks.json` and the *shim*'s content are unchanged
Test: `tests/test_codex_setup.py` (HooksFile.test_update_keeps_commands) — NEW

#### Scenario: Codex installed, block missing
- **WHEN** `codex` is on `PATH`, `hooks.json` has no *bridge* handler, and the *owner* runs `aimost setup --check`
- **THEN** a failure line names `aimost setup --codex`; on a machine without Codex no Codex line is printed
Test: `tests/test_setup.py` (CodexCheck.test_missing_block, CodexCheck.test_no_codex) — NEW

#### Scenario: a hand-copied block beside the bridge's
- **WHEN** `hooks.json` holds a hand-copied `aimost-hook inbox` handler and the *bridge*'s own block, and the *owner* runs `aimost setup --check`
- **THEN** a warning says both call the inbox and names the hand-copied handler to remove; an event in the inbox is handed once
Test: `tests/test_setup.py` (CodexCheck.test_hand_copied_block_warned), `tests/test_hooks.py` (InboxHook: codex, two hooks one event) — NEW

#### Scenario: trusted or not
- **WHEN** the Python is 3.11 or later and `config.toml` holds no `hooks.state` entry for the block's handlers, and again with a `trusted_hash` entry for each
- **THEN** `aimost setup --check` says the block is not trusted, and then that it was trusted; on an older Python it says it cannot tell; each time it names `/hooks` and Settings → Hooks
Test: `tests/test_setup.py` (CodexCheck.test_trust_state) — NEW

#### Scenario: the hooks carry their names, and `aimost` is in reach
- **WHEN** `aimost setup --codex` writes the block on a machine where `bash -lc 'command -v aimost'` prints nothing
- **THEN** every handler of the block has a `statusMessage` starting with `aimost:`, and the output names the login-shell fix for `aimost`
Test: `tests/test_codex_setup.py` (HooksFile.test_handlers_are_named, HooksFile.test_login_shell_path) — NEW
