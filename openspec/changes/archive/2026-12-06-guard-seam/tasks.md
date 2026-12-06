# Tasks — guard-seam

Builds on main at be14839. The Codex turn label and `apply_patch` parser stay the tasks of `codex-integration` (#101); group 4 here moves them into the adapter if they land first.

## 1. The interface and the claude facts, behaviour unchanged (red first)

- [x] Write the failing tests first: `tests/test_hooks.py` (GuardSeam: a listed writing tool of a stand-in harness is guarded, an unlisted tool is refused in a peer turn and passes otherwise, a `READ_TOOLS` tool passes in a peer turn, a tool named in `<config>/peer-tools` passes and one not named is refused with a reason naming `peer-tools`, a `WRITE_TOOLS` tool named there stays checked, an unreadable file changes nothing, `Task` and `Agent` are refused in a peer turn, unreadable paths are refused, a shadowing adapter is not asked, a raising `turn_origin` is `unknown`, the refusal form comes from the adapter's `refuse`, the role is found through the adapter's `role_of`, the origin answer holds the guard without the mark, `unknown` falls back on the marks) and `tests/test_adapters.py` (GuardFacts: the bundled `claude` names `WRITE_TOOLS` with today's four tools, `READ_TOOLS`, `role_of`, `turn_origin` and `refuse`; no tool is in both constants; `claude` never answers `owner_chat`; a bundled adapter imports in a fresh interpreter within 50 ms).
- [x] `src/aimost/adapters/claude.py`: `WRITE_TOOLS`, `READ_TOOLS` (`Read`, `Grep`, `Glob`, `LS`, `NotebookRead`, `WebSearch`, `WebFetch`, `TodoWrite`, `BashOutput`, `ExitPlanMode`, `AskUserQuestion`, `ToolSearch`, `ListAgents`), `role_of` (`AIMOST_ROLE`, else the transcript title through `claude_store`), `turn_origin` (calls the transcript reader of `turn_origin.py`), `refuse` (the `deny` JSON); light imports only.
- [x] `src/aimost/hooks.py`: one function that reads the facts of the harness from its bundled module (as `_harness_words` reads `LIFECYCLE`), and `peer_guard`, `confirm_guard`, `role_of` and `deny` using it; a `READ_TOOLS` tool returns before any role lookup; the `Bash`/`Edit`/`Write`/`NotebookEdit` literal, `_title_of` and the `turn_id` test leave the guards.
- [x] `src/aimost/hooks.py`: read `<config>/peer-tools` as `peer-readonly` is read, add its names to the harness's `READ_TOOLS` for the peer guard only, never to or over `WRITE_TOOLS`, and fall back on the adapter's lists when the file cannot be read.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_hooks -k test_adapters` — the check must catch: a tool name left as a literal in `peer_guard`, an unlisted tool or an MCP tool let through in a peer turn, a read tool that costs a role lookup, a `peer-tools` line that lifts a writer, an unreadable `peer-tools` that opens the guard, a refusal that does not name `peer-tools`, a shadowing adapter file imported by a hook, a refusal built outside the adapter, a role found outside the adapter, an adapter import over 50 ms, and any change of `PeerGuard` or `ConfirmGuard` results for Claude Code.

## 2. The harness is named by the hook command (red first)

- [x] Write the failing tests first: `tests/test_hooks.py` (GuardSeam: `--harness codex` uses the codex facts with or without `turn_id`, no flag keeps `turn_id` meaning Codex, an unknown name has no facts and passes) and `tests/test_plugin.py` (every guard command in `hooks/hooks.json` carries `--harness claude`; the peer guard's matcher is `.*`).
- [x] `bin/aimost-hook` and the hook entry point in `src/aimost/hooks.py`: read `--harness <name>`; `hooks/hooks.json`: add the flag to every guard command and widen the peer guard's matcher to `.*`.
- [x] The Codex hook registration the `codex` adapter prints or writes carries `--harness codex`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_hooks -k test_plugin` — the check must catch: a guard command registered without the flag, a matcher that leaves an MCP tool unseen, a flag that an inherited environment variable can override, and a flagless Codex call that loses its `turn_id` inference.

## 3. The codex facts (red first)

- [x] Write the failing tests first: `tests/test_adapters.py` (GuardFacts: the bundled `codex` names `refuse` as exit code 2 with the reason on stderr, `WRITE_TOOLS` with `Bash`, an empty `READ_TOOLS`, `role_of` from `AIMOST_ROLE`; its `turn_origin` answers `unknown`) and `tests/test_hooks.py` (GuardSeam: an `apply_patch` call in a peer Codex turn is refused as an unlisted tool, in an owner turn it passes).
- [x] `src/aimost/adapters/codex.py`: the facts, as in the tests.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters -k test_hooks` — the check must catch: a Codex refusal that is not exit code 2, and a Codex peer turn in which `apply_patch` passes.

## 4. Order with `codex-integration`

- [ ] If #101 is merged first: move its turn label reader into the codex adapter's `turn_origin` and its patch parser into `WRITE_TOOLS["apply_patch"]`, its tests unchanged, and fill the codex `READ_TOOLS` from its tool list; if this is first, leave a line in #101's proposal Impact naming the places.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k CodexTurnSource -k CodexPeerGuard` — the check must catch: a label reader or a patch parser left in `hooks.py`.

## 5. The setup check names the unguarded and fails (red first)

- [x] Write the failing tests first: `tests/test_setup.py` (GuardCheck: an adapter in the wake registry with none of the facts is named with what it leaves unguarded and the exit status is non-zero; the bundled adapters print nothing and exit zero; an unreadable `peer-tools` is named; a missing `role_of`, `READ_TOOLS`, `refuse` or `turn_origin` has its own line; no "guarded" line without `WRITE_TOOLS` or `role_of`).
- [x] `src/aimost/firstrun.py`: the lines (also one for an unreadable `peer-tools`) and the exit status, per bundled adapter and per adapter the wake registry names.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_setup` — the check must catch: silence about a harness without `WRITE_TOOLS` or `role_of`, a line that calls it guarded, a zero exit status over an unguarded harness, and a line for a bundled adapter that names its facts.

## 6. Documentation

- [x] `docs/adapters.md`: five rows in the interface table (`WRITE_TOOLS`, `READ_TOOLS`, `role_of`, `turn_origin`, `refuse`, all optional, read from the bundled module without calling it); in "The bundled adapters, exactly" one row per fact for each bundled adapter, with `WRITE_TOOLS` and `READ_TOOLS` added to the constants the section must name.
- [x] `tests/test_adapters.py`: add `WRITE_TOOLS` and `READ_TOOLS` to the constants tuple of `BundledDocs.test_the_constants_outside_the_interface_are_named_in_the_section`, and keep `test_the_documented_methods_equal_the_code` green (the facts are not among its `METHODS`).
- [x] `docs/harnesses.md`: a decision next to "The harness names its lifecycle commands", and the "Deny a tool call" and "Hook at the start of a turn" rows pointing at it.
- [x] `docs/authority.md`: add `<config>/peer-tools` next to `peer-readonly` (section 3, and trusted "as it stands" in the known limits); drop the known limit "The peer guard checks four tools.
  Any other tool a harness offers, such as an MCP tool, passes without a look", and say that a tool nobody listed is refused in a peer turn.
- [x] Run `python3 -I bin/reformat-prose --check openspec docs README.md`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k BundledDocs -k test_glossary -k test_openspec_shape -k test_prose_lines` — the check must catch: a guard fact the section does not name, a broken glossary link, a requirement without its test line, prose that is not one sentence per line, and `docs/authority.md` still saying that MCP tools pass unseen.
