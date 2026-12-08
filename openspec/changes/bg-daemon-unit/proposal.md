# The harness daemon runs as a unit with a memory cap

## Why

A session `claude --bg` resumes lives in the *[harness daemon](../../../docs/glossary.md#harness-daemon)*, and today that daemon is started on demand by whichever client comes first.
When the client is a *[wake](../../../docs/glossary.md#wake)* of the dispatcher, the daemon lands in that launch's scope, which has no memory cap by design, so every session it hosts runs without one.
A host that refuses an agent's commands when its process has no memory cap then leaves every resumed session unable to run a single command.
On 08.12 the daemon of the author's machine sat in the scope of one wake; a cap set on that scope by hand bound all background sessions together, at a size nobody had chosen for them.

## What changes

- `aimost setup` installs the user unit `aimost-claude-daemon.service`: it runs `claude daemon run` under `MemoryMax` from the setting `bg-mem` (default `50%` of the machine's memory) and `MemorySwapMax=0`, restarted when it exits.
  The cap bounds the background sessions together, at a size the *[owner](../../../docs/glossary.md#owner)* chose.
- The cap is a setting: the file `<config>/bg-mem` holds a size (`32G`), a share of the memory (`40%`) or `off`, `AIMOST_BG_MEM` overrides it, and `aimost wake bg-mem [<size>|off]` shows or sets it.
  A new size applies at once to the running unit (`systemctl --user set-property`) and to its file, so no background session is restarted; `off` leaves the unit out and resumes sessions as today.
- Before it resumes a role of the `claude` *[adapter](../../../docs/glossary.md#adapter)*, the dispatcher starts that unit when it is not active, so the client finds the daemon already in the unit and does not start one of its own.
  The launch itself stays a scope without a cap: it holds only the client.
- The unit not starting does not stop the *wake*: the session is resumed as today, and the dispatcher's log names the unit's failure.
- `aimost setup --check` reports where the running daemon lives: in the unit ✓, elsewhere ✗ with the command that moves it.
- Without a user systemd (macOS) nothing changes.

## Impact

- Affected specs: `delivery` (the requirement "The memory cap applies to what it bounds" modified).
- Affected code: `src/aimost/data/systemd/aimost-claude-daemon.service` (new), `src/aimost/install.py`, `src/aimost/dispatch.py`, `src/aimost/adapters/claude.py` (the *adapter* names its daemon unit), `tests/test_dispatch.py`, `tests/test_setup.py`.
- Rollout: the daemon running now stays where it is until it is moved; moving it ends the background sessions it hosts, so the move is done once, at a quiet moment, by the *owner*'s word.
