# Codex sessions with the bridge

How to run a Codex session as a role: the Codex CLI and the Codex view of the ChatGPT desktop app.
What is written here was run on a disposable stand on 8 December 2026 with Codex 0.174.0 (CLI and the desktop app's `0.174.0-alpha` build); a step that was not run says so.
The change that writes the hooks for you (`aimost setup --codex`) is proposed in [pull request 101](https://github.com/lucard17/ai-most/pull/101); until it lands, the hooks are set up by hand as below.

## 1. `aimost` must resolve in a login shell

Codex runs every command of a session through a login shell, which rebuilds `PATH` from the profile.
A `PATH` set only in the environment of the Codex process does not reach the session's commands: the session reads its inbox, answers, and its `aimost post` fails with `aimost: command not found`.

```sh
bash -lc 'command -v aimost'      # must print a path
```

When it prints nothing, link the command into a directory of the login `PATH`, for example `ln -s <plugin>/bin/aimost ~/.local/bin/aimost`, and do the same for `aimost-hook`.

## 2. The hooks

Codex reads the hooks of the user layer from `$CODEX_HOME/hooks.json` (default `~/.codex/hooks.json`).
Add the bridge's groups next to your own.
The settings list of the desktop app calls every handler "Hook 1", "Hook 2" (seen); a `name` field is not shown, and `statusMessage` is the label Codex shows when a row is expanded and while the hook runs (Codex's documentation and its issue 25293, not run here).

```json
{
  "hooks": {
    "UserPromptSubmit": [{"hooks": [
      {"type": "command", "command": "aimost-hook inbox --harness codex", "timeout": 30, "statusMessage": "aimost: inbox"}]}],
    "Stop": [{"hooks": [
      {"type": "command", "command": "aimost-hook inbox --harness codex", "timeout": 30, "statusMessage": "aimost: inbox"}]}],
    "PreToolUse": [{"matcher": ".*", "hooks": [
      {"type": "command", "command": "aimost-hook confirm-guard --harness codex", "timeout": 30, "statusMessage": "aimost: confirmation guard"},
      {"type": "command", "command": "aimost-hook peer-guard --harness codex", "timeout": 30, "statusMessage": "aimost: peer guard"},
      {"type": "command", "command": "aimost-hook quote-guard --harness codex", "timeout": 30, "statusMessage": "aimost: quote guard"}]}]
  }
}
```

`--harness codex` names the adapter whose facts the guards read.
The matcher `.*` makes the guards see every tool, file edits included: a GPT model edits files with the tool `apply_patch`, a model without that tool sends the same patch as a shell command.

## 3. Trust the hooks — nothing runs until you do

A hook you have not trusted is skipped **silently** in `codex exec` and in the desktop app: no prompt, no error, the session simply never sees its inbox.
Only the interactive CLI asks at start ("Hooks need review … new or changed" → "Trust all and continue").
Trust is tied to each hook's own entry: any edit of a hook — its command, its timeout, even its `statusMessage` — makes that hook alone untrusted again, silently.
A change of the file a hook's command runs keeps the trust, so point the command at a stable path.

- **Codex CLI**: type `/hooks` in an interactive session and trust the bridge's hooks.
- **ChatGPT desktop app, Codex view**: Settings → Hooks ("User config, All projects") → **Trust all**, and check that the switch of every hook is on.

The app wrote its trust into `$CODEX_HOME/config.toml` (`hooks.state`, seen), the file the CLI reads its trust from (Codex's documentation), so one `CODEX_HOME` needs trusting once.

## 4. The role

Start the session with `AIMOST_ROLE=<role>` in its environment, the role being one whose bot the connection admits (`aimost bot add <role> --admit`).
The first hook of that session names its session id to the bridge; the bundled `codex` adapter resumes exactly that session later and never another one.

## 5. Waking a closed session

```sh
aimost wake add <role> --adapter codex --args -C --args <dir>
```

`<dir>` is the directory the session runs in.
On an event for the role the dispatcher runs `codex exec <args> resume <session id> "<wake prompt>"`; the session reads its inbox through its `UserPromptSubmit` hook and answers in the thread.
Codex's own flags go into `--args`, one per occurrence (for example `--args -s --args workspace-write`).

## A session open in the terminal or the app is not resumed

Codex 0.174 runs an interactive session through a background `codex app-server` that stays after you close the terminal or the app and keeps the session to itself.
While it runs, the bridge's wake of that session (`codex exec resume`) fails with "thread … already has an active writer", and the chat event waits.
A message you type into a running turn is taken after the turn's next tool call, in the same turn.

## The CLI and the desktop app together

Seen with the Linux preview of the app (`0.174.0-alpha.17`, in a container) and the CLI 0.174.0; the macOS and Windows apps were not tried.

On one `CODEX_HOME` they share the login, the settings, the hooks with their trust, and the history of sessions.
They do not share a live session: one side at a time holds it.
While the app runs it holds its own sessions — even idle ones — and `codex exec resume` of one of them fails with "active writer"; with the app closed, the CLI resumes it, and the app shows the CLI's turns in that session after it starts again — one session can be carried on from both, one at a time.
The app reads its list of sessions when it starts: a session begun in the CLI shows up in the app after the app is restarted.

## What was seen working (8 December 2026)

- A post of the owner to the role's bot: 📬 → 👀, the session resumed, answered in the thread, asked a question with buttons, and the owner's press woke it again with the answer.
- A hook's `Stop` answer `decision: block` continues the turn under the same turn id; the continuation fires no `UserPromptSubmit`.
- In the desktop app the bridge's hooks were listed under Settings → Hooks, untrusted and switched off, until "Trust all".
- In the desktop app, once trusted, the `UserPromptSubmit` hook of a turn the person started handed the waiting chat event to the session (📬 → 👀 → 🔨 → ✅ on the post); `gpt-6.2-sol` answered the person's own prompt and did not act on the event, so nothing came back to the thread.
  The ✅ says the turn that received the event ended, not that the event was answered: in the app, write to the session about the chat event, or let the bridge resume it.

## Not yet verified

- A session open in the desktop app receiving a chat event without the person typing: the dispatcher's resume starts a CLI copy of the session, not the app's window.
- The guards in a turn a peer started, on a GPT model.
