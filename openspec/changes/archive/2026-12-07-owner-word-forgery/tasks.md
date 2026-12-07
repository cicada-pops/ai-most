# Tasks — the bridge trusts only what the chat server attests

## 1. Read what the live system does (no code)
- [x] Read the author of a command post and of a press on a live installation, and whether the edge account may post into a thread of a channel it is not a member of; answer Q3 (Q1, Q2, Q4 are decided).
- Verify: `AIMOST_IT=1 python3 -m unittest tests.test_edge_it -v` — the author of a command post and a press is printed by a probe added to the test; the answer is written into the design.
- [x] Check by hand whether a hook can reach the network under the harness's sandbox, with a hook that asks the chat server once; answer Q6 and, with the same hook, whether it reaches the bridge's state path (Q8).
  Not verified on a sandboxed harness; this machine runs hooks unsandboxed (the design says so next to Q6 and Q8).
- Verify: the hook's output is pasted into the design next to Q6 and Q8.

## 2. Red tests first
- [x] `tests/test_link.py`: a command post authored by any bot (an own bot, another bot) with a valid signature and `caller` the owner is not run, is marked done and leaves a `not-routed` record `command-not-from-edge`; one authored by the edge account still runs (`bridge` and `session` kinds).
- [x] `tests/test_confirm.py`: `request` does not return on a bot-patched `aimost_confirm` naming the owner; it returns on the edge's record naming an allowed user; a typed `yes` or a reaction does not confirm (a button is required), and a `yes` in a thread for another question counts for nothing.
- [x] `tests/test_waiting.py`: an answer in a bot-patched `aimost_answers` does not reach the inbox; the edge's record does; the owner's typed answer and ✅ reaction do.
- [x] `tests/test_confirm.py`: `spend` refuses a hand-written mark (no record, a record by a bot, a record of another confirmation, an old record, a server that does not answer) and accepts a mark with a good record once.
- [x] `tests/test_confirm.py`: `spend` compares the file's `commands` and `merges` with the block in the attested record; a marks file that lists more is refused; a record whose text hash differs from the post's text, or a press on a post whose author is not the bot of that role, is refused.
- [x] `tests/test_confirm.py`: a spent record stays spent when the marks file is set back to `used: false` (the per-command ledger, Q8): a `ran` list cut back in the marks file does not let a command run twice.
- [x] `tests/test_waiting.py`: a `done` mark on an answer counts only when the plugin it names says over the server that it recorded the answer; "no", an error or no reply does not count (design D7).
- [x] `tests/test_waiting.py`: a post whose properties claim a press with no record of the edge leaves one `not-routed` record `press-not-attested` and no `answer` event.
- [x] `tests/test_waiting.py`: `aimost_waiting_drop`, `aimost_waiting_snooze`, `aimost_discuss` written by a bot do nothing; the edge's records do.
- [x] `tests/test_link.py`: a bot-patched property does not reset the loop guard (`owner_touched`).
- [x] `tests/test_edge.py`: a press leaves the edge-authored record with the pressing user's id taken from the callback; a press by a non-addressee leaves none.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_link tests.test_confirm tests.test_waiting tests.test_edge -v` — the new cases fail on the current code, the existing ones stay green.

## 3. The edge records the press as an attested post
- [x] The edge writes the press record as a reply of the edge account (design D2) next to the properties it already writes, carrying the command block the owner saw verbatim, the `merges` line, the text hash and the role, read from the server at press time; it refuses a press on a post whose author is not the bot of that role.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_edge -v` — green.

## 4. The bridge reads only attested presses
- [x] One helper returns the attested presses of a post; `confirm.request`, `waiting.on_answers`, the readers in `link.py`, `prefixsuggest`, `looparb`, the loop guard and the plugin grants use it (design D3).
- [x] `on_command` accepts only the edge account's posts; the edge account is the connection setting `EDGE_ACCOUNT`, resolved once to an id by setup and stored next to the owner's id (Q1).
- [x] The mark carries the record id; `spend` checks it online, compares the file's `commands` and `merges` with the record and records each command run in the bridge's ledger (design D5, Q8); a dangerous command with the server unreachable is refused after about 5 seconds with "chat unreachable, retry later".
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_link tests.test_confirm tests.test_waiting tests.test_hooks -v` — green.

- [x] `done` answers: the bridge asks the plugin named by the mark's value over the server before it counts the answer; "no" or an error does not count (design D7, Q10).
- [x] `aimost setup` resolves `EDGE_ACCOUNT` to an id; `aimost setup --check` warns when the edge container is reachable by the session's user (container-runtime access together with a local chat server).
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_setup tests.test_waiting -v` — green.

## 5. Documents
- [x] `SECURITY.md`, `docs/authority.md` section 7, the glossary terms, the two backlog lines (written with this proposal).
- [x] At archive the deltas move into the canon; the version note names the open confirmations of Q7.
- Verify: `AIMOST_IT=0 python3 -m unittest tests.test_openspec_shape tests.test_glossary tests.test_prose_lines` — green.

## 6. Whole suite
- Verify: `AIMOST_IT=0 python3 -m unittest discover -s tests -t tests` — green (two known flaky tests: rerun once).
