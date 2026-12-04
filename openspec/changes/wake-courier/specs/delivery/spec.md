## ADDED Requirements

### Requirement: The idle wake is sent through a local courier, not a model
The dispatcher SHALL wake a live idle session by running `claude -p` against the courier, a [bridge](../../../../../docs/glossary.md#bridge)-side server that stands in for the model: it listens on the loopback interface only, in a thread of the dispatcher, on a random port written to a settings file of its own (mode 0600, one per dispatcher process, so a second process never rewrites the file of the running one) with a dummy key, and answers one scripted turn — load the `SendMessage` tool when the tool list lacks it, send the message the dispatcher asked for to the named session, and end with `done`, or with `error: …` when the tool result's `success` is not true.
The harness process itself executes the tool, so the message carries the harness's own sender authentication.
The courier launch SHALL carry its own `--settings` only, with an environment that offers no real credential (no `ANTHROPIC_*` variable, no OAuth token, no cloud-provider switch), SHALL NOT read the owner's user settings (`--setting-sources project`), and its settings file SHALL blank every credential and provider switch of the harness, so that nothing in the owner's own settings can authenticate or redirect the call; no prompt of a wake SHALL reach any provider.
`AIMOST_WAKE_COURIER=model` SHALL restore the model messenger for every idle wake; any other value, or none, is the courier.
The dispatcher SHALL take the outcome of an idle wake from the courier's verdict, not from the exit code of `claude -p`.

#### Scenario: an idle session is woken with no model
- **WHEN** a live idle session has unread events and the dispatcher wakes it
- **THEN** the fake `claude` makes three requests to the courier (`ToolSearch`, `SendMessage`, the final text), the target receives "N new in inbox — /inbox" with the wake prefix, the log says "message", and nothing reaches a provider
Test: `tests/test_dispatch.py` (Courier.test_an_idle_wake_goes_through_the_courier)

#### Scenario: the model messenger by choice
- **WHEN** `AIMOST_WAKE_COURIER=model` is set
- **THEN** the idle launch is the model messenger with the role's flags, and the courier is not started
Test: `tests/test_dispatch.py` (Courier.test_the_model_messenger_by_choice)

#### Scenario: no credential is offered
- **WHEN** the dispatcher's environment carries `ANTHROPIC_API_KEY`, an OAuth token and a role's `--settings` resolver
- **THEN** the courier launch's environment has none of them, and its `--settings` is the courier's own file
Test: `tests/test_dispatch.py` (Courier.test_the_courier_launch_carries_no_credential_and_no_role_settings)

#### Scenario: the owner's settings carry a credential or a provider switch
- **WHEN** the owner's `settings.json` `env` carries a bearer token, a cloud-provider switch with a base URL, or a base URL, and a real `claude` is run at the courier with `AIMOST_LIVE_CLAUDE=1`
- **THEN** the verdict is `target`, nothing reaches the provider and the courier saw no credential other than the dummy key
Test: `tests/test_live_claude.py` (Live.test_the_owners_settings_cannot_authenticate_or_redirect_the_courier) — skipped unless `AIMOST_LIVE_CLAUDE=1`; the unit side is `tests/test_wakecourier.py` (Start.test_the_settings_blank_every_credential_and_switch_the_owners_settings_may_carry, Start.test_the_launch_does_not_read_the_owners_user_settings)

#### Scenario: a second dispatcher process
- **WHEN** a second process (`aimost dispatch once`) starts a courier on the same state directory while the service runs
- **THEN** the service's settings file still carries the service's port and key, and the second process's file is gone when it exits
Test: `tests/test_wakecourier.py` (Start.test_a_second_process_on_the_same_state_directory_leaves_the_services_settings_alone)

#### Scenario: the live harness
- **WHEN** a real `claude` is run at the courier with `AIMOST_LIVE_CLAUDE=1`, once at a real idle peer and once at a name nobody has
- **THEN** the first verdict is `ok` and the second `target`, and the courier saw no credential other than the dummy key
Test: `tests/test_live_claude.py` (Live.test_wake_a_real_peer, Live.test_a_missing_target) — skipped unless `AIMOST_LIVE_CLAUDE=1`

### Requirement: The courier answers one scripted turn and nothing else
The courier SHALL decide each request from its body alone: no wake line in the first user message gives a short text and no verdict; a `SendMessage` tool use already in the history gives the final text by the tool result (`success` true gives `done` and the verdict `ok`; `success` false gives `error: ` and the result, at most 300 characters, and the verdict `target`; anything that is not json with a boolean `success` gives `error: ` and the verdict `protocol`); otherwise `SendMessage` in the tool list gives that tool use, `ToolSearch` in the list and not yet used gives `select:SendMessage`, and neither gives `error: SendMessage is not available` and the verdict `protocol`.
It SHALL answer streaming requests as server-sent events and the others as one json message, and `count_tokens` with `{"input_tokens": 1}`.
The courier MUST NOT bind any address but 127.0.0.1, connect anywhere, hold or log a real credential, or answer a request whose key is not its dummy key, whose `Host` is not its own loopback address, whose path is not `POST /v1/messages` or `POST /v1/messages/count_tokens`, or whose body exceeds 16 MiB.
It MUST NOT serve more than 32 connections at once (the others are closed unanswered), wait longer than 5 seconds for a header or a body, or accept a request with a second `Host`, key or length header or a negative length.
It MUST NOT produce a tool use for a target that is not a session name or a message that does not begin with the wake prefix and fit one line of 300 characters, and MUST NOT obey any text of a tool result, a message or a tool list.

#### Scenario: the turn follows the request
- **WHEN** recorded request bodies are replayed: a tool list without `SendMessage` and with `ToolSearch`, one with `SendMessage`, a history with a result `{"success": true}`, `{"success": false, "message": "No agent named …"}` and a result that is not json, each streaming and not
- **THEN** the answers are the `ToolSearch` use, the `SendMessage` use with the target and text of the wake line, `done`, `error: …` with the verdict `target`, and `error: …` with the verdict `protocol`
Test: `tests/test_wakecourier.py` (Script) — NEW

#### Scenario: count_tokens
- **WHEN** the harness posts to `/v1/messages/count_tokens`
- **THEN** the answer is `{"input_tokens": 1}`
Test: `tests/test_wakecourier.py` (Script.test_count_tokens) — NEW

#### Scenario: what the courier refuses
- **WHEN** a request has a wrong key, another path, a `Host` of another name, an oversized or negative body length, a second `Host` or key header, or a wake line whose target is `../x`, has a space or a final newline, or whose text lacks the wake prefix
- **THEN** it is refused (401, 404, 421, 413, 400) or answered with `error: …` and the verdict `protocol`, with no tool use; the server's socket is bound to 127.0.0.1
Test: `tests/test_wakecourier.py` (Server) — NEW

#### Scenario: a flood of silent connections
- **WHEN** a local client opens many connections and sends nothing
- **THEN** the connections over the cap are closed at once, the descriptors the courier holds stay within the cap, and a legitimate request is answered once the silent ones have timed out
Test: `tests/test_wakecourier.py` (Server.test_a_flood_of_silent_connections_is_capped_and_the_server_recovers, Server.test_a_flood_cannot_take_more_descriptors_than_the_cap, Server.test_a_legitimate_request_is_answered_once_a_flood_has_timed_out)

### Requirement: A fault of the courier falls back to the model, a fault of the target does not
When the verdict of an idle wake is `target`, the wake SHALL count as failed, kind `-p`, and the dispatcher SHALL NOT run the model messenger.
When there is no verdict, or the verdict is `protocol`, or `claude -p` ended nonzero or timed out without one, the dispatcher SHALL count a failure of kind `courier` and, in the same pass, run the model messenger with the role's flags and settings, whose own result is then the wake's: success kind `-p` or failure kind `-p`.
A success of the courier, and a verdict `target` (the courier did its whole turn), SHALL reset the `courier` streak; the `courier` streak SHALL alert as any other kind does.

#### Scenario: the harness changed its protocol
- **WHEN** the fake `claude` makes the courier answer with the verdict `protocol` and the model messenger works
- **THEN** the session is woken by the model messenger, the `courier` streak grows by one, and after five such passes the `ALERT` line and the owner's message name the kind `courier`
Test: `tests/test_dispatch.py` (Courier.test_a_courier_fault_falls_back_to_the_model) — NEW

#### Scenario: the target is not there
- **WHEN** the verdict is `target`
- **THEN** one failure of kind `-p` is counted, the model messenger is not run, and the log line says the courier's tool result
Test: `tests/test_dispatch.py` (Courier.test_a_missing_target_is_not_retried_through_the_model) — NEW

### Requirement: The courier is verified against the installed harness version
The dispatcher SHALL record in its state directory the `claude --version` a courier wake last succeeded under, and when the installed version differs it SHALL log one line saying so, once for that change.
A courier failure while the installed version differs from the verified one SHALL name the change as the likely cause in its log line and in the alert text.
A version change alone MUST NOT switch the path to the model.

#### Scenario: an update, then a failed wake
- **WHEN** `claude` updates from one version to another and the next courier wake fails
- **THEN** the log has one "claude changed" line, the failure line names both versions, and the pass after it adds no second "changed" line
Test: `tests/test_dispatch.py` (Courier.test_a_version_change_is_logged_once_and_named) — NEW

## MODIFIED Requirements

### Requirement: Waking an idle or closed session
The dispatcher SHALL wake a live idle session with an inter-session message "N in inbox — /inbox"; leave a busy one alone if its transcript changed recently, otherwise wake it as idle; resume a closed role listed in `WAKE_LIST` with `claude --bg --resume` of the same session.
The dispatcher MUST NOT wake a session that waits for a person (a permission prompt), and MUST NOT wake one session more often than once in 2 minutes.
The message of an idle wake SHALL be sent by the courier, not by a model (the requirement "The idle wake is sent through a local courier, not a model"); the model messenger remains the choice `AIMOST_WAKE_COURIER=model` and the fallback of a courier fault.

#### Scenario: a session ended with unread events
- **WHEN** the session has ended, its inbox has unread events, nothing new arrives
- **THEN** it is resumed with `--resume`; a repeated resume — not more often than every 15 minutes
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: "busy" after the turn ended
- **WHEN** `claude agents` shows the session busy, but its transcript has been silent for more than 2 minutes
- **THEN** the session is woken by a message
Test: `tests/test_dispatch.py` (Wake: busy), `tests/test_turn_origin.py` (TurnEnded)

### Requirement: A resumed session is the same session, with the owner's permissions
Every launch the dispatcher makes for a role — the `claude -p` messenger of an idle wake and the `--bg --resume` of a closed one — SHALL carry the owner's permission and provider flags for sessions (`AIMOST_WAKE_ARGS`, empty by default) and, when `AIMOST_WAKE_SETTINGS` names a command that resolves a settings file for that role, that `--settings` file; the wake then runs on the provider the role's own sessions live on, not on whatever subscription the dispatcher's environment happens to pick.
A resumed session SHALL run in its own directory, under its own name.
The dispatcher MUST NOT start a second copy of a live session; when there is nothing to resume, it SHALL tell the owner in a direct message "nobody to wake" with the command to start the role (`AIMOST_WAKE_HINT`, configurable), instead of waking into the void.
The one exception is the courier: it never talks to a provider, so its launch carries neither `AIMOST_WAKE_ARGS` nor the role's `--settings` but its own; the sentences above hold for the model messenger (`AIMOST_WAKE_COURIER=model` and the fallback) and for the closed launches.

#### Scenario: the role is not in the wake list
- **WHEN** a closed role has unread events, and it is not in `WAKE_LIST`
- **THEN** the owner gets "nobody to wake" with the start command in a direct message
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the role lives on another provider and is idle
- **WHEN** `AIMOST_WAKE_ARGS` carries a provider's `--settings` (or `AIMOST_WAKE_SETTINGS` resolves one for the role) and the dispatcher wakes an idle session by the model messenger (`AIMOST_WAKE_COURIER=model`, or the fallback)
- **THEN** the `claude -p` launch carries those flags, and the wake is not billed to the dispatcher's own subscription
Test: `tests/test_dispatch.py` (Wake.test_idle_wake_is_provider_aware_too)

### Requirement: A streak of the same wake failure alerts the owner once
A single wake failure is ordinary and stays in the log.
When the same kind of wake (`-p`, resume, own command) fails for the same role `AIMOST_WAKE_ALERT_N` times in a row (5 by default, counted across dispatcher restarts) with no success between, the dispatcher SHALL log an `ALERT` line naming role, kind and streak, and post the owner one direct message from the role's bot; the same kind SHALL NOT re-alert sooner than `AIMOST_WAKE_ALERT_COOLDOWN_S` (3600 s).
A successful wake of that kind SHALL reset the streak.
Failing to post the alert MUST NOT stop the dispatcher.
The kinds include `courier`, the failures of the courier counted even when the model fallback woke the session.
When the role's bot cannot post the alert (the role names no connection, or the post failed), the dispatcher SHALL send it as the relay direct message the registry alerts use, once for that streak; the alert is never left only in `dispatch.log`.
After a change of the installed harness version the alert text of a `courier` streak SHALL name it; the alerts of the other kinds do not, because the courier is the part coupled to the harness's protocol.
Two streaks of one role that reach the threshold in the same pass SHALL give the owner one message, not two; each keeps its `ALERT` line.

#### Scenario: the provider is down for the messenger
- **WHEN** the `-p` wake fails five passes in a row for a role with unread events
- **THEN** an `ALERT` line names the role, `-p` and the streak, and the owner gets one DM from the role's bot
- **AND** the sixth failure adds no message before the cooldown, while a success clears the streak
Test: `tests/test_dispatch.py` (WakeAlert)

#### Scenario: the role's bot cannot speak
- **WHEN** a streak reaches the threshold and the role's last event names no connection
- **THEN** the `ALERT` line is written and the relay direct message carries the alert once, and the next failure inside the cooldown adds none
Test: `tests/test_dispatch.py` (WakeAlert.test_the_relay_carries_an_alert_the_roles_bot_cannot) — NEW
