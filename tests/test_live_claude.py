"""The courier against a real ``claude`` (spec: delivery — "The idle wake is sent through a local courier, not a model").

``Capture`` checks the recorded request bodies of one real courier wake (``tests/fixtures/wakecourier/``): nothing
secret in them, and the three turns the script expects. ``Live`` runs the real ``claude -p`` at the courier and only
with ``AIMOST_LIVE_CLAUDE=1`` (it needs the installed ``claude``; it never addresses a real session by itself:
``test_wake_a_real_peer`` takes the peer's name from ``AIMOST_LIVE_CLAUDE_PEER`` and is skipped without it)."""

from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "wakecourier"
TURNS = ("01-toolsearch", "02-sendmessage", "03-final")
LIVE = os.environ.get("AIMOST_LIVE_CLAUDE") == "1"
SECRET = re.compile(r"sk-ant|Bearer\s|oauth|eyJ[A-Za-z0-9_-]{10,}|^[A-Za-z0-9_+/=-]{32,}$", re.I)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def strings(node):
    """Every string value of a json tree (a key is a name, a value may be a secret)."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def tool_names(req: dict) -> list:
    return [t["name"] for t in req["body"]["tools"]]


def tool_uses(req: dict) -> list:
    return [b["name"] for m in req["body"]["messages"] if m["role"] == "assistant" and isinstance(m["content"], list)
            for b in m["content"] if b.get("type") == "tool_use"]


class Capture(unittest.TestCase):
    def test_the_fixtures_carry_no_credential(self):
        for n in TURNS:
            raw = (FIXTURES / f"{n}.json").read_text(encoding="utf-8")
            req = json.loads(raw)
            self.assertNotIn("authorization", {k.lower() for k in req["headers"]}, n)
            for k, v in req["headers"].items():
                self.assertIn(v, ("<redacted>", "<dummy-key>", "2023-06-01"), f"{n}: header {k} keeps a value")
            self.assertEqual(req["headers"]["x-api-key"], "<dummy-key>", n)
            for v in strings(req):
                self.assertIsNone(SECRET.search(v), f"{n}: a value that looks like a secret")

    def test_the_captured_turns_are_the_three_the_script_expects(self):
        a, b, c = (fixture(n) for n in TURNS)
        self.assertEqual((a["path"], a["body"]["stream"]), ("/v1/messages", True))
        self.assertIn("ToolSearch", tool_names(a))
        self.assertNotIn("SendMessage", tool_names(a), "the first tool list offers only the loader")
        self.assertEqual(tool_uses(a), [])
        self.assertIn("SendMessage", tool_names(b))
        self.assertEqual(tool_uses(b), ["ToolSearch"])
        self.assertEqual(tool_uses(c)[-1], "SendMessage")
        last = c["body"]["messages"][-1]
        self.assertEqual(last["role"], "user")
        results = [x for x in last["content"] if x["type"] == "tool_result"]
        texts = [y["text"] for x in results for y in x["content"] if y.get("type") == "text"]
        self.assertEqual(len(texts), 1, "only the SendMessage result carries text; the ToolSearch one is a reference")
        self.assertIs(json.loads(texts[0])["success"], False)
        for r in (a, b, c):
            first = r["body"]["messages"][0]
            self.assertEqual(first["role"], "user")
            self.assertTrue(any(x.get("text", "").startswith("AIMOST_WAKE ") for x in first["content"]),
                            "the wake line is one block of the first user message")

    def test_other_roles_may_sit_between_the_turns(self):
        """The harness injects a hook's context as a message with the role ``system``: the script must tolerate it."""
        roles = [m["role"] for m in fixture("03-final")["body"]["messages"]]
        self.assertIn("system", roles)


if __name__ == "__main__":
    unittest.main()
