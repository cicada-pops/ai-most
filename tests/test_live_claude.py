"""The courier against a real ``claude`` (spec: delivery — "The idle wake is sent through a local courier, not a model").

``Capture`` checks the recorded request bodies of one real courier wake (``tests/fixtures/wakecourier/``): nothing
secret in them, and the three turns the script expects. ``Live`` runs the real ``claude -p`` at the courier and only
with ``AIMOST_LIVE_CLAUDE=1`` (it needs the installed ``claude``; it never addresses a real session by itself:
``test_wake_a_real_peer`` takes the peer's name from ``AIMOST_LIVE_CLAUDE_PEER`` and is skipped without it)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = str(Path(__file__).resolve().parent.parent / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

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


def facts(body: dict) -> tuple:
    """What a turn's request means to the script: the loader offered, the tool offered, the tools used so far."""
    names = [t["name"] for t in body["tools"]]
    return ("ToolSearch" in names, "SendMessage" in names, tuple(tool_uses({"body": body})))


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


@unittest.skipUnless(LIVE, "set AIMOST_LIVE_CLAUDE=1 to run the real claude at the courier")
class Live(unittest.TestCase):
    """The real ``claude -p`` at the courier. It never addresses a real session by itself."""

    def setUp(self):
        from aimost import wakecourier
        self.wc = wakecourier
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._old = os.environ.get("AIMOST_STATE_DIR")
        os.environ["AIMOST_STATE_DIR"] = str(Path(self._tmp.name) / "state")
        self.addCleanup(self._restore)
        self.seen = []
        wakecourier.observer = lambda body, turn: self.seen.append((body, turn))
        self.addCleanup(wakecourier.stop)
        self.addCleanup(setattr, wakecourier, "observer", None)
        wakecourier.start()

    def _restore(self):
        if self._old is None:
            os.environ.pop("AIMOST_STATE_DIR", None)
        else:
            os.environ["AIMOST_STATE_DIR"] = self._old

    def wake(self, to: str) -> str:
        """Run the real harness at the courier as the dispatcher does; the verdict the courier reached."""
        wid = self.wc.new_wake_id()
        cwd = Path(self._tmp.name) / "wake"
        cwd.mkdir(exist_ok=True)
        argv = self.wc.launch_argv(os.environ.get("AIMOST_CLAUDE_BIN") or "claude", wid, to,
                                   f"aimost dispatch → {to}: 1 new in inbox — /inbox")
        subprocess.run(argv, cwd=str(cwd), env=self.wc.launch_env(os.environ), stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        v = self.wc.take(wid)
        self.assertIsNotNone(v, "the harness never reached the courier or never ended its turn")
        self.assertEqual(self.wc.stats()["refused_key"], 0, "the courier saw a credential other than its dummy key")
        return v[0]

    def test_a_missing_target(self):
        self.assertEqual(self.wake("no-such-session-aimost-live"), "target")

    def test_the_harness_still_gives_the_recorded_turns(self):
        """The recorded answer is one the harness gives today: the same three requests, in the same order."""
        self.wake("no-such-session-aimost-live")
        want = [facts(fixture(n)["body"]) for n in TURNS]
        got = [facts(b) for b, t in self.seen if t.verdict is not None or t.tool is not None]
        self.assertEqual(got, want)
        self.assertEqual([t.tool or t.verdict for _, t in self.seen],
                         ["ToolSearch", "SendMessage", "target"])

    @unittest.skipUnless(os.environ.get("AIMOST_LIVE_CLAUDE_PEER"),
                         "set AIMOST_LIVE_CLAUDE_PEER=<a live idle session> to deliver one real wake to it")
    def test_wake_a_real_peer(self):
        self.assertEqual(self.wake(os.environ["AIMOST_LIVE_CLAUDE_PEER"]), "ok")


if __name__ == "__main__":
    unittest.main()
