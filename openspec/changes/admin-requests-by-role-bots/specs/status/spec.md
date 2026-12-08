## MODIFIED Requirements

### Requirement: A rename moves the role's local state in a fixed order and resumes
The local half of a rename SHALL, with the units `aimost-link.service` and `aimost-dispatch.service` that were active stopped for its duration and started again afterwards (also when a step fails), move in this order: the token file and the connection file's entries naming the role exactly (`SESSIONS`, `EXCLUDE`, `RELAY`, `CO_OWNERS`, `CONFIRMERS`, `HOURS`, `CHANNEL_OWNERS`, `BOT_SHARED`, `THREAD_ROUTE`, and the login in `BOT_SERVICE`), rewritten in place; the *[wake registry](../../../../../docs/glossary.md#wake-registry)* entry through `aimost wake show`, `add` and `rm`, the new entry added before the old one is removed; under the inbox directory `<old>.jsonl`, `.cursor`, `.mode`, `.mute`, `.follow`, `.held` and the role's keys in `wake-failures.json`; under the marks directory `<old>.chat`, `.peer`, `.owner-words`, `.owner-at` and the directory `<old>/`; under the state directory `activity/<old>.json` with its `name` field, the role's keys in `activity/status.json` and `activity/waiting.json`, `hours/<old>.json`, `asks/<old>.jsonl` and `link/<connection>.<old>.json`.
Entries of the connection file that are patterns SHALL be named, not rewritten; on a *bridge* without the registry writer the wake list SHALL be named, not touched.
A rename record under the state directory SHALL exist from before the first write until after the last, so a run stopped anywhere — the server renamed and nothing local moved included — finishes on the next run of the same command.
Each step SHALL check presence first and report "moved" or "not there"; a rerun that finds the record SHALL finish the rename and say what was moved and what was not there, and a rerun of a finished rename without its record SHALL be refused with exit 10 ("not in the chat") and write nothing, because the new role's own token proves nothing about connection entries and shared-file keys that name a role no longer on this machine.
An event log appended under the old name after the move SHALL be appended to the new one by the next run; any other old-name file found next to its new-name file SHALL be named and left.
Files of other roles and the keys of other roles in the shared files MUST NOT change. Test: `tests/test_botadmin.py` (RenameLocal)

#### Scenario: stopped after the server, run again
- **WHEN** the first run patched the *[bot](../../../../../docs/glossary.md#bot)* and failed before moving the token file, and the *[owner](../../../../../docs/glossary.md#owner)* runs the same command again
- **THEN** the second run reports the server step done ("@owner-ai-delegate already, same id"), moves every local item, starts the units it stopped and exits 0; a third run, the record gone, is refused with exit 10 and writes nothing
Test: `tests/test_botadmin.py` (RenameLocal.test_resume_and_twice)

#### Scenario: the units are stopped meanwhile
- **WHEN** the *bridge* and the dispatcher are active and a step of the local half fails
- **THEN** both were stopped before the first local move and are active again after the run
Test: `tests/test_botadmin.py` (RenameLocal.test_units_restarted_on_failure)

#### Scenario: a neighbour role is untouched
- **WHEN** roles ext-ai and review share the inbox, marks and activity directories and the `CONFIRMERS` key, and ext-ai is renamed
- **THEN** every file of review and its keys and entries are byte-identical before and after, and `CONFIRMERS=ext-ai:ann,review:bob` becomes `CONFIRMERS=ai-delegate:ann,review:bob`
Test: `tests/test_botadmin.py` (RenameLocal.test_neighbour_untouched)

#### Scenario: a stray old-name event
- **WHEN** after a finished rename another session appends an event to `ext-ai` and the *owner* runs the command again
- **THEN** the event is appended to `ai-delegate.jsonl` after its last line, `ext-ai.jsonl` is gone, and the cursor is unchanged
Test: `tests/test_botadmin.py` (RenameLocal.test_stray_event_merged)

### Requirement: The bridge suggests the prefix rename after the owner's login changed
The *[bridge](../../../../../docs/glossary.md#bridge)* SHALL check, at its start and then once an hour per connection, whether the *owner*'s login changed.
The *owner* id is the id `OWNER` answered the first time it named a person, remembered in `<state>/link/<connection>.owner.json`.
Without that memory the person `OWNER` answers as is the *owner* and is remembered from then on; the *bots*' *owner* as the admin token of this machine reads it (`GET /bots/{id}`) never takes the place away, so an earlier admin's ownership of the *bots*, or *bots* made before the account existed, do not make that admin the *owner*.
One stop remains: when the admin token's own holder made every *bot* named under `OWNER`, is another person than the one `OWNER` answers as, and that person's account is younger than the earliest of those *bots* (`create_at` of both), the *bridge* stops, naming `OWNER` and the one action that helps — set `OWNER` to the holder's login, or write the *owner*'s id into the memory file.
Where `OWNER` answers nobody, the one id other than the admin token's holder that owns those *bots* is the *owner*; where there is none, the *bridge* stops as before.
Accepted: a stranger who took the stale login passes as the *owner* when there is no memory and the stop does not apply — no admin token on the machine, *bots* made by another account than the holder's, or a stranger older than the *bots*.
The login changed when `GET /users/{owner id}` answers a login other than `OWNER` — `OWNER` answering 404 or naming another person's id included.
When it changed, the *bridge* SHALL resolve the *owner* by that id, count only that id's words as the *owner*'s, and serve as usual instead of stopping; when `OWNER` answers nobody and neither a memory nor the admin token names the *owner* it SHALL stop as before, naming `OWNER`.
It SHALL then post one *[card](../../../../../docs/glossary.md#card)*, to the *owner* alone, in the direct messages between the *owner* and the connection's service *bot* (`BOT_SERVICE`), or the first *bot* of the batch by login order when there is none: "Your login changed: `<old>` → `<new>`", the dry run of `aimost bot rename --all <old> <new>` (every pair, a disabled *bot*'s pair marked "disabled", the *bots* that stay and why, every taken target with its holder, the roles whose names change), what stays, the command it stands for, and the buttons "✅ Rename" and "❌ Not now"; when the dry run refuses, the *card* SHALL say why and carry no rename button; without an admin token the press's command asks as the *bot* that posted the *card*, through `/agent admin` (admin spec), so the *card* carries its button whenever the dry run passes.
The *card* SHALL be posted once per change: a mark `<state>/prefix-suggest/<connection>.json` (`old`, `new`, the pairs with ids, the post id, the answer) keeps a restart and the hourly check from posting it again, "❌ Not now" ends the suggestion for that change, a new *card* comes only for a different `<new>`, none comes while a batch record of `<old>` exists, and the mark SHALL be removed when the batch finishes.
Nothing SHALL be renamed and nothing local SHALL move until the press; the press SHALL count only by the *owner*'s id, not by *[co-owners](../../../../../docs/glossary.md#co-owner)* or *[confirmers](../../../../../docs/glossary.md#confirmer)*.
The press SHALL run the batch by the same path as `aimost bot rename --all <old> <new> --apply`, in a transient user unit so that it outlives the stop of the *bridge*'s own unit: with an admin token it renames and moves the local state; without one it sends the one `bot-prefix-rename` request whose ✅ at the *[edge](../../../../../docs/glossary.md#edge)* is the confirmation, and the result names `aimost bot rename --all <old> <new> --local --apply`.
The *card*'s fingerprint SHALL bind the pairs and ids, so a press after the batch changed is refused and the *card* is replaced by one with the fresh dry run. Test: `tests/test_link.py` (PrefixSuggest)

#### Scenario: the login changed, one card
- **WHEN** the server renamed ann to anna, the connection says `OWNER=ann`, ann owns @ann-review and a disabled @ann-old, and the *bridge* starts
- **THEN** the *bridge* serves with the *owner* found by id instead of stopping, and one *card* in anna's direct messages with the service *bot* reads "Your login changed: `ann` → `anna`" and lists @ann-review → @anna-review and @ann-old → @anna-old marked "disabled", with "✅ Rename" and "❌ Not now"; no *bot* is patched, no request is posted and no local file moves
Test: `tests/test_link.py` (PrefixSuggest.test_login_change_one_card)

#### Scenario: an earlier admin made the bots
- **WHEN** the *bots* `ann-*` were made with another admin's token (ops), `OWNER=ann` still answers as a person older than the *bots*, nothing changed and there is no memory
- **THEN** ann is the *owner* and remembered, and no *card* "ann → ops" is posted
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_an_earlier_admins_bots_do_not_take_the_owner_who_answers)

#### Scenario: bots made before the account existed
- **WHEN** an earlier admin (ops, not the token holder) made the *bots* `ann-*` before ann's account existed, `OWNER=ann` answers as a person younger than the *bots*, and there is no memory
- **THEN** ann is the *owner* and remembered, and no *card* "ann → ops" is posted
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_bots_made_before_the_account_existed_do_not_take_the_owner_who_answers)

#### Scenario: a stranger took the old login
- **WHEN** the *owner* made the *bots* with their own admin token, the login changed `ann` → `anna`, a stranger took `ann` afterwards and there is no memory
- **THEN** the *bridge* stops naming `OWNER`, `OWNER=anna` and the memory file, and remembers nobody, because the stranger was made after the *bots* and the admin token's holder made them all
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_a_person_made_after_the_bots_cannot_be_their_owner, test_the_stop_names_the_one_action_that_helps)

#### Scenario: the owner holds the admin token and a bot is older than the account
- **WHEN** the *owner*'s own admin token made the *bots*, one of them is older than the *owner*'s account, `OWNER` answers the *owner*, and there is no memory
- **THEN** the *bridge* starts with the *owner* remembered
Test: `tests/test_link.py` (PrefixSuggestOwnerOfBots.test_the_owner_with_their_own_admin_token_does_not_stop_when_a_bot_is_older_than_the_account)

#### Scenario: no admin token and no memory
- **WHEN** the machine holds only the roles' *bots*, there is no memory, and a stranger holds the login `OWNER` names
- **THEN** the person `OWNER` answers as is the *owner*, as before this change
Test: `tests/test_link.py` (PrefixSuggestBotToken.test_without_a_memory_and_an_admin_token_the_person_owner_answers_as_is_the_owner)

#### Scenario: no admin token, only the roles' bots
- **WHEN** the machine holds only the roles' *bots*, no admin token, and the login changed
- **THEN** the *card* carries "✅ Rename", and its press runs the command as the role of the *bot* that posted the *card*, which asks through `/agent admin`
Test: `tests/test_link.py` (PrefixSuggestBotToken.test_the_cards_bot_alone_gives_the_card_its_button, PrefixSuggestBotToken.test_the_unit_runs_the_command_as_the_cards_role)

#### Scenario: no repeat
- **WHEN** the *bridge* restarts twice and the hourly check runs three times with the same change, and the *owner* then presses "❌ Not now"
- **THEN** exactly one *card* was posted, and none follows after "Not now"; a later rename of the person to annie brings one new *card* for `ann` → `annie`
Test: `tests/test_link.py` (PrefixSuggest.test_dedup)

#### Scenario: only the owner's press runs it
- **WHEN** a *co-owner* of the connection presses "✅ Rename", and then anna presses it
- **THEN** the *co-owner*'s press changes nothing; anna's press starts `aimost bot rename --all ann anna --apply` in a transient user unit, which without an admin token posts one `bot-prefix-rename` request, and the direct messages name `--local --apply` for after the *edge*'s ✅
Test: `tests/test_link.py` (PrefixSuggest.test_press_runs_the_batch)

#### Scenario: the batch changed before the press
- **WHEN** anna creates @ann-new between the *card* and her press
- **THEN** the press is refused, nothing is renamed, and the *card* is replaced by one that lists @ann-new → @anna-new too
Test: `tests/test_link.py` (PrefixSuggest.test_changed_before_press)
