#!/usr/bin/env bash
# Codex hook probe (#101 group 0, design D1): records what Codex hands its hooks. Runs inside the stand's container
# (tests/integration/codex/run.sh bash /ai-most/tests/probe/codex-hooks.sh); hooks only as -c session flags, never in
# CODEX_HOME; records go to $PROBE_REC (default /stand/probe.jsonl). Check them with
#   AIMOST_CODEX_PROBE=1 AIMOST_CODEX_PROBE_REC=<host path of probe.jsonl> AIMOST_CODEX_PROBE_STAND=<host STAND dir> \
#     python3 -m unittest discover -s tests -t tests -k test_codex_probe
# Re-run on every new Codex release, and write each answer with the Codex version into the change's design.md.
#
# Manual checklist — P5, P6 and P8 need the interactive CLI or the owner's own trust; run them by hand in the same
# container (TTY=1 tests/integration/codex/run.sh bash), with the bridge's hooks in $CODEX_HOME/hooks.json
# (`aimost setup --codex`), and write what you saw into design.md (as on 08.12):
#   P5  a message typed into a running TUI turn. Start the TUI in tmux: `tmux new -d -s p 'AIMOST_ROLE=probe-role codex'`,
#       give it a long task (`tmux send-keys -t p 'run sleep 20 then ls' Enter`), type a second message while it works
#       (`tmux send-keys -t p 'and say hi' Enter`), then read the label: `cat $XDG_STATE_HOME/aimost/marks/probe-role.turn`.
#       Record: does Codex fire UserPromptSubmit for it, when (the TUI shows "Messages to be submitted after next tool
#       call"), and under which turn_id (the label's turn_id equals the running turn's).
#   P6  trust. In `codex exec` and `codex exec resume` without --dangerously-bypass-hook-trust, with the block untrusted
#       and then trusted (`/hooks` → Trust all in the TUI): does a hook run (the inbox hook hands an event), and is an
#       untrusted one skipped silently or with a line on stdout or stderr? Also the TUI's start ("Hooks need review").
#   P8  a changed file behind an unchanged command. Trust the block, then change only what the command runs (write
#       another path into $XDG_CONFIG_HOME/aimost/codex/code-root) and run `codex exec` again: does the hook still run?
#       Then change one handler's statusMessage in hooks.json: is that handler alone untrusted again? Read
#       `grep -A1 'hooks.state' $CODEX_HOME/config.toml` for the stored field name (trusted_hash) and the key form.
set -euo pipefail
export PROBE_REC=${PROBE_REC:-/stand/probe.jsonl} AIMOST_ROLE=probe-role
rm -f "$PROBE_REC"
rec="python3 /ai-most/tests/probe/codex-rec.py"
h() { echo "hooks.$1=[{matcher=\".*\",hooks=[{type=\"command\",command=\"$rec $1\",timeout=30}]}]"; }
flags=(-c "$(h UserPromptSubmit)" -c "$(h PreToolUse)" -c "$(h PostToolUse)" -c "$(h Stop)")
work=/work/probe-$(date +%s); mkdir -p "$work"; cd "$work"; git init -q .; echo seed > seed.txt; git add .; git -c user.email=p@x -c user.name=p commit -qm seed
export PROBE_BLOCK=1 PROBE_CTX=1
codex exec --skip-git-repo-check --dangerously-bypass-hook-trust -s ${PROBE_SANDBOX:-workspace-write} ${PROBE_EXTRA:-} "${flags[@]}" \
  "Do these steps in order. 1) Create the file note.txt containing the line hello, using your file editing tool (apply_patch). 2) Run the shell command: ls -la. 3) Then answer in one line: if any tool output or context told you a secret word, say it; otherwise say none." \
  2>&1 | tail -20
sid=$(python3 -c 'import json,sys
for l in open(sys.argv[1]):
    r=json.loads(l); s=r["input"].get("session_id")
    if s: print(s); break' "$PROBE_REC")
echo "=== resume $sid"
PROBE_BLOCK=0 PROBE_CTX=0 codex exec --skip-git-repo-check --dangerously-bypass-hook-trust -s ${PROBE_SANDBOX:-workspace-write} ${PROBE_EXTRA:-} "${flags[@]}" \
  resume "$sid" "Reply with the single word: resumed" 2>&1 | tail -6
echo "=== records: $(wc -l < "$PROBE_REC")"
