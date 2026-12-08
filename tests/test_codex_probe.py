"""The Codex probe's records checked (design D1, P1–P4, P7, P9, P10): what Codex hands its hooks, read from the
``probe.jsonl`` that ``tests/probe/codex-hooks.sh`` wrote. Skipped unless ``AIMOST_CODEX_PROBE=1`` and
``AIMOST_CODEX_PROBE_REC`` names that file, so the suite never spends a model turn. P5, P6 and P8 are the manual
checklist in the script's header. ``AIMOST_CODEX_PROBE_STAND`` — the host directory mounted as ``/stand`` in the stand's
container, to read the rollout a record names."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from helpers import SRC  # noqa: F401  (puts src on the path)

from aimost.adapters import codex

REC = os.environ.get("AIMOST_CODEX_PROBE_REC") or ""
ON = os.environ.get("AIMOST_CODEX_PROBE") == "1" and bool(REC)
EVENTS = ("UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")


@unittest.skipUnless(ON, "the Codex probe: AIMOST_CODEX_PROBE=1 and AIMOST_CODEX_PROBE_REC=<probe.jsonl>")
class CodexProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recs = [json.loads(line) for line in Path(REC).read_text().splitlines() if line.strip()]

    def inputs(self, event=None):
        return [r["input"] for r in self.recs if event is None or r.get("event") == event]

    def rollout(self, path):
        p = Path(path)
        stand = os.environ.get("AIMOST_CODEX_PROBE_STAND")
        if not p.exists() and stand and str(p).startswith("/stand/"):
            p = Path(stand) / str(p)[len("/stand/"):]
        return p

    def test_p1_every_input_names_the_session_and_the_turn(self):
        self.assertTrue(self.recs, "no records")
        for ev in EVENTS:
            self.assertTrue(self.inputs(ev), f"no {ev} record")
        for i in self.inputs():
            self.assertTrue(i.get("session_id"), i)
            self.assertTrue(i.get("turn_id"), i)
        self.assertEqual(len({i["session_id"] for i in self.inputs()}), 1, "one session across exec and its resume")
        for tp in {i.get("transcript_path") for i in self.inputs() if i.get("transcript_path")}:
            p = self.rollout(tp)
            if not p.exists():
                self.skipTest(f"the rollout {tp} is not readable here (set AIMOST_CODEX_PROBE_STAND)")
            meta = json.loads(p.read_text().splitlines()[0])
            self.assertEqual(meta.get("type"), "session_meta")
            self.assertEqual(meta["payload"]["id"], self.inputs()[0]["session_id"])

    def blocked_and_continued(self):
        stops = [(k, r["input"]) for k, r in enumerate(self.recs) if r.get("event") == "Stop"]
        first = next(((k, i) for k, i in stops if not i.get("stop_hook_active")), None)
        self.assertIsNotNone(first, "no Stop before the block")
        then = next(((k, i) for k, i in stops if k > first[0] and i.get("stop_hook_active")), None)
        self.assertIsNotNone(then, "the blocking Stop did not continue the turn")
        return first, then

    def test_p2_a_blocking_stop_continues_the_same_turn(self):
        (_, first), (_, then) = self.blocked_and_continued()
        self.assertEqual(then["turn_id"], first["turn_id"])

    def test_p3_a_file_edit_is_apply_patch_with_the_text_where_the_reader_looks(self):
        edits = [i for i in self.inputs("PreToolUse") if i.get("tool_name") == "apply_patch"]
        self.assertTrue(edits, "no apply_patch call: " + ", ".join(sorted({str(i.get("tool_name"))
                                                                           for i in self.inputs("PreToolUse")})))
        for i in edits:
            self.assertIsNotNone(codex.patch_paths(i.get("tool_input"), i.get("cwd")), i.get("tool_input"))

    def test_p4_the_continuation_fires_no_prompt_hook(self):
        (k0, _), (k1, _) = self.blocked_and_continued()
        self.assertFalse([r for r in self.recs[k0 + 1:k1] if r.get("event") == "UserPromptSubmit"])

    def test_p7_the_hook_inherits_the_role_and_writes_the_state(self):
        for r in self.recs:
            self.assertEqual(r.get("env_role"), "probe-role", r.get("event"))
            self.assertIs(r.get("state_write"), True, r.get("event"))

    def test_p9_codex_took_the_post_tool_use_context(self):
        k = next((k for k, r in enumerate(self.recs) if r.get("event") == "PreToolUse"
                  and r["input"].get("tool_name") == "apply_patch"), None)
        self.assertIsNotNone(k, "no edit")
        self.assertTrue([r for r in self.recs[k + 1:] if r.get("event") == "PostToolUse"],
                        "no PostToolUse after the edit: the additionalContext answer may have been refused")

    def test_p10_the_catch_all_matcher_saw_every_tool_call(self):
        pre = {i.get("tool_use_id") for i in self.inputs("PreToolUse")}
        for i in self.inputs("PostToolUse"):
            self.assertIn(i.get("tool_use_id"), pre, f"{i.get('tool_name')} ran without a PreToolUse")
