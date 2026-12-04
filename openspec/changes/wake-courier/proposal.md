# Wake an idle session through a deterministic local courier, not a model: `wake-courier`

## Why

Waking a live idle session is one inter-session message: "N new in inbox — /inbox".
Today the dispatcher gets that message sent by a real model call: it runs `claude -p` on a cheap model and the model makes the harness execute one `SendMessage` tool call.
The action is fully determined — the target and the text are known before the call — so the model contributes nothing but cost and fragility.
On one working day that was 64 model calls for 64 wakes; and when the provider's monthly limit ended, every wake failed for about 40 minutes with `API Error 429 usage limit reached`, while the only trace of the alert was a line in `dispatch.log`.

The message cannot be sent any other way from outside: reaching a session through its socket needs the sender's token, and the harness gives that token only to its own process.
So the harness process must stay the sender, and only the model behind it can be replaced.
The harness takes its model's address from its settings, so a small server on the loopback interface that speaks just the one scripted turn can stand in for it.
This was prototyped and verified on 04.12: a wake takes about 4.5 seconds, makes three local requests and costs zero tokens; a missing target returns `success: false`, a real idle peer returns `success: true`.

## What changes

- A new module `wakecourier` in the bridge: a stdlib HTTP server bound to 127.0.0.1 that implements `POST /v1/messages` (streaming and not) and `POST /v1/messages/count_tokens`, and answers one scripted turn — find the `SendMessage` tool if it is not in the tool list yet, send the message the dispatcher asked for, report `done` or `error: …` by the tool result's `success` flag.
  It lives as one thread inside `dispatch serve`, on a random port written to a 0600 settings file of its own (`design.md`, D2).
- The idle branch of the dispatcher launches `claude -p` at that server by default; `AIMOST_WAKE_COURIER=model` restores the model messenger.
  The dispatcher takes the verdict from the courier itself, not from the exit code of `claude -p`, and tells a fault of the courier (the harness changed its protocol) from a fault of the target (no such session).
  Only a fault of the courier falls back to the model messenger in the same pass; a fault of the target is the wake's failure, as today.
- The provider flags of the role (`AIMOST_WAKE_ARGS`, the resolved `--settings`) no longer reach the courier, which never talks to a provider; they stay for the model messenger and for the closed-session launches.
- The streak of wake failures alerts the owner in a direct message that does not depend on the role: when the role's bot cannot speak (no recent event to name a connection, or the post failed), the relay direct message of the registry alerts carries it, once per streak.
  A courier fault is its own failure kind, so a model fallback that keeps succeeding — the silent cost — still alerts after the streak.
- A version guard: the courier records the `claude --version` it was last verified against and logs once when the version changes; a failed wake after a change names it as the likely cause, in the log and in the alert.
- Tests without a real model or network, and a live check over a real `claude` that runs only with `AIMOST_LIVE_CLAUDE=1`.

## Impact

- Affected specs: `delivery` (the waking requirement and the provider-flags requirement modified; the failure streak requirement modified; the courier, its refusals, the fallback and the version guard added).
- Affected code: new `src/aimost/wakecourier.py`; `src/aimost/dispatch.py` (the idle branch, the verdict, the failure kinds, the alert DM).
- Affected tests: new `tests/test_wakecourier.py`, `tests/test_live_claude.py`; `tests/test_dispatch.py` (Courier class; the existing idle-wake and alert tests run the model path, `AIMOST_WAKE_COURIER=model`, or are moved to the courier by a fake `claude`).
- Overlaps the `wake-adapters` change: both modify "Waking an idle or closed session"; whichever is applied second rebases its delta onto the other.
- Deployment: the dispatcher unit is restarted (`aimost setup --fix` already rewrites a lagging unit); nothing to register, no new secret, no new outbound connection.
- Needs the owners' answers to Q1 and Q2 before group 1 starts (`design.md`).
- Out of scope: the launches of closed sessions (adapters) and `/inbox` itself are untouched.
