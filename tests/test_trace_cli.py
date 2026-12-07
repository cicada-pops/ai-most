"""``aimost trace`` (status spec): the story of one message, the view of one role, the one-line why."""

from __future__ import annotations

import io
import json
import os
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta

from helpers import IsolatedTest

from aimost import cli_trace, paths, trace

POST = "7ge1w4xk9fnqijc8mzd5ro3tya"
BODY = "TOP-SECRET-BODY please look at the nightly build"


def when(seconds_ago: float) -> str:
    return (datetime.now().astimezone() - timedelta(seconds=seconds_ago)).isoformat(timespec="seconds")


class World(IsolatedTest):
    """Files written by hand: the tests must not go through the writers they check."""

    def setUp(self):
        super().setUp()
        self.t0 = int(time.time()) - 7200

    # the log
    def rec(self, code, ago=600, **kw):
        d = paths.trace_dir()
        d.mkdir(parents=True, exist_ok=True)
        r = {"v": 1, "at": when(ago), "src": kw.pop("src", "link"), "code": code}
        r.update(kw)
        with open(d / "decisions.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # the inbox
    def event(self, role, **kw):
        d = paths.inbox_dir()
        d.mkdir(parents=True, exist_ok=True)
        e = {"at": when(kw.pop("ago", 600)), "from": "bob", "kind": "message", "text": BODY, "role": "person",
             "via": "work", "channel": "planning"}
        e.update(kw)
        with open(d / f"{role}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")

    def cursor(self, role, n):
        paths.inbox_dir().mkdir(parents=True, exist_ok=True)
        (paths.inbox_dir() / f"{role}.cursor").write_text(f"{n}\n")

    def mode(self, role, value, epoch=None):
        paths.inbox_dir().mkdir(parents=True, exist_ok=True)
        (paths.inbox_dir() / f"{role}.mode").write_text(f"{value} {epoch or self.t0}\n")

    def label_text(self):
        return "label since " + datetime.fromtimestamp(self.t0).strftime("%d.%m %H:%M")

    def run_trace(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli_trace.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def cli_story(self):
        """The case the command was written for: a post to a role labelled cli, never woken."""
        self.mode("alice", "cli")
        self.event("alice", post=POST, thread=POST, ago=600)
        self.rec("routed", 600, role="alice", conn="work", post=POST, thread=POST, channel="planning", **{"from": "bob"},
                 sender="person", why="rule mention matched for alice", preview="alice, can you look at the nightly build",
                 data={"rule": "mention"})
        self.rec("event-written", 600, src="inbox", role="alice", conn="work", post=POST, thread=POST, line=1,
                 channel="planning", **{"from": "bob"}, sender="person")
        self.rec("wake-skipped", 595, src="dispatch", role="alice", lines=[1, 1], why="the role's mode is cli",
                 data={"reason": "mode-cli", "source": self.label_text()})


class Story(World):
    def test_cli_role_one_line_why(self):
        self.cli_story()
        code, out, _ = self.run_trace(POST)
        self.assertEqual(code, 0)
        for word in ("routed", "event-written", "wake-skipped", "mode-cli", "line 1", "mention"):
            self.assertIn(word, out)
        last = out.strip().splitlines()[-1]
        self.assertTrue(last.startswith("=> not woken:"), last)
        self.assertIn("alice's mode is cli", last)
        self.assertIn(self.label_text(), last, "where the mode comes from")
        self.assertIn("events wait for /inbox", last)
        self.assertIn("(no change)", out, "the trace's own note, not a record")
        self.assertIn("still unread: 1 event", out)
        self.assertIn("aimost inbox mode alice chat", last, "the command that changes it")
        self.assertNotIn("TOP-SECRET-BODY", out, "no message body")
        self.assertIn("alice, can you look at the nightly build", out, "the recorded preview")

    def test_the_command_is_registered(self):
        self.cli_story()
        r = self.aimost("trace", POST)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("=> not woken:", r.stdout)
        self.assertEqual(self.aimost("trace").returncode, 2)

    def test_a_default_mode_is_explained(self):
        self.event("alice", post=POST, thread=POST)
        self.rec("routed", role="alice", post=POST, thread=POST, data={"rule": "mention"})
        self.rec("event-written", src="inbox", role="alice", post=POST, thread=POST, line=1)
        self.rec("wake-skipped", src="dispatch", role="alice", lines=[1, 1], data={"reason": "mode-cli", "source": "default"})
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertIn("default: no wake-list line, no own bot", last)

    def test_not_delivered_names_the_code(self):
        self.rec("not-routed", role="alice", post=POST, thread=POST, channel="random", data={"rule": "muted"},
                 why="the thread is muted by alice")
        code, out, _ = self.run_trace(POST)
        last = out.strip().splitlines()[-1]
        self.assertEqual(code, 0)
        self.assertTrue(last.startswith("=> not delivered: muted"), last)
        self.assertNotIn("wake", out.lower())

    def test_every_not_routed_code_is_named(self):
        for rule in ("no-rule", "muted", "edge-paused", "loop-guard", "unknown-addressee", "command-not-from-edge",
                     "press-not-attested"):
            self.rec("not-routed", role="alice", post=rule.ljust(26, "x"), data={"rule": rule})
            last = self.run_trace(rule.ljust(26, "x"))[1].strip().splitlines()[-1]
            self.assertIn(f"not delivered: {rule}", last)

    def test_read_without_a_record(self):
        self.event("alice", post=POST, thread=POST)
        self.cursor("alice", 1)
        code, out, _ = self.run_trace(POST)
        self.assertEqual(code, 0)
        self.assertTrue(out.strip().splitlines()[-1].endswith("read (the cursor is past it, no record)"), out)
        self.assertNotIn("TOP-SECRET-BODY", out)

    def test_read_with_a_record(self):
        self.cli_story()
        self.cursor("alice", 1)
        self.rec("read", 100, src="inbox", role="alice", lines=[1, 1], data={"reader": "cli"})
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertTrue(last.startswith("=> delivered and read"), last)
        self.assertIn("cli", last)

    def test_read_by_the_cursor_after_an_event_record(self):
        self.cli_story()
        self.cursor("alice", 1)
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertTrue(last.startswith("=> read (from the cursor)"), last)

    def test_held_until_the_hours_open(self):
        self.event("alice", post=POST, thread=POST, held=True)
        self.rec("held", role="alice", post=POST, why="outside the working hours (HOURS mon-fri 10-19)")
        self.rec("routed", role="alice", post=POST, data={"rule": "mention"})
        self.rec("event-written", src="inbox", role="alice", post=POST, line=1, data={"held": True})
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertTrue(last.startswith("=> held until the hours open"), last)

    def test_woken_not_read(self):
        self.mode("alice", "chat")
        self.event("alice", post=POST, thread=POST)
        self.rec("routed", 900, role="alice", post=POST, data={"rule": "mention"})
        self.rec("event-written", 900, src="inbox", role="alice", post=POST, line=1)
        self.rec("wake-sent", 880, src="dispatch", role="alice", lines=[1, 1], data={"kind": "message", "adapter": "claude",
                                                                                       "result": "ok"})
        self.rec("wake-verdict", 570, src="dispatch", role="alice", data={"result": "not-read", "seconds": 300, "kind": "message"})
        out = self.run_trace(POST)[1]
        last = out.strip().splitlines()[-1]
        self.assertRegex(last, r"^=> woken at (\d\d\.\d\d )?\d\d:\d\d, not read")
        self.assertIn("wake-verdict", out)

    def test_woken_waiting_for_the_check(self):
        self.mode("alice", "chat")
        self.event("alice", post=POST, thread=POST)
        self.rec("event-written", 60, src="inbox", role="alice", post=POST, line=1)
        self.rec("wake-sent", 50, src="dispatch", role="alice", lines=[1, 1], data={"kind": "resume", "adapter": "claude",
                                                                                      "result": "ok"})
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertRegex(last, r"^=> woken at (\d\d\.\d\d )?\d\d:\d\d, waiting for the check")

    def test_a_fresh_event_waits_for_the_dispatcher(self):
        self.mode("alice", "chat")
        self.event("alice", post=POST, thread=POST, ago=1)
        self.rec("routed", 1, role="alice", post=POST, data={"rule": "dm"})
        self.rec("event-written", 1, src="inbox", role="alice", post=POST, line=1)
        last = self.run_trace(POST)[1].strip().splitlines()[-1]
        self.assertEqual(last, "=> waiting for the next dispatcher pass")

    def test_each_skip_reason_is_in_words(self):
        for reason in ("busy", "waiting", "served", "relaunch-off", "relaunch-warn", "nobody", "adapter-error", "silent",
                       "unknown-fields"):
            post = reason.ljust(26, "z")[:26]
            self.event("bob", post=post, thread=post)
            self.rec("event-written", src="inbox", role="bob", post=post, line=int(self.count("bob")))
            self.rec("wake-skipped", src="dispatch", role="bob", lines=[self.count("bob")] * 2, data={"reason": reason})
            last = self.run_trace(post)[1].strip().splitlines()[-1]
            self.assertTrue(last.startswith("=> not woken:"), last)
            self.assertNotIn(reason + "}", last)
            self.assertGreater(len(last), 30, last)

    def count(self, role):
        return len((paths.inbox_dir() / f"{role}.jsonl").read_text().splitlines())

    def test_a_story_across_two_roles(self):
        self.mode("alice", "cli")
        self.mode("bob", "chat")
        for r in ("alice", "bob"):
            self.event(r, post=POST, thread=POST)
            self.rec("routed", role=r, post=POST, thread=POST, data={"rule": "mention"})
            self.rec("event-written", src="inbox", role=r, post=POST, thread=POST, line=1)
        self.cursor("bob", 1)
        self.rec("read", 100, src="inbox", role="bob", lines=[1, 1], data={"reader": "hook"})
        self.rec("wake-skipped", 500, src="dispatch", role="alice", lines=[1, 1], data={"reason": "mode-cli", "source": "default"})
        code, out, _ = self.run_trace(POST)
        closings = [l for l in out.splitlines() if l.startswith("=>")]
        self.assertEqual(code, 0)
        self.assertEqual(len(closings), 2)
        self.assertTrue(any("alice" in c and "not woken" in c for c in closings), closings)
        self.assertTrue(any("bob" in c and "read" in c for c in closings), closings)

    def test_a_thread_id_gathers_its_posts(self):
        T = "t" * 26
        for i, pid in enumerate(("1" * 26, "2" * 26)):
            self.rec("routed", role="alice", post=pid, thread=T, data={"rule": "thread"})
        out = self.run_trace(T)[1]
        self.assertIn("thread " + T, out)
        self.assertEqual(out.count("routed"), 2)

    def test_the_present_state_comes_with_the_story(self):
        self.cli_story()
        out = self.run_trace(POST)[1]
        now = [l for l in out.splitlines() if l.startswith("now:")]
        self.assertEqual(len(now), 1)
        self.assertIn("alice has 1 unread event", now[0])
        self.assertIn("mode cli", now[0])
        self.assertIn("last wake none", now[0])

    def test_a_stored_unredacted_preview_is_cleaned_on_display(self):
        self.rec("routed", role="alice", post=POST, preview="write to bob@example.com token=abc12345", data={"rule": "dm"})
        out = self.run_trace(POST)[1]
        self.assertNotIn("bob@example.com", out)
        self.assertNotIn("abc12345", out)
        self.assertIn("<email>", out)

    def test_json_is_the_records_unchanged(self):
        self.cli_story()
        code, out, _ = self.run_trace(POST, "--json")
        recs = [json.loads(l) for l in out.splitlines()]
        self.assertEqual(code, 0)
        self.assertEqual([r["code"] for r in recs].count("routed"), 1)
        self.assertEqual({r["code"] for r in recs}, {"routed", "event-written", "wake-skipped"})
        self.assertEqual(recs[0], trace.read_all()[0])

    def test_nothing_is_written_and_no_inbox_is_created(self):
        self.rec("routed", role="alice", post=POST, data={"rule": "dm"})
        before = sorted(str(p.relative_to(self.tmp)) for p in self.tmp.rglob("*"))
        stat = (paths.trace_dir() / "decisions.jsonl").stat()
        self.run_trace(POST)
        self.run_trace("alice")
        self.run_trace("nobody")
        after = sorted(str(p.relative_to(self.tmp)) for p in self.tmp.rglob("*"))
        self.assertEqual(before, after)
        self.assertEqual((paths.trace_dir() / "decisions.jsonl").stat().st_mtime_ns, stat.st_mtime_ns)
        self.assertFalse(paths.inbox_dir().exists())


class RoleView(World):
    def test_state_first_then_the_decisions_of_the_period(self):
        self.cli_story()
        self.rec("routed", 3 * 3600, role="alice", post="o" * 26, data={"rule": "dm"})       # outside --since 2h
        self.rec("routed", 300, role="carol", post="c" * 26, data={"rule": "dm"})           # another role
        code, out, _ = self.run_trace("alice", "--since", "2h")
        lines = out.splitlines()
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("alice  mode cli (" + self.label_text() + ")"), lines[0])
        self.assertIn("unread 1", lines[0])
        self.assertIn("last wake none", lines[0])
        self.assertIn("last event", lines[0])
        body = "\n".join(lines[1:])
        self.assertIn("wake-skipped", body)
        self.assertNotIn("o" * 26, body)
        self.assertNotIn("c" * 6 + "…", body)
        self.assertTrue(lines[-1].startswith("=> not woken since"), lines[-1])
        self.assertLess(body.index("routed"), body.index("event-written"), "within one second routed comes first")

    def test_a_role_with_unread_events_shows_the_count_even_without_records(self):
        self.event("alice", post=POST)
        self.event("alice", post="b" * 26)
        self.rec("routed", 10, role="alice", post=POST, data={"rule": "dm"})
        first = self.run_trace("alice")[1].splitlines()[0]
        self.assertIn("unread 2", first)

    def test_a_wake_is_in_the_state_line(self):
        self.mode("alice", "chat")
        self.event("alice", post=POST)
        self.rec("wake-sent", 120, src="dispatch", role="alice", lines=[1, 1], data={"kind": "message", "adapter": "claude",
                                                                                      "result": "ok"})
        first = self.run_trace("alice")[1].splitlines()[0]
        self.assertRegex(first, r"last wake \d\d:\d\d")

    def test_default_period_is_a_day_and_limit_keeps_the_newest(self):
        self.mode("alice", "chat")
        self.rec("routed", 30 * 3600, role="alice", post="o" * 26, data={"rule": "dm"})
        for i in range(5):
            self.rec("routed", 100 - i, role="alice", post=f"{i}" * 26, data={"rule": "dm"})
        out = self.run_trace("alice")[1]
        self.assertNotIn("oooooo", out)
        out = self.run_trace("alice", "--limit", "2")[1]
        rows = [l for l in out.splitlines() if "routed" in l]
        self.assertEqual(len(rows), 2)
        self.assertIn("444444", rows[-1])

    def test_the_role_of_a_thread_route_counts(self):
        self.rec("routed", 60, role="deployer", post=POST, data={"rule": "mention", "to": "alice"})
        code, out, _ = self.run_trace("alice")
        self.assertEqual(code, 0)
        self.assertIn("routed", out)


class Resolution(World):
    def test_both_a_role_and_an_id_is_refused_until_told(self):
        name = "a" * 26
        self.event(name, post="x" * 26)
        self.rec("routed", role="alice", post=name, data={"rule": "dm"})
        code, out, err = self.run_trace(name)
        self.assertEqual(code, 2)
        self.assertIn("--as role|id", out + err)
        self.assertEqual(self.run_trace(name, "--as", "id")[0], 0)
        self.assertIn("unread", self.run_trace(name, "--as", "role")[1])

    def test_an_id_is_found_without_a_role_file(self):
        self.rec("routed", role="alice", post=POST, data={"rule": "dm"})
        self.assertEqual(self.run_trace(POST)[0], 0)

    def test_usage_errors_are_2(self):
        self.assertEqual(self.run_trace("alice", "--since", "yesterday-ish")[0], 2)
        self.assertEqual(self.run_trace("bad/name")[0], 2)
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                cli_trace.main([])
        self.assertEqual(cm.exception.code, 2)


class Since(unittest.TestCase):
    def test_forms(self):
        from aimost import trace_story
        now = datetime(2026, 12, 3, 15, 30, 0).timestamp()
        self.assertEqual(trace_story.parse_since("90m", now), now - 5400)
        self.assertEqual(trace_story.parse_since("6h", now), now - 6 * 3600)
        self.assertEqual(trace_story.parse_since("2d", now), now - 2 * 86400)
        self.assertEqual(trace_story.parse_since("09:05", now), datetime(2026, 12, 3, 9, 5).timestamp())
        self.assertEqual(trace_story.parse_since("2026-12-01", now), datetime(2026, 12, 1).timestamp())
        for bad in ("", "5", "h", "25:00", "2026-13-01", "5w"):
            with self.assertRaises(ValueError, msg=bad):
                trace_story.parse_since(bad, now)


class NothingFound(World):
    def test_an_id_the_log_does_not_know(self):
        self.rec("routed", role="alice", post=POST, data={"rule": "dm"})
        code, out, _ = self.run_trace("z" * 26)
        self.assertEqual(code, 1)
        self.assertIn("no record names this id", out)

    def test_an_empty_log(self):
        code, out, _ = self.run_trace("z" * 26)
        self.assertEqual(code, 1)
        self.assertIn("the log is empty", out)

    def test_a_role_with_nothing_in_the_period(self):
        self.rec("routed", 30 * 3600, role="alice", post=POST, data={"rule": "dm"})
        code, out, _ = self.run_trace("alice")
        self.assertEqual(code, 1)
        self.assertIn("no record in the last 24 h", out)

    def test_the_log_is_off(self):
        os.environ["AIMOST_TRACE"] = "0"
        code, out, _ = self.run_trace("alice")
        self.assertEqual(code, 1)
        self.assertIn("the log is off", out)

    def test_found_only_by_the_cursor_is_still_found(self):
        self.event("alice", post=POST)
        self.cursor("alice", 1)
        self.assertEqual(self.run_trace(POST)[0], 0)

    def test_the_conn_filter(self):
        self.rec("routed", role="alice", conn="work", post=POST, data={"rule": "dm"})
        self.rec("routed", role="alice", conn="home", post=POST, data={"rule": "dm"})
        code, out, _ = self.run_trace(POST, "--conn", "home", "--json")
        self.assertEqual([json.loads(l)["conn"] for l in out.splitlines()], ["home"])
        self.assertEqual(self.run_trace(POST, "--conn", "other")[0], 1)


if __name__ == "__main__":
    unittest.main()
