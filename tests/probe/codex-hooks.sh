#!/usr/bin/env bash
# Codex hook probe (#101 group 0, design D1): records what Codex hands its hooks. Runs inside the stand's container
# (tests/integration/codex/run.sh bash /ai-most/tests/probe/codex-hooks.sh); hooks only as -c session flags, never in
# CODEX_HOME; records go to $PROBE_REC (default /stand/probe.jsonl).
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
