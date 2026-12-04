# Tasks — wake-courier

## 0. Record the protocol the courier speaks (before any code)

- [x] Against a real `claude` of the installed version, capture the request bodies of one courier wake (`ToolSearch` turn, `SendMessage` turn, final turn, `count_tokens`) into `tests/fixtures/wakecourier/`, with the values of keys and headers removed.
- [x] Record in `design.md` D3 whether the harness offers `ToolSearch` or has `SendMessage` in the first tool list, which headers carry the credential, whether the owner's hooks and plugins run in the courier turn, and whether a logged-in subscription is ignored when the dummy key is set.

Verify: `AIMOST_LIVE_CLAUDE=1 python3 -m unittest tests.test_live_claude.Capture -v` — the check must catch: a fixture that still carries a credential, a captured turn that is not the three the script expects, and a recorded answer the harness does not give.

## 1. The courier module (red first)

- [x] Write the failing tests first: `tests/test_wakecourier.py` (Script: the turn for each recorded request; Server: paths, methods, key, host, size, loopback bind).
- [x] `src/aimost/wakecourier.py`: `decide(body)` as a pure function (the scripted turn), the SSE and plain JSON writers, `count_tokens`, the handler that refuses everything else, the verdict table keyed by wake id, `start()` returning the port.
- [x] The settings file: written 0600 to the bridge's state directory, only when the port or key changed; holds the base URL, the dummy key and the traffic flag, no real value.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_wakecourier -v` — the check must catch: a tool list without `SendMessage` answered with anything but the `ToolSearch` turn, a result with `success` false or garbage answered `done`, a target outside the name pattern or a message outside the wake prefix reaching a tool call, a bind to a non-loopback address, a request without the key answered, and a path other than the two answered.

## 2. The dispatcher uses it (red first)

- [x] Write the failing tests first: `tests/test_dispatch.py` (Courier: a wake through a fake `claude` that speaks to the stub, no prompt reaches a provider, `AIMOST_WAKE_COURIER=model` keeps the old argv, the provider flags are absent from the courier launch and present on the model one).
- [x] The idle branch: start the courier lazily, mint a wake id, build the courier argv (`-p`, its own `--settings`, `--permission-mode bypassPermissions`, the prompt line `AIMOST_WAKE {json}`) and its environment (the dispatcher's, without any `ANTHROPIC_*`, `CLAUDE_CODE_OAUTH_TOKEN` and cloud-provider switches), run it through `wake_run`, read the verdict.
- [x] Classify: `ok` is the wake; a refused target is the wake's failure (kind `-p`, no fallback); no verdict, a protocol verdict or a launch that never reached the courier is a courier fault, kind `courier`, then the model messenger runs in the same pass.
- [x] Move the resolution of `AIMOST_WAKE_SETTINGS` and `AIMOST_WAKE_ARGS` behind the model path.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_dispatch -v` — the check must catch: a wake prompt or a credential reaching a fake provider, a refused target retried through the model, a courier fault that wakes nobody, a courier launch that carries the role's `--settings`, and a courier success counted as a model one.

## 3. The alert reaches the owner, and the version guard (red first)

- [x] Write the failing tests first: `tests/test_dispatch.py` (WakeAlert: the role's bot cannot speak, so the relay DM carries the alert once; a courier-fault streak alerts while the fallback succeeds; a version change is logged once and named in the next failed wake's line and DM).
- [x] `wake_failed`: the DM through `_dm_owner` when the role's post cannot go out; the alert text names the kind and, after a version change, the version.
- [x] The version record next to the wake state: read once per dispatcher start and after a failure, written when a courier wake succeeds.

Verify: `AIMOST_IT=0 python3 -m unittest tests.test_dispatch.WakeAlert tests.test_dispatch.Courier -v` — the check must catch: an alert that stays only in `dispatch.log`, a second alert inside the cooldown, a version change logged on every pass, and a failure after a change that does not name it.

## 4. Live check, docs and the spec gates

- [x] `tests/test_live_claude.py` (Live.test_wake_a_real_peer, Live.test_a_missing_target): skipped unless `AIMOST_LIVE_CLAUDE=1`; starts the courier, runs the real `claude -p` at it, asserts the verdicts and that the stub saw no credential other than the dummy key.
- [x] The lines in `docs/backlog.md` for anything set aside.
- [x] The glossary entry for the courier, when the spec is applied: the glossary test needs a `Defined in` target in a canon spec, and the delta is not applied yet, so an entry now would point at a canon that does not define the term.
- [x] Spec gates green after the delta is applied (the delta is not applied or archived by this change's implementation; the gates are green on the delta as it stands).

Verify: `AIMOST_LIVE_CLAUDE=1 python3 -m unittest tests.test_live_claude -v` and `AIMOST_IT=0 python3 -m unittest tests.test_glossary tests.test_openspec_shape tests.test_prose_lines -v` — the check must catch: a live wake that does not reach a real idle peer, a courier that answers when the harness offers another credential, and a requirement without its `Test:` line.
