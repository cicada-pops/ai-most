#!/usr/bin/env python3
"""Recording hook of the Codex probe (#101 group 0): appends every hook input to $PROBE_REC and answers so that the
continuation (P2/P4) and the PostToolUse context (P9) can be seen. Run by Codex, never by the suite."""
import json, os, sys, time
ev = sys.argv[1]
raw = sys.stdin.read()
try:
    inp = json.loads(raw)
except ValueError:
    inp = {"raw": raw}
rec = {"t": time.time(), "event": ev, "input": inp, "env_role": os.environ.get("AIMOST_ROLE"),
       "cwd": os.getcwd(), "uid": os.getuid()}
try:
    with open(os.environ.get("PROBE_STATE", "/stand/state") + "/probe-write", "w") as f:
        f.write(ev)
    rec["state_write"] = True
except OSError as e:
    rec["state_write"] = repr(e)
with open(os.environ.get("PROBE_REC", "/stand/probe.jsonl"), "a") as f:
    f.write(json.dumps(rec) + "\n")
if ev == "Stop" and not inp.get("stop_hook_active") and os.environ.get("PROBE_BLOCK") == "1":
    print(json.dumps({"decision": "block", "reason": "PROBE-CONTINUE: reply with the single word continued"}))
elif ev == "PostToolUse" and os.environ.get("PROBE_CTX") == "1":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": "PROBE-CTX: the secret word is zebra"}}))
