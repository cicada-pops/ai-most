# Tasks — session-contract

Order: the survey's eight migration steps, smallest first.
Groups 1, 2, 3, 6, 6b, 6c and 7 are this repo's.
Groups 6, 6b and 6c are one core interface group: the three capabilities the dispatcher asks of every harness — state, the list of sessions, and the nudge — and group 6c is not optional and not last among them.
Groups 4, 5 and 8 belong to the session plugin's repo and go over as the hand-off note; they are listed so that the order and the dependencies are in one place, and none of their boxes is ticked here.
Group 5 can be released only after group 6 is, because until then a shadowing `claude` adapter file is not asked about liveness.

## 1. The latest name decides (red first) — this repo

- [x] Write the failing tests first: `tests/test_adapters.py` (Find: a session renamed away from the role is not the role's session and the role is "nobody to wake"; two sessions that both end with the role's title give the newer; a session whose title text appears inside a message but is not a title record; a title record in the middle of a very long transcript), `tests/test_connections.py` (SessionCwd: the same cases for the directory lookup, and the cache does not keep a renamed-away answer past its lifetime).
- [x] `connections`: one function that takes the candidates of `_find_transcripts` and keeps those whose last `custom-title` record names the role, streaming only the title records (no transcript read whole).
- [x] `adapters/claude.py` `find` and `connections.session_cwd` use it.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters -k test_connections` — the check must catch: a renamed-away session resumed, a title quoted in a message taken as the title, the older of two sessions chosen, and a transcript read whole into memory.

## 2. A background session is refused `cli` in one place (red first) — this repo

- [x] Write the failing tests first: `tests/test_commands.py` (Mode: `/agent mode <role> cli` and `aimost inbox mode <role> cli` both refuse a live background session with the same reason and leave the label alone; a closed session is not refused; `chat` and `auto` are never refused), `tests/test_inbox.py` (the CLI exit code 3 and the one-line reason).
- [x] One function that answers "is the role's live session background" from the list the bridge reads today; `link._mode` and `cli_inbox` call it.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_commands -k test_inbox` — the check must catch: a `cli` label written for a live background session through the command line, a refusal that differs between the two doors, and a refusal of a closed session.

## 3. The lifecycle words are the harness's, the owner adds (red first) — this repo

- [x] Write the failing tests first: `tests/test_turn_origin.py` (TypedInTurn: the default three do not count as typing; a word added by `<config>/lifecycle` and by `AIMOST_LIFECYCLE` does not count either, and the three still do not; a word not listed does; a malformed file leaves the harness's list and does not raise; a word named by one bundled adapter's `LIFECYCLE` does not count in that harness's session and counts in another's).
- [x] Bundled adapters: a module constant `LIFECYCLE` — `claude`: `wake-up`, `compact`, `self-compact`; `codex`: `compact` and the plugin's `wake-up`, `self-compact` (the plugin types them into any pane).
- [x] `turn_origin`: the pattern is the harness's list plus the owner's additions, built once per process and harness.
- [x] `docs/adapters.md` or the hook docs: one sentence naming the setting for plugin authors.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_turn_origin` — the check must catch: a listed command that counts as the owner typing, an empty or broken file that empties the list, a file that replaces the harness's list instead of adding to it, and a default that changed.

## 4. Plugin: one verb resumes and one says who is live — hand-off
Moved to the session plugin's repo at the archive of 2026-12-06; not part of this repo's close-out.

- [ ] `aia session resume <name>`: stop if needed, start with the recipe's agent and the working directory the recipe records, wait for the new id, move the work home's pin to it; `aia session live <name> --json` and `aia session sessions --json`, tri-state (no answer is not "nobody").
- [ ] The plugin's `claude.agents` stops conflating "silent" with "none".
- [ ] One reader for the title by session id and one for the session by name (the last title decides), replacing `tab._title`.

Verify: the plugin's own test run; the check must catch a resume that leaves the pin on the old id, a hung `claude agents` read as "nobody is alive", and a second title reader.

## 5. Plugin: the `claude` adapter file — hand-off
Moved to the session plugin's repo at the archive of 2026-12-06; not part of this repo's close-out.

- [ ] A file the plugin's setup installs into the adapters directory, answering `wake`, `live`, `sessions`, `hint`, `find` and (after group 6c) `nudge` through group 4's verbs, as a subprocess with JSON; a missing optional function is a shape.
- [ ] A check that the bridge is not older than the interface it needs, told in one line; never a failure of the role.

Verify: with the file installed on a disposable home, the bridge's own `tests.test_adapters.FixtureAdapter` run against it passes, and a role whose session was resumed by the bridge keeps its home pin.

## 6. The dispatcher asks the adapter's `live()` for every harness (red first) — this repo

- [x] Write the failing tests first: `tests/test_adapters.py` (Shadow: a `claude.py` in `$AIMOST_ADAPTERS_DIR` whose `live` answers `busy` is heard by the dispatcher, and a `claude.py` without `live` makes the role fire-and-forget; an unlisted role is answered by the discovered `claude` adapter), `tests/test_dispatch.py` (Wake: five roles with unread events cause one `claude agents --json` call in one pass; a silent query leaves only that harness's roles alone and the `cmd` and other adapters go on; busy with a finished turn is woken; busy with a running turn is not; a live adapter that raises is an `adapter` failure of its role only).
- [x] `adapters/claude.py`: `live` with the busy-after-turn rule moved in from `_resolve_busy`, and the per-pass snapshot with `AIMOST_LIVE_TTL_S`.
- [x] `dispatch._one`: remove `own_list`; `_pass_once` no longer reads the list itself; the generic hourly line for an adapter that did not answer.
- [x] `docs/adapters.md`: the interface table with the meaning of `live` and of "idle".

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters -k test_dispatch` — the check must catch: a shadowing adapter whose `live` is ignored, five queries in one pass, a busy session with a finished turn that is not woken, a silent harness that stops the others, and a transcript read by the dispatcher.

## 6b. The sessions of a harness in one neutral row (red first) — this repo

- [x] Write the failing tests first: `tests/test_activity.py` (the bot status and the waiting reminder are computed from `sessions()` rows of the discovered `claude` adapter; an adapter without `sessions` gives no status and no error), `tests/test_dispatch.py` (a live role session or a background session without a label becomes `chat` from the row's `background` and `role_session`), `tests/test_commands.py` (the group 2 function reads the row).
- [x] `adapters/__init__`: `sessions` is optional, bounded, `None` when it did not answer.
- [x] `activity._states`, `status_sync`, `waiting_notify`, `link._mode` and the label default of `_one` read the rows; the `agentSetting` sniffing in `_one` is deleted.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_activity -k test_dispatch -k test_commands` — the check must catch: a status computed from the raw agents list, a background session left without the `chat` default, and an adapter without `sessions` that raises.

## 6c. The nudge, a capability of the harness, in the core interface group (red first) — this repo

- [x] Write the failing tests first: `tests/test_dispatch.py` (Courier: every existing scenario unchanged through the adapter's `nudge`; a `target` verdict is a failure of kind `-p` and the model messenger is not run; a `fault` verdict is a failure of kind `courier`, then `nudge(..., fallback=True)` is called when the adapter's signature accepts it; an adapter without `nudge` leaves a live session to its own hooks and a live role of an adapter that is not `claude` is nudged by its own `nudge` when it has one; the dispatcher imports no courier and runs no `claude` for a role of another adapter; the sent-wake record carries the adapter's name; the cursor, not the verdict of the adapter, decides that a nudge was read), `tests/test_adapters.py` (FixtureAdapter with a `nudge`, and one without `wake`: a closed role of it gets the "nobody to wake" message with its hint), `tests/test_wakecourier.py` (the courier is reached only from the `claude` adapter: a source scan finds no other importer).
- [x] Move into the bundled `claude` adapter's `nudge`: the courier launch with its version guard (`_courier_wake`, `_version_change`, `_record_version`), the model messenger with `AIMOST_WAKE_COURIER`, `AIMOST_WAKE_MODEL` and the owner's `--settings`, the `crossSessionInbound` hint of an unread message and the text of the courier alert; the adapter returns the verdict and a one-line note.
- [x] Keep in the dispatcher: the streaks and the alerts (`wake_failed`, `wake_ok`, the held-back alert of kind `courier`), the floors, the order of the two tries and the verdict `read` by the inbox cursor (`armed`, `verify`); the kinds `-p` and `courier` keep their names.
- [x] `dispatch._one`: the live idle path asks `nudge` of the role's adapter for any harness; the line that returns for a live session of an adapter that is not `claude` is removed; `wake` is optional.
- [x] `docs/adapters.md`: the interface table with `nudge` and its verdicts and the fallback keyword, the section "What the bridge needs from a harness" in words an adapter's author reads, and the `nudge` rows of the two bundled adapters.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_dispatch -k test_wakecourier -k test_adapters` — the check must catch: a changed failure kind, a model messenger run after a `target`, a credential in the courier's environment, a courier or a `claude` run for a role of another adapter, a live session of an adapter without `nudge` that is nudged anyway, and a nudge judged read by the adapter's word and not by the cursor.

## 6e. The installation's defaults: harness and relaunch (red first) — this repo

- [x] Write the failing tests first: `tests/test_adapters.py` (Shadow: with `AIMOST_DEFAULT_ADAPTER=codex` an unlisted role and an entry naming no adapter are asked of `codex`, the "nobody to wake" hint is the `codex` one; unset, both are `claude`), `tests/test_dispatch.py` (Wake: `AIMOST_DEFAULT_RELAUNCH=on` resumes an entry with no `relaunch`, an entry's `warn` or `off` wins over it, an unlisted role is never launched; unset, an absent value is `warn`), `tests/test_wake_readers.py` (a value that is not `on`, `warn` or `off` is named in the log and read as `warn`).
- [x] `wake_registry`: the absent `relaunch` reads `AIMOST_DEFAULT_RELAUNCH`; the absent adapter reads `AIMOST_DEFAULT_ADAPTER`.
- [x] `dispatch._one`: an unlisted role uses the default adapter for `live` and `hint`.
- [x] `docs/adapters.md`: the two settings and their precedence, next to the other wake settings.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters -k test_dispatch -k test_wake_readers` — the check must catch: a `claude` hint for an unlisted role of a `codex` installation, an entry's own `relaunch` overridden by the default, and an unlisted role launched.

## 6d. The bundled adapters are documented, and a test keeps it so (red first) — this repo

- [x] Write the failing tests first: `tests/test_adapters.py` (BundledDocs: `test_every_bundled_adapter_has_a_column` — for each name in `adapters.BUNDLED`, the table "The two adapters side by side" of `docs/adapters.md` has a column headed by that name; `test_the_documented_methods_equal_the_code` — for each such column, the rows named `wake`, `live`, `find`, `hint`, `sessions`, `nudge` whose cell does not begin with "Absent" equal the callables the module defines among them, so a function added to `claude.py` with the document unchanged is red, and a documented function the module lacks is red; a fixture module with an extra `sessions` proves the comparison is not vacuous).
- [x] Keep the section in step with each group that changes a bundled adapter: groups 1, 6, 6b, 6c and 7 edit it in the same commit as the code.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters` — the check must catch: a bundled function missing from the document, a documented function the module does not define, and a bundled adapter with no column.

## 7. One home for the harness's stores (red first; needs the owner's answer to Q1) — this repo

- [x] Write the failing tests first: `tests/test_adapters.py` (Seam: no module of `src/aimost` but `claude_store.py` globs `projects/*/<id>.jsonl` or reads `~/.claude/sessions`; `CLAUDE_CONFIG_DIR` is honoured by every reader), `tests/test_hooks.py` (RoleName: the title is read once incrementally and the cache survives a rename; `AIMOST_ROLE` still wins), `tests/test_activity.py` (the last action of a session through the one reader).
- [x] `claude_store.py`: the transcript path, the title with the incremental cache, the first working directory, the registry file, the parse of the agents list, the tail.
- [x] Delete `inbox.transcript_of` and the body of `inbox.session_name`, `dispatch.transcript_of`, `activity._transcript`, the inline glob of `activity.last_action`; `hooks` and `connections` call `claude_store`.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests -k test_adapters -k test_hooks -k test_activity -k test_connections` — the check must catch: a second reader of the transcript path, a title read from the whole file on every tool call, and a `CLAUDE_CONFIG_DIR` ignored by one of the readers.

## 8. Plugin: the two guards and the leaking role variable — hand-off
Moved to the session plugin's repo at the archive of 2026-12-06; not part of this repo's close-out.

- [ ] The plugin's Stop guard steps aside for a session that `aimost inbox mode <name>` reports in chat with a bot, and counts an `aimost post --ask` call of the turn as asking.
- [ ] The plugin drops `AIMOST_ROLE` from the environment of a session it starts when the variable names another session.

Verify: the plugin's own test run; the check must catch a chat-mode turn blocked for the question it asked through `aimost post --ask`, and a started session that names itself by its starter's role.

## 9. Close out — this repo

- [x] `bin/reformat-prose` over the touched docs; `tests.test_openspec_shape`, `tests.test_glossary`, `tests.test_prose_lines`.
- [x] Archive the change after group 7 and the owner's acceptance of the plugin's groups; the plugin's three groups are tracked in its own repo.

Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — the whole suite is green, twice for the two known flaky tests.
