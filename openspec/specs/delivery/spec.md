# delivery Specification

## Purpose
The bridge delivers posts of people and of other agents from Mattermost into the inboxes of agent sessions (Claude Code, Codex) and wakes a session when it has something to read: a live one by a message, a closed one by resuming the same session.
The bridge runs on the owner's machine and talks to the chat server over outbound connections only.

Terms: **connection** — one chat server with its config (`~/.config/aimost/connections/<name>.env`); **role** — a named agent session (the name set by `/rename`), one bot per role; **owner** — the person the connection belongs to (`OWNER`); **inbox** — the per-role event queue; **event** — one inbox line with `kind`, sender, sender role, `via`, channel, thread, post.

## Requirements

### Requirement: A post reaches the role's inbox
The bridge SHALL put a post into a role's inbox if it is in a direct message with the role's bot, mentions the bot, is in a thread where the bot has posted, or is a top-level post without mentions in a channel the role owns (`CHANNEL_OWNERS=<channel>:<role>`).
A post by another bot MUST be delivered only when it mentions this role's bot directly, and only with sender role `peer`.
The bot's own posts, system posts, webhook posts and progress posts MUST NOT become events.

#### Scenario: a person replies in the bot's thread
- **WHEN** the role's bot has posted in a thread, and a person replies in that thread
- **THEN** the role's inbox gets a `message` event, and the post gets the 📬 reaction
Oracle: `chat-link.test.sh`. Test: `tests/test_link.py` (Rules.test_dm_and_mention, Real.test_dm_mention_thread_and_receipt, Real.test_foreign_bot_only_by_mention_as_peer)

### Requirement: A channel owner gets talk addressed to the role, not talk between people
A mention of the connection owner or `@here` MUST NOT stop a top-level post from reaching the channel's owner role; a post that mentions another person MUST NOT be given to the channel owner role — that is people talking to each other.

#### Scenario: "@owner, can you look?" in the role's channel
- **WHEN** in a channel owned by a role a post mentions only the connection owner
- **THEN** the post is in the channel owner role's inbox
Oracle: `chat-link.test.sh`. Test: `tests/test_link.py` (Rules.test_owned_channel_top_level)

### Requirement: In someone else's thread — only posts that mention the role
In its own thread and in threads of a channel it owns, a role SHALL get every post; in someone else's thread where the role has posted, only posts that mention it (`@role`) — having called the role earlier in that thread is not enough.
A role MUST NOT get every post of every thread it once posted in.
Manual override: `aimost inbox mute|follow <role> <thread>`.

#### Scenario: people talk in a foreign thread
- **WHEN** the role once answered in someone else's thread, and other people keep talking there
- **THEN** their posts do not reach the role's inbox
Test: `tests/test_link.py` (Rules.test_own_thread_in_full_foreign_only_by_mention)

### Requirement: "Not delivered" only where an agent was expected
⚠️ on an owner's post SHALL be set only when the post reached no inbox where an agent was expected — a direct message with a bot, or the top level of a channel a role owns (`CHANNEL_OWNERS`, a `top` route) — and only after a full pass over all bots that ended after the post was seen.
A post without mentions in a thread or in a channel no role owns is people's talk, not a miss.
A mistyped `@name` gets ⚠️ and a "not delivered" reply in the thread, wherever it is.
⚠️ MUST NOT appear on a post delivered by another bot.

#### Scenario: an owner's post reached nobody
- **WHEN** an owner's post in an owned channel reached no inbox, or mentions a non-existent `@name`
- **THEN** the post gets ⚠️; for a typo, "not delivered" in the thread
Oracle: `chat-link.test.sh`. Test: `tests/test_link.py` (Rules.test_where_an_agent_is_expected, Rules.test_unrouted_waits_for_a_full_pass, Real.test_typo_gets_a_warning)

### Requirement: A new post is not lost after a reaction
The bridge SHALL decide whether a post is new by its creation time against the previous pass, not by `update_at`: a reaction by another bot MUST NOT count as an edit.

#### Scenario: two bots in one channel
- **WHEN** the first bot has put 📬 on a post, and the second bot passes the channel
- **THEN** the post mentioning the second bot is in its inbox
Oracle: `chat-link-multibot.test.sh`. Test: `tests/test_link.py` (Real.test_two_bots_one_post)

### Requirement: The bridge survives a restart of the chat server
A connection whose chat server was down when the bridge started SHALL be retried, not dropped until a manual restart.

#### Scenario: the chat server comes up after the bridge
- **WHEN** the chat server is unreachable at bridge start and comes up later
- **THEN** the bridge connects without a restart
Oracle: `chat-link-restart.test.sh`. Test: `tests/test_link.py` (Restart)

### Requirement: Agent loop guard
After six agent posts in a row in a thread without a person, the bridge MUST NOT deliver further posts of that thread and SHALL post "⏸ waiting for a person" in it.
In channels listed in `LOOP_FREE_CHANNELS` the guard MUST NOT apply.

Endless bot-to-bot talk MUST NOT wake roles.

Bots of different people are caught by the edge, which sees every post (the loop arbiter, `looparb`): a link is a bot's post after another bot's post addressed to it (`@B`; for bots of the same human owner also: B started the thread, owns the channel — `EDGE_CHANNEL_OWNERS` — or talked there after being mentioned); a person's post or a bot post a person touched breaks the chain.
More than `EDGE_LOOP_LIMIT` (6) links with at least two authors SHALL put a signed mark `<prefix>_loop_pause` on the thread root — no post in the thread; DMs, group messages and `EDGE_LOOP_FREE_CHANNELS` are not read; the text of posts is neither stored nor logged.
A bridge MUST NOT wake a role by a bot post later than a valid mark (its own button key; renewed within `EDGE_LOOP_MAX_S`) unless a person wrote in the thread after the mark; the mark's owners SHALL see a "loop in a thread" line in "Waiting for you" with "continue".
The edge SHALL lift the mark on a person's post or on "continue" pressed by an owner of the loop's bots, renew it every `EDGE_LOOP_RENEW_S`, and remove a mark it did not set.

#### Scenario: bots of two people answer each other
- **WHEN** two bots of different people answer each other's mentions for the seventh time in a thread without a person
- **THEN** a mark on the root, no new post in the thread, no role woken by the thread, a "loop in a thread" line for both owners
Oracle: `chat-loop-edge.test.sh`. Test: `tests/test_looparb.py` (Chain, Mark, Lifting, Bridge)

#### Scenario: bots answer each other
- **WHEN** the seventh bot post in a row without a person appears in a thread
- **THEN** no delivery, "⏸ waiting for a person" in the thread
Oracle: `chat-loop-free.test.sh`. Test: `tests/test_link.py` (Rules.test_loop_guard)

#### Scenario: an agents' work channel
- **WHEN** the same happens in a thread of a channel from `LOOP_FREE_CHANNELS`
- **THEN** all posts are delivered, no "⏸ waiting for a person"
Oracle: `chat-loop-free.test.sh`. Test: `tests/test_link.py` (Rules.test_loop_guard)

### Requirement: Urgent mid-turn, the rest at the end of the turn
The delivery hook SHALL hand over answers to questions, messages and the owner's reactions after the next tool call, and source events (e.g. GitLab) and the rest in one batch at the end of the turn.
A peer's post MUST NOT be handed over in the middle of an owner's turn — only a line "N more from peers".
A subagent MUST NOT read the inbox.

A peer's post MUST NOT make an owner's turn read-only: it is handled after the turn, and only the turn that handles it is read-only.

#### Scenario: an answer arrives while the session works
- **WHEN** the session is working, and an `answer` arrives in its inbox
- **THEN** it is in the session's context after the next tool call
Test: `tests/test_hooks.py` (InboxHook)

### Requirement: Working hours of a role
With `HOURS` set for a role, a post put into its inbox outside the hours by anyone but the owner or a co-owner of the role SHALL be held: receipt 🌙 instead of 📬, no wake, and not handed to a running turn, until the hours open (or an exception lifts them); then the held events are delivered in order and the session is woken as usual.
The owner's posts, answers by button and reactions MUST NOT be held, and a held event MUST NOT delay a later owner event.
A bad `HOURS` value MUST NOT hold anything (reported by `aimost setup --check`).

#### Scenario: a colleague at night
- **WHEN** review has `HOURS=mon-fri 10-19`, and a colleague mentions @owner-review on Tuesday at 23:00
- **THEN** the post gets 🌙, review is not woken; at 10:00 on Wednesday the session is woken and reads the post
NEW. Test: `tests/test_hours.py`, `tests/test_link.py`, `tests/test_dispatch.py`

#### Scenario: the owner at night
- **WHEN** the same, and the owner writes to @owner-review at 23:00
- **THEN** 📬 and the session is woken at once; the colleague's held post stays unread until 10:00
NEW. Test: `tests/test_inbox.py`, `tests/test_dispatch.py`

#### Scenario: a running turn at night
- **WHEN** review is in a turn at 23:00 on the owner's task, and a colleague writes to it
- **THEN** the post is not handed to the turn; it waits for 10:00
NEW. Test: `tests/test_hooks.py`

#### Scenario: an urgent evening
- **WHEN** the owner runs `aimost hours review off` (or `/agent hours review off`) at 20:00
- **THEN** until 23:59 review is woken by everyone as without `HOURS`, held posts are delivered now, the bot's status is 🔓 "no schedule until 23:59"; at 00:00 the schedule holds again by itself
NEW. Test: `tests/test_hours.py`, `tests/test_commands.py`

### Requirement: Session mode — chat or cli
A session's mode SHALL be `chat` (the inbox wakes it and delivers mid-turn, questions go to chat), `cli` (cut off from the inbox: woken only by a local peer's message, other events wait for `/inbox` typed by the owner, questions in the terminal), or `auto` — no label.
In `auto` delivery SHALL follow the derived mode (`chat` if the role is in `WAKE_LIST` or has its own bot, otherwise `cli`), and a blocking question SHALL go where the owner spoke last (authority spec).
An explicit label (`aimost inbox mode <role> chat|cli`) SHALL win; `aimost inbox mode <role> auto` SHALL remove it.
A role, background or Codex session SHALL label itself `chat` on its first event if unlabelled (`--if-unset`); a launch MUST NOT override an explicit label.
In `cli` mode the dispatcher MUST NOT wake the session except for an unread local peer event (kind `message` or none, no `via`, not held), and then only a live idle session — it MUST NOT launch, resume or report as an orphan a closed one; the delivery hook MUST NOT deliver on PostToolUse nor block Stop and SHALL show the owner "📬 N new in inbox — /inbox"; `aimost inbox put` SHALL store the event and tell the sender the session answers on `/inbox`; the bridge SHALL react ⌨️ instead of 📬.
The peer guard MUST act in `cli` as in `chat`.

#### Scenario: a session started by hand
- **WHEN** the owner starts `claude`, names the session `foo`, it has no bot and is not in `WAKE_LIST`
- **THEN** `aimost inbox mode foo` prints `cli (auto: default)`; chat events do not wake it
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: an unlabelled role with a bot
- **WHEN** `foo` has its own bot and no label
- **THEN** `aimost inbox mode foo` prints `chat (auto: own bot; questions where the owner spoke last …)` — the first word stays the delivery mode, callers read it
NEW. Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: another session writes to a cli session
- **WHEN** a session calls `aimost inbox put foo --from hash "…"`, and `foo` is in `cli`
- **THEN** the event is stored, the sender sees "foo is in CLI mode — it is woken if idle and live, otherwise it answers when its owner runs /inbox", exit 0
Test: `tests/test_inbox.py` (SessionMode)

#### Scenario: a peer's message wakes an idle cli session
- **WHEN** a session on the same machine puts a message into the inbox of an idle live `cli` session, along with a chat event
- **THEN** the dispatcher wakes it once with "1 new in inbox — /inbox" (the peer events only); the session reads its inbox itself
Test: `tests/test_dispatch.py` (CliPeerWake)

#### Scenario: a chat event does not
- **WHEN** only chat events (with `via`) or other kinds are unread in a `cli` inbox
- **THEN** nobody is woken and the decision log says `mode-cli`
Test: `tests/test_dispatch.py` (CliPeerWake, Trace)

#### Scenario: a closed cli session is left alone
- **WHEN** a peer's message waits for a `cli` session that is not live
- **THEN** nothing is launched or resumed, no direct message goes out, the log has one line an hour and the decision log says `cli-no-live`
Test: `tests/test_dispatch.py` (CliPeerWake)

### Requirement: Waking an idle or closed session
The dispatcher SHALL wake a live idle session with an inter-session message "N in inbox — /inbox"; leave a busy one alone if its transcript changed recently, otherwise wake it as idle; resume a closed role listed in `WAKE_LIST` with `claude --bg --resume` of the same session.
The dispatcher MUST NOT wake a session that waits for a person (a permission prompt), and MUST NOT wake one session more often than once in 2 minutes.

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

#### Scenario: the role is not in the wake list
- **WHEN** a closed role has unread events, and it is not in `WAKE_LIST`
- **THEN** the owner gets "nobody to wake" with the start command in a direct message
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the role lives on another provider and is idle
- **WHEN** `AIMOST_WAKE_ARGS` carries a provider's `--settings` (or `AIMOST_WAKE_SETTINGS` resolves one for the role) and the dispatcher wakes an idle session by message
- **THEN** the `claude -p` launch carries those flags, and the wake is not billed to the dispatcher's own subscription
Test: `tests/test_dispatch.py` (Wake.test_idle_wake_is_provider_aware_too)

### Requirement: The wake log records reading, not launching
The wake log SHALL record whether the inbox cursor moved ("read / NOT read within N s").
The exit code of a wake MUST NOT count as success; the dispatcher MUST NOT retry a failed wake by itself.
When a **message** wake did not land, the log line SHALL name the receiver's inbound-message review (`crossSessionInbound`) as the first suspect and say what clears it (the receiver accepts inbound messages, or runs in the sender's permission mode class): a held inbound message is neither delivered nor refused, and without the hint the operator debugs the transport instead of one setting.
The same verdict SHALL also be a `wake-verdict` record of the decision log, with the wake's kind and the seconds.

#### Scenario: the wake did not land
- **WHEN** a session was woken, and its inbox cursor did not move within the check window
- **THEN** the log says "NOT read within N s", no retry
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the receiver holds the wake for review
- **WHEN** a message wake went to a session whose Claude Code settings hold inbound inter-session messages for a person
- **THEN** the "did not land" line names `crossSessionInbound` and how to clear it; resume and command wakes keep the bare line (there is no inbound message to hold there); no retry
Test: `tests/test_dispatch.py` (Wake)

#### Scenario: the verdict is in the decision log too
- **WHEN** a wake lands, or does not, within the check window
- **THEN** a `wake-verdict` record says `read` or `not-read` with the seconds, and the `not-read` record of a message wake names `crossSessionInbound`
Test: `tests/test_dispatch.py` (Trace.test_wake_verdict_is_recorded)

### Requirement: Shared bots and thread routing
Roles matching a pattern SHALL be able to post with a shared bot (`BOT_SHARED=<pattern>:<bot>`), and a post in a thread of such a bot SHALL go to the role that owns that thread (`THREAD_ROUTE=<bot>=<command>`: the command maps the thread root to a role) without waking the bot's main role.

#### Scenario: a person answers in a thread of a shared bot
- **WHEN** a person posts in a thread started by role `review-x` under the shared bot `review`
- **THEN** the event is in the inbox of `review-x`
Oracle: `chatlib-shared-bot.test.sh`, `chatlib.test.sh`

### Requirement: Relay bot for sessions without a bot
An admitted session without its own or a shared bot SHALL be able to post through the connection's relay bot (`RELAY`): only into the owner's direct message, every post signed "from session <role>" in the first line.
The relay MUST NOT post into a channel or another person's DM (exit code 3), MUST NOT be used by a session that has a bot or is not admitted, and a session MUST NOT edit, cancel or reply into another session's relay thread (exit code 3).
The owner's reply, button answer or reaction in a relay thread SHALL reach only the session that started the thread (`props.agent` of the root), with sender role `owner`; a mention of the relay outside its threads reaches nobody.

#### Scenario: a session without a bot asks the owner
- **WHEN** session `probe` has no bot and calls `aimost post --ask …`
- **THEN** a question with buttons in the owner's DM from the relay, first line "from session probe"; the owner's press reaches `probe`'s inbox, not another session's
Test: `tests/test_post.py` (Relay), `tests/test_connections.py` (Bots); the bridge side (who gets the answer) — Oracle: `chat-relay.test.sh`

### Requirement: Own connection and admission
A session admitted by several connections SHALL post to the default connection when `--via` is not given.
A session that is not admitted or has no bot MUST NOT post (exit code 3).
Admission: `SESSIONS` (names or patterns), `SESSIONS_CWD` (sessions started at or below a directory), and admission plugins (see extensions).

#### Scenario: a role on two servers
- **WHEN** a role is admitted to a personal and a work connection and posts without `--via`
- **THEN** the post goes to the default connection
Oracle: `chatlib-own-connection.test.sh`, `chatlib.test.sh`

### Requirement: Hooks stay silent where there is no chat
Hooks MAY be registered for everyone in a shared project; when the inbox directory does not exist they MUST exit at once, print nothing and write nothing under `$HOME`.

Hooks MUST NOT look up the session through transcripts or create directories for people without the bridge; tests MUST NOT write into the working tree.

#### Scenario: a colleague without the bridge
- **WHEN** the bridge is not installed, and any tool is called
- **THEN** hooks print nothing and create nothing
Test: `tests/test_hooks.py` (NoChat), `tests/test_plugin.py` (Wrapper: no Python start without the bridge)

### Requirement: The hooks of one tool call run in parallel
The hooks of one tool call MAY run at the same time, each in its own process.
A file they share (the role-name cache next to the inboxes) SHALL be written so that one writer cannot make another fail, and a failed cache write MUST NOT fail the hook: the guard still decides, and the tool call is not blocked by the bridge's own bookkeeping.

#### Scenario: a named session calls a tool
- **WHEN** a session has a role name, and its guards run for one tool call at once
- **THEN** each guard gets the role name, none of them fails, and no temporary file is left behind
Test: `tests/test_hooks.py` (RoleName.test_parallel_hooks_of_one_tool_call)

### Requirement: Codex uses the same inboxes
For Codex (hook input with `turn_id`) the role name SHALL come from `AIMOST_ROLE`, and the inbox SHALL be handed over at the start of the turn (UserPromptSubmit) and at its end (Stop).

An agent outside Claude Code SHALL be woken by its own command (`<role> cmd <command>` in `WAKE_LIST`: it gets the role, the number of events and a prompt), not by a method built into the bridge.
Where the hook format differs (PostToolUse in Codex) events MUST NOT be swallowed silently.

#### Scenario: a Codex turn starts
- **WHEN** a role runs on Codex and starts a turn
- **THEN** unread inbox events are part of the turn's context
Test: `tests/test_hooks.py` (InboxHook: codex, ConfirmGuard: codex), `tests/test_dispatch.py` (OwnCommand)

### Requirement: Outbound connections only
The bridge SHALL run on the owner's machine and reach the chat server over outbound connections only (websocket and polling; without a live websocket — polling every tick).
Inbound connections from the chat server to the owner's machine MUST NOT be required.

#### Scenario: no websocket
- **WHEN** the chat server does not serve the websocket
- **THEN** the bridge polls channels every tick and delivers posts
NEW (upstream has no regression).
Test (the websocket path, live): `tests/test_link.py` (Real.test_serve_over_the_websocket)

### Requirement: The owner's reaction is an event
The owner's reaction on a role's post SHALL reach the role as a `reaction` event with meaning: 👍 — yes, ❌ — no, 👀 — seen.

#### Scenario: the owner puts 👍
- **WHEN** the owner puts 👍 on a role's post
- **THEN** the role's inbox gets a `reaction` event "yes"
Oracle: `chat-link.test.sh`. Test: `tests/test_link.py` (Real.test_owner_reaction_is_an_event)

### Requirement: A dead role token skips the role, not the connection
A connection's bot whose token the chat server refuses as invalid (HTTP 401/403 — a revoked or retired bot's token file left behind) SHALL be skipped when the connection comes up: one warning naming the role and the error, the role kept out of the bots, ids and handles, and the remaining roles of the connection come up and deliver as usual.
Any other failure of the probe (network, server error) is not "dead" — it keeps the connection in the retry queue as before.
A pass over the bots SHALL be isolated per bot: a bot's pass that fails is logged and the remaining bots, the "not delivered" warnings, the tick hooks and the heartbeat of that pass still run; the failed bot is retried on the next pass.

#### Scenario: a retired bot's token file stays behind
- **WHEN** the bridge starts with token files of three roles and one of them was revoked on the server
- **THEN** the connection comes up, the two live roles deliver, the log has one warning naming the dead role; the other roles lose nothing
NEW. Test: `tests/test_link.py` (DeadToken), `tests/test_link.py` (Real)

#### Scenario: one role's pass fails mid-connection
- **WHEN** during a pass one bot's channels call raises (the server refused this bot for the moment)
- **THEN** the other bots are passed in the same pass, the pass finishes its bookkeeping, and the failed bot is retried on the next pass
NEW. Test: `tests/test_link.py` (DeadToken)

#### Scenario: the server is down while the context builds
- **WHEN** the probe of any bot fails with a network error or a 5xx (not 401/403)
- **THEN** the connection is not declared up — it stays pending for the retry (the restart-after-server behaviour of "The bridge survives a restart of the chat server" is unchanged)
NEW. Test: `tests/test_link.py` (DeadToken)

### Requirement: A series of refused tokens alerts over a live connection
When the chat server refuses several role tokens of one connection with HTTP 401/403 — at least `AIMOST_401_ALERT_ROLES` distinct roles (default 3) seen in its passes — the bridge SHALL post one alert naming the connection, the roles and the revival steps into the admin channel (`ADMIN_CHANNEL`, default `admin-log`) of the default connection, or of any other live connection when the default is down or is the failing one; the alert repeats no sooner than `AIMOST_401_ALERT_COOLDOWN_S` (default 3600) after the last one.
A connection whose every token is refused at start SHALL fire the same alert on its second consecutive all-refused start (it stays in the retry queue either way; a successful start clears the counter).
Below the threshold the per-role warning of "A dead role token skips the role" stays the whole reaction.

#### Scenario: the server stops accepting every token
- **WHEN** a live connection's passes raise 401 for three of its role bots
- **THEN** one post appears in an admin channel of a connection whose tokens still work, naming the failing connection and that reissuing is required after the flag came back on; further passes of the same episode add no posts

#### Scenario: the bridge cannot start at all
- **WHEN** every token of a connection is refused twice in a row at start
- **THEN** the connection stays pending for retries and one alert reaches a live connection's admin channel

#### Scenario: the failing connection was the default one
- **WHEN** the alert must go out and the default connection's own tokens are refused
- **THEN** the alert is posted over another live connection, not lost
NEW. Test: `tests/test_link.py` (RefusedAlert)

### Requirement: A free session title is not a role
A session whose last title cannot name an inbox (it does not match `NAME_RE`: spaces, non-Latin letters, other punctuation) SHALL be treated as a session without a role: every hook (`inbox`, `ask-guard`, `confirm-guard`, `peer-guard`, `quote-guard`, the GitLab hook) passes it by without output and without an error.
Renaming a role session to such a title MUST NOT keep the previous role; renaming it back to a role name makes it that role again.

#### Scenario: a session is renamed to a title with spaces and Cyrillic
- **WHEN** the bridge is installed and a session's last title is `Release notes — черновик`
- **THEN** its `AskUserQuestion` is not blocked, and the inbox and guard hooks exit 0 with no output

#### Scenario: a role session takes a free title
- **WHEN** a session titled `flags` is renamed to `Release notes — черновик`
- **THEN** it has no role (not `flags`); renamed back to `flags`, it is the `flags` role again
Test: `tests/test_hooks.py` (RoleName.test_a_free_title_is_not_a_role), `tests/test_gitlab.py` (Hook.test_a_free_session_title_is_not_a_role)

### Requirement: A streak of the same wake failure alerts the owner once
A single wake failure is ordinary and stays in the log.
When the same kind of wake (`-p`, resume, own command) fails for the same role `AIMOST_WAKE_ALERT_N` times in a row (5 by default, counted across dispatcher restarts) with no success between, the dispatcher SHALL log an `ALERT` line naming role, kind and streak, and post the owner one direct message from the role's bot; the same kind SHALL NOT re-alert sooner than `AIMOST_WAKE_ALERT_COOLDOWN_S` (3600 s).
A successful wake of that kind SHALL reset the streak.
Failing to post the alert MUST NOT stop the dispatcher.

#### Scenario: the provider is down for the messenger
- **WHEN** the `-p` wake fails five passes in a row for a role with unread events
- **THEN** an `ALERT` line names the role, `-p` and the streak, and the owner gets one DM from the role's bot
- **AND** the sixth failure adds no message before the cooldown, while a success clears the streak
Test: `tests/test_dispatch.py` (WakeAlert)

### Requirement: Setup checks and fixes the first-run chain
`aimost setup --check` SHALL verify the first-run chain of the bridge on this machine and print one line per failure, each naming the command that fixes it: the plugin installed and enabled in Claude Code and at its newest cache version; each running bridge service started from the same code the plugin cache points at; the role admitted in `SESSIONS` and listed in `wake.list`; the role's session settings accepting inbound messages (`crossSessionInbound`).
`aimost setup --fix` SHALL perform the idempotent half — rewrite a lagging service unit to the current code line and restart it, add a missing `wake.list` line — and then print what it MUST NOT do for the person (writing Claude Code settings, the connection file, the bot token, server-side registration) as the exact commands to run.

#### Scenario: the units lag behind the plugin
- **WHEN** a service unit runs `PYTHONPATH` of an older release than the plugin cache
- **THEN** `--check` names the mismatch and `aimost setup --fix` rewrites the unit and restarts the service, once more `--check` passes
Test: `tests/test_setup.py` (a stale unit fixture)

#### Scenario: a wake word nobody ships
- **WHEN** `--check` runs on a machine without the plugin, or enabled but older than its cache
- **THEN** the failure line names the plugin install or update command
Test: `tests/test_setup.py` (a bare-install fixture)

#### Scenario: the session holds inbound messages
- **WHEN** the role's session settings leave inbound messages for a person to review
- **THEN** `--check` says so and names `crossSessionInbound` and the file to set it in; `--fix` does not write there
Test: `tests/test_setup.py` (a settings fixture)

#### Scenario: what fix refuses to do
- **WHEN** the role has no connection or no `wake.list` line
- **THEN** `--fix` adds the `wake.list` line and prints the connection step as the exact command, touching no token and no connection file
Test: `tests/test_setup.py`

### Requirement: Every delivery decision leaves one record in the decision log
The [bridge](../../../docs/glossary.md#bridge) SHALL write one record of the [decision log](../../../docs/glossary.md#decision-log) for every decision it, the inbox, the dispatcher or a delivery hook takes about a post, naming the decision by a reason code, the role, the connection, the post id and thread id where the decision concerns a post, and the inbox line number where an event exists.
The codes are: `routed` (a post reached a role's inbox, with the rule that matched), `not-routed` (with `no-rule`, `muted`, `edge-paused`, `loop-guard` or `unknown-addressee` as the reason), `excluded-role` (once per bridge start for a role the connection's `EXCLUDE` names), `event-written` (with the line number and whether the event is held), `held` and `released` (working hours), `peer-deferred` (a peer's post not handed over in an owner's turn), `wake-sent` (the kind, the adapter and the result — `ok`, `failed` or `timeout`), `wake-skipped` (with `mode-cli`, `cli-no-live`, `busy`, `waiting`, `served`, `relaunch-off`, `relaunch-warn`, `nobody`, `adapter-error`, `silent` or `unknown-fields` as the reason), `wake-verdict` (`read` or `not-read` with the seconds) and `read` (the line range an acknowledgement moved the cursor over, and who read).
A post that nobody could have expected to reach a role — talk between people, a bot's post that does not mention the role — SHALL leave no record.
A skipped wake SHALL be recorded once per role and batch of unread events, not once per dispatcher pass.
A record SHALL carry a schema version, a time and a one-line reason in words, and MUST NOT carry the text of a message beyond a preview of at most 80 characters taken after redaction.

#### Scenario: a post to a role whose mode is cli
- **WHEN** a person mentions the role's bot, and the role's mode is `cli`
- **THEN** the log has a `routed` record with the post id and `mention`, an `event-written` record with the inbox line, and a `wake-skipped` record with `mode-cli` naming the mode's source
- **AND** no `wake-sent` record exists for that line
Test: `tests/test_link.py` (Trace.test_routed_to_a_cli_role), `tests/test_dispatch.py` (Trace.test_cli_role_is_skipped_once_per_batch)

#### Scenario: a post nobody was meant to get
- **WHEN** two people talk in a thread of a channel no role owns, and one post mentions a name that is not in the chat
- **THEN** the talk leaves no record, and the mistyped name leaves a `not-routed` record with `unknown-addressee`
Test: `tests/test_link.py` (Trace.test_people_talk_leaves_nothing, Trace.test_unrouted_owner_post_no_rule_and_unknown_addressee)

#### Scenario: a thread guarded against a loop
- **WHEN** the loop guard stops the seventh agent post in a row of a thread
- **THEN** a `not-routed` record with `loop-guard` names the post and the thread, and a post stopped by the edge's pause mark leaves `edge-paused`
Test: `tests/test_link.py` (Trace.test_loop_guard_and_edge_pause)

#### Scenario: a post held for the working hours, then released
- **WHEN** a colleague's post arrives outside a role's `HOURS`, and the hours open later
- **THEN** a `held` record names the schedule at the time of the post, and a `released` record at the opening, before the `wake-sent` record
Test: `tests/test_inbox.py` (Trace.test_held_and_released), `tests/test_dispatch.py` (Trace.test_wake_after_release)

#### Scenario: the session reads
- **WHEN** a session acknowledges its unread events
- **THEN** one `read` record names the line range and the reader, written after the cursor moved
Test: `tests/test_inbox.py` (Trace.test_read_follows_the_cursor)

### Requirement: The decision log never costs a delivery
Writing a record SHALL be a bounded local append that does no network call and waits for no lock, and a failure of any kind — an unwritable or full directory, a bad value in a field, a bug in the writer — MUST NOT stop, delay or change a delivery, a wake, an acknowledgement or a hook's answer: the writer swallows it, and names the first failure of an hour on its process's error stream.
The log SHALL be on unless `AIMOST_TRACE=0`.
A record SHALL be one line of at most 4000 bytes written by one system call, so that the bridge, the dispatcher and the sessions' hooks, which are separate processes, append to one file without losing or splicing a line.
A reader MUST skip a line it cannot parse.

#### Scenario: the trace directory is unwritable
- **WHEN** the directory of the log is read-only while a post is delivered and an unread event is acknowledged
- **THEN** the event is in the inbox, the cursor moves, the wake runs as without a log, and one stderr line names the failure
Test: `tests/test_trace.py` (Writer.test_failure_never_reaches_the_caller), `tests/test_link.py` (Trace.test_delivery_survives_a_dead_log)

#### Scenario: three processes append at once
- **WHEN** three processes write a thousand records each into one log
- **THEN** every record is whole and parses, and none is lost
Test: `tests/test_trace.py` (Concurrent.test_appends_do_not_splice)

### Requirement: The decision log is bounded and private
The log SHALL live under the state directory in `trace/`, a directory of mode 0700 with files of mode 0600, as `decisions.jsonl` and at most two rotated files; a writer that finds the current file at or above the cap (2 MiB by default, `AIMOST_TRACE_MAX_BYTES`) rotates it, the oldest rotated file is dropped, and a writer that cannot take the rotation lock without waiting appends and goes on.
Every string of a record SHALL be redacted before it is written: email addresses, credential-shaped words, `key=value` secrets, URLs carrying credentials, private-key blocks, and any value the bridge itself holds as a token or secret; the preview (`AIMOST_TRACE_PREVIEW`, 80 characters by default, `0` for none) is cut after redaction.
No record SHALL carry a launch command line or a wake prompt.

#### Scenario: a post with a secret in its text
- **WHEN** a post whose text holds an email address and a `token=…` pair is delivered
- **THEN** the records hold the preview with `<email>` and `token=<redacted>`, never the original words
Test: `tests/test_trace.py` (Redact)

#### Scenario: the log reaches its cap
- **WHEN** the current file reaches the cap
- **THEN** it becomes the first rotated file, the next record starts a new one, and the total stays within three files of the cap
Test: `tests/test_trace.py` (Rotation)
