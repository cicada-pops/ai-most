# Design — confirm-binds-command

## Decisions

### D1. The card shows the commands
A binding the owner cannot see binds nothing: the session writes `commands` itself, so the owner's press is the only check that the commands are the action described.
The card shows them in a code block under the steps.
Since the card is a chat post, a command carrying a secret would be posted; `aimost confirm` already refuses a bare shell command in a meaning field, and a command with a secret value has no place in a confirmation — the session puts the secret in the environment and names the variable.

### D2. A whole match, not a prefix
The command after the prefix is compared as a whole with each listed command, after collapsing runs of whitespace.
A prefix match would let `deploy.sh prod && rm -rf data` through under `deploy.sh prod`.

### D3. Not covered — refused and not spent
A command that matches no listed command is refused with the list in the hint and leaves the confirmation unused, so the session can correct itself within the window, as for a merge outside `merges`.

### D4. Several commands, one "yes"
The action the owner confirms is often several commands: a backup, the change, a reload, a check.
Each listed command may run once within the window, in any order; the confirmation is spent when every listed command has run, and the window still ends at 15 minutes.
A listed command run a second time is refused.
A merge confirmation stays spent by its first use, as today.

## Questions

### Q1. Does a confirmation without `commands` still cover a dangerous command that is not a merge?
Default taken 06.12, awaiting the owner: no — such a command is refused and the hint says to name it in `commands`.
A confirmation of a merge only needs `merges`, as today.
