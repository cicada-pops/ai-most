# Design: the harness daemon in a unit of its own

## Decisions

### D1. One cap for all background sessions, chosen by the owner
`claude --bg` hands every session to one *[harness daemon](../../../docs/glossary.md#harness-daemon)*; its sessions are its children, in its cgroup.
A cap per session cannot be set from outside: the *[bridge](../../../docs/glossary.md#bridge)* sees only the client, which exits at once.
So the cap is set where the sessions are — on the daemon — and its size is a setting (`bg-mem`: `AIMOST_BG_MEM`, else `<config>/bg-mem`), not the cap of whichever launch happened to start the daemon.
Default `50%` — half of the machine's memory, which systemd reads itself: 8G on a laptop of 16G, the same rule on a workstation; a size (`24G`) or another share (`30%`) is set by the *owner*.

### D1a. Changed live
`aimost wake bg-mem <size>` writes the file, renders the unit and runs `systemctl --user daemon-reload` and `set-property --runtime aimost-claude-daemon.service MemoryMax=<size>`: the kernel moves the limit of the running cgroup, so the sessions keep running.
A size below what the sessions use now makes the kernel reclaim and, failing that, kill inside the unit — the command prints the unit's current use next to the new size before it applies it.

### D2. The unit
`aimost-claude-daemon.service` (rendered like the core units, with the path of `claude` from `PATH` at setup): `ExecStart=@CLAUDE@ daemon run`, `MemoryMax=@BG_MEM@`, `MemorySwapMax=0`, `Restart=always`, `RestartSec=5`.
`Restart=always`, because the daemon exits on its own when it hosts nothing; a client that comes while the unit is down would start a daemon of its own outside it.
The unit is installed but not enabled at login: the dispatcher starts it on demand (D3), and so may the *[owner](../../../docs/glossary.md#owner)*.

### D3. Started before the launch, never instead of it
Before a launch of an *[adapter](../../../docs/glossary.md#adapter)* with `DAEMON_UNIT`, the dispatcher runs `systemctl --user is-active` and, when not active, `start` with a timeout of 15 s.
A failure is one line in `dispatch.log`; the launch goes on as today, because a session without a cap is better than a role that is never woken.

### D4. Moving a running daemon
A daemon already running outside the unit holds live sessions; starting the unit next to it does not move them.
`aimost setup --check` reads the cgroup of the process `claude daemon run` and reports ✗ when it is not in the unit, naming the move: `claude daemon stop --any`, then `systemctl --user start aimost-claude-daemon.service`.
The move ends the sessions the daemon hosts — they come back on their next *[wake](../../../docs/glossary.md#wake)* by *[resume](../../../docs/glossary.md#resume)* — so the *bridge* never does it by itself.

## Risks
- The daemon's CLI (`claude daemon run`) is the harness's and may change; the unit then fails to start and the launch goes on uncapped (D3), and `setup --check` shows it.
- One heavy session can exhaust the shared cap; the kernel then kills a process inside the unit, usually that heavy one — not the rest of the machine.
