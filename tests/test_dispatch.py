"""Wake dispatcher — whom to wake and how (delivery: "Waking an idle or closed session", "A resumed session is the same
session", "The wake log records reading, not launching", "Session mode", "Codex uses the same inboxes" — cmd lines).
Oracle: upstream chat-dispatch-wake, chat-dispatch-scope, chat-cli-mode (dispatcher part). A fake ``claude`` logs calls."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import unittest
from pathlib import Path
from unittest import mock

from fakes import SessionTest

from aimost import adapters, dispatch, inbox, paths
from aimost.adapters import codex as codex_adapter


class DispatchTest(SessionTest):
    def setUp(self):
        super().setUp()
        self.fake_claude()
        os.environ["AIMOST_WAKE_MIN_S"] = "0"
        os.environ["AIMOST_WAKE_NO_SCOPE"] = "1"
        paths.config_dir().mkdir(parents=True)
        self.wake_list("steward")
        self.sid = self.session("steward", sid="SID-1")
        self.box = inbox.Inbox("steward")
        self.box.put("one", sender="owner1")
        post = self.tmp / "post"
        post.write_text(f'#!/bin/sh\necho "$AIMOST_ROLE $*" >> {self.tmp}/posted\n')
        post.chmod(0o755)
        os.environ["AIMOST_POST_BIN"] = str(post)

    def wake_list(self, *lines):
        paths.wake_list().write_text("".join(x + "\n" for x in lines))

    def once(self, **env):
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            dispatch.pass_once()
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def n(self, needle):
        return self.calls().count(needle)

    def dlog(self):
        return (paths.inbox_dir() / "dispatch.log").read_text()

    def posted(self):
        try:
            return (self.tmp / "posted").read_text()
        except FileNotFoundError:
            return ""


class WakeAlert(DispatchTest):
    """A repeating identical wake failure is a defect — the owner learns about it once, not after 500 log lines."""

    def claude_fails(self, failing=True):
        exe = self.tmp / "claude" / "claude"
        body = ('#!/bin/sh\nd=$(dirname "$0")\nif [ "$1" = agents ]; then cat "$d/agents.json"; else '
                'echo "$* @$PWD" >> "$d/calls"; ')
        exe.write_text(body + ('exit 1; fi\n' if failing else 'fi\n'))

    def test_streak_alerts_the_owner_once(self):
        self.claude_fails()
        self.box.put("two", via="chan9")
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        env = dict(AIMOST_WAKE_MIN_S="0")
        for _ in range(4):
            self.once(**env)
        self.assertIn("claude -p failed", self.dlog())
        self.assertEqual(self.posted(), "", "below the threshold: log only")
        self.once(**env)
        self.assertIn("ALERT wake steward", self.dlog())
        p = self.posted()
        self.assertIn("steward", p)
        self.assertEqual(p.count("in a row"), 1)
        self.once(**env)  # the sixth failure — cooldown, no second DM
        self.assertEqual(self.posted().count("in a row"), 1)
        self.claude_fails(failing=False)  # the wake succeeds — the streak resets
        self.once(**env)
        self.claude_fails()
        self.box.put("three", via="chan9")
        for _ in range(4):
            self.once(**env)
        self.assertEqual(self.posted().count("in a row"), 1, "a fresh streak below the threshold after a reset")
        self.once(**env)
        self.assertEqual(self.posted().count("in a row"), 2, "a new full streak alerts again")


class Wake(DispatchTest):
    def test_activity_gets_the_session_list(self):
        from unittest import mock
        from aimost import activity
        agents = [{"name": "steward", "sessionId": "SID-1", "status": "waiting"}]
        self.set_agents(agents)
        with mock.patch.object(activity, "status_sync") as ss, mock.patch.object(activity, "waiting_notify") as wn:
            self.once()
        ss.assert_called_once_with(agents)
        wn.assert_called_once_with(agents)

    def test_waiting_for_permission_not_woken(self):
        os.utime(self.transcript("SID-1"), (time.time() - 3600,) * 2)
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "waiting"}])
        self.once()
        self.assertEqual(self.calls(), "")

    def test_idle_message_and_verify(self):
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.assertEqual(self.n("-p --model haiku"), 1)
        self.assertIn("named 'steward'", self.calls())
        self.assertIn("aimost dispatch → steward: 1 new in inbox — /inbox", self.calls())
        self.once(AIMOST_WAKE_VERIFY_S="0")
        self.assertIn("wake steward — NOT read within", self.dlog())
        # a message wake that never lands is held by the platform's inbound review; the log must name it
        self.assertIn("crossSessionInbound", self.dlog())
        self.box.put("two")
        self.once()
        self.box.unread(ack=True)
        self.once()
        self.assertIn("wake steward — read within", self.dlog())

    def test_idle_wake_is_provider_aware_too(self):
        # the -p messenger runs where the role's sessions live: AIMOST_WAKE_ARGS and the per-role settings reach it too
        settings = self.tmp / "settings"
        settings.write_text('#!/bin/sh\n[ "$2" = steward ] && echo \'{"env":{"X":"1"}}\'\nexit 0\n')
        settings.chmod(0o755)
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once(AIMOST_WAKE_ARGS="--settings /home/go/go.json", AIMOST_WAKE_SETTINGS=f"{settings} settings")
        c = self.calls()
        self.assertEqual(self.n("-p --settings /home/go/go.json --model haiku"), 1)
        self.assertIn('--permission-mode bypassPermissions --settings {"env":{"X":"1"}}', c)

    def test_only_new_lines_wake_and_min_interval(self):
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.clear_calls()
        self.once()
        self.assertEqual(self.calls(), "", "no new lines since the last wake")
        self.box.put("two")
        self.once(AIMOST_WAKE_MIN_S="120")
        self.assertEqual(self.calls(), "", "not more often than AIMOST_WAKE_MIN_S")
        self.once()
        self.assertEqual(self.n("-p --model"), 1)

    def test_ended_after_message_is_resumed_with_retry_window(self):
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.set_agents([])
        self.clear_calls()
        self.once()
        self.assertEqual(self.n("--resume SID-1"), 1, "closed with unread events after a message wake")
        self.clear_calls()
        self.once()
        self.assertEqual(self.n("--resume"), 0, "a repeated resume — not at once")
        self.once(AIMOST_RESUME_RETRY_S="0")
        self.assertEqual(self.n("--resume"), 1)

    def test_resume_same_name_dir_args_model_settings(self):
        proj = self.tmp / "proj"
        proj.mkdir()
        self.session("side", cwd=str(proj), sid="SID-2")
        self.wake_list("steward --model sonnet", "side")
        inbox.Inbox("side").put("one")
        settings = self.tmp / "settings"
        settings.write_text('#!/bin/sh\n[ "$2" = steward ] && echo \'{"env":{"X":"1"}}\'\nexit 0\n')
        settings.chmod(0o755)
        self.once(AIMOST_WAKE_ARGS="--dangerously-skip-permissions", AIMOST_WAKE_SETTINGS=f"{settings} settings")
        c = self.calls()
        self.assertIn('--bg --dangerously-skip-permissions -n steward --settings {"env":{"X":"1"}} --resume SID-1 '
                      "--model sonnet /inbox @", c)
        self.assertIn(f"--bg --dangerously-skip-permissions -n side --resume SID-2 /inbox @{proj}\n", c,
                      "from the session's own directory; settings silent for this role — no --settings")

    def test_bad_model_not_passed(self):
        self.wake_list("steward --model x;rm")
        self.once()
        self.assertEqual(self.n("--resume SID-1"), 1)
        self.assertNotIn("--model", self.calls())

    def test_finished_background_is_closed_not_busy(self):
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "kind": "background", "state": "blocked"}])
        self.once()
        self.assertEqual((self.n("--resume SID-1"), self.n("-p --model")), (1, 0))

    def test_busy_left_alone_unless_turn_ended_or_silent(self):
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "busy"}])
        self.once()
        self.assertEqual(self.calls(), "", "busy and the transcript fresh")
        self.append("SID-1", {"type": "assistant"}, {"type": "system", "subtype": "turn_duration"},
                    {"type": "queue-operation"})
        self.once()
        self.assertEqual(self.n("-p --model"), 1)
        self.assertIn("busy, but the turn has ended", self.dlog())
        self.box.put("two")
        self.append("SID-1", {"type": "user"})
        os.utime(self.transcript("SID-1"), (time.time() - 300,) * 2)
        self.clear_calls()
        self.once()
        self.assertEqual(self.n("-p --model"), 1)
        self.assertIn("silent for", self.dlog())

    def test_failed_message_retried_next_pass(self):
        exe = self.tmp / "claude" / "claude"
        exe.write_text('#!/bin/sh\nd=$(dirname "$0")\nif [ "$1" = agents ]; then cat "$d/agents.json"; else '
                       'echo "$* @$PWD" >> "$d/calls"; exit 1; fi\n')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.once()
        self.assertEqual(self.n("-p --model"), 2)
        self.assertIn("claude -p failed, retry on the next pass", self.dlog())

    def test_nobody_to_wake_tells_the_owner_once(self):
        self.wake_list("ghost")
        inbox.set_mode("lonely", "chat")
        inbox.Inbox("lonely").put("hi", via="it")
        self.box.unread(ack=True)
        self.once()
        self.assertRegex(self.posted(), r"^lonely --via it --channel dm --plain ✋ lonely: 1 unread .*not in the wake list.*"
                                        r"`claude -n lonely`")
        self.assertEqual(self.n("--resume"), 0)
        self.once()
        self.assertEqual(self.posted().count("\n"), 1, "the same inbox lines — not repeated")
        inbox.Inbox("ghost").put("hey", via="it")
        self.once(AIMOST_WAKE_HINT="`agent open {role}`")
        self.assertRegex(self.posted(), r"ghost .*no session with this name exists.*`agent open ghost`")

    def test_role_served_by_a_service_is_not_woken(self):
        """A role answered by a unit reads its own inbox: no wake-up, no "nobody to wake" notice to the owner."""
        (paths.config_dir()).mkdir(parents=True, exist_ok=True)
        (paths.config_dir() / "services").write_text("# roles served by a unit\nargus systemd argus-chat.service\n")
        self.wake_list()
        inbox.set_mode("argus", "chat")
        inbox.Inbox("argus").put("hi", via="it")
        self.box.unread(ack=True)
        self.once()
        self.assertEqual(self.posted(), "")
        self.assertEqual(self.n("--resume"), 0)

    def test_no_via_no_dm(self):
        self.wake_list()
        inbox.set_mode("steward", "chat")
        self.once()
        self.assertEqual(self.posted(), "")
        self.assertIn("nobody to wake — it is not in the wake list", self.dlog())


SEP = "\x1f"


class Policy(DispatchTest):
    """The dispatcher keeps policy only: whom to wake and when, around the adapters' commands (group 3)."""

    def registry(self, *tables):
        paths.wake_list().write_text("version = 1\n" + "".join("\n[[entry]]\n" + t + "\n" for t in tables))

    def codex_bin(self):
        exe = self.tmp / "codex-bin"
        exe.write_text('#!/bin/sh\necho "$AIMOST_ROLE $* @$PWD" >> %s/codex-calls\n' % self.tmp)
        exe.chmod(0o755)
        os.environ["AIMOST_CODEX_BIN"] = str(exe)
        self.addCleanup(os.environ.pop, "AIMOST_CODEX_BIN", None)
        self.work = self.tmp / "cxwork"
        self.work.mkdir(exist_ok=True)
        codex_adapter._dropped_logged = False

    def codex_entry(self, role="steward", session="sess-1", extra=""):
        self.codex_bin()
        if session:
            codex_adapter.note_session(role, session)
        return f'name = "{role}"\nadapter = "codex"\nargs = ["-C", "{self.work}"]\n{extra}'

    def codex_calls(self):
        for _ in range(100):   # a detached launch is not awaited
            if (self.tmp / "codex-calls").exists():
                break
            time.sleep(0.05)
        time.sleep(0.2)
        try:
            return (self.tmp / "codex-calls").read_text()
        except FileNotFoundError:
            return ""

    def streaks(self):
        try:
            return json.loads((paths.inbox_dir() / "wake-failures.json").read_text())
        except OSError:
            return {}

    def claude_silent(self):
        exe = self.tmp / "claude" / "claude"
        exe.write_text('#!/bin/sh\nd=$(dirname "$0")\nif [ "$1" = agents ]; then exit 1; fi\necho "$* @$PWD" >> "$d/calls"\n')

    # ── the module and the closed launch
    def test_no_closed_launch_mechanics_left_in_dispatch(self):
        src = (Path(dispatch.__file__)).read_text()
        self.assertNotIn("customTitle", src)
        for gone in ("def session_id_of", "def session_dir", "--resume"):
            self.assertNotIn(gone, src.split("# ── wake list")[1], gone)
        self.assertIn("the bridge's Claude Code support", src.split('from __future__')[0])
        self.assertNotIn("one role per line", src.split('from __future__')[0])

    def test_busy_path_still_nudges_after_the_turn_ended(self):
        # the busy-path reads stay in the dispatcher (the Wake.test_busy_left_alone… test covers the silent variant)
        self.registry('name = "steward"\nrelaunch = "off"')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "busy"}])
        self.append("SID-1", {"type": "assistant"}, {"type": "system", "subtype": "turn_duration"})
        self.once()
        self.assertEqual(self.n("-p --model haiku"), 1)

    # ── relaunch
    def test_relaunch_off_closed_launches_nothing_and_dms_nobody(self):
        self.registry('name = "steward"\nrelaunch = "off"')
        self.box.put("two", via="chan9")
        with mock.patch.object(adapters, "hint_of") as hint:
            self.once()
            self.once()
        self.assertEqual((self.n("--resume"), self.posted()), (0, ""))
        hint.assert_not_called()      # the hint is not asked of the adapter
        self.assertEqual(self.dlog().count("relaunch is off"), 1, "the leave-alone is named once an hour, not every pass")
        os.utime(paths.inbox_dir() / "steward.relaunch-log", (time.time() - 7200,) * 2)
        self.once()
        self.assertEqual(self.dlog().count("relaunch is off"), 2)
        self.assertNotIn("nobody to wake", self.dlog())

    def test_relaunch_off_still_nudges_a_live_idle_session(self):
        self.registry('name = "steward"\nrelaunch = "off"')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.assertEqual((self.n("-p --model haiku"), self.n("--resume")), (1, 0))

    def test_relaunch_warn_tells_once_per_batch_and_never_by_timer(self):
        self.registry('name = "steward"')       # absent = warn
        self.box.put("two", via="chan9")
        self.once()
        self.assertEqual(self.n("--resume"), 0)
        self.assertEqual(self.posted().count("\n"), 1)
        self.assertIn("`claude -n steward`", self.posted())
        for _ in range(3):
            self.once(AIMOST_RESUME_RETRY_S="0")
        self.assertEqual(self.posted().count("\n"), 1, "a timer never repeats the telling")
        self.assertEqual(self.n("--resume"), 0)
        self.box.put("three", via="chan9")
        self.once()
        self.assertEqual(self.posted().count("\n"), 2, "a new batch of events is told again")

    def test_relaunch_warn_does_not_resume_after_a_message_wake_ended(self):
        self.registry('name = "steward"')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.set_agents([])
        self.once(AIMOST_RESUME_RETRY_S="0")
        self.assertEqual(self.n("--resume"), 0)

    def test_relaunch_on_resumes(self):
        self.registry('name = "steward"\nrelaunch = "on"')
        self.once()
        self.assertEqual(self.n("--resume SID-1"), 1)
        self.assertEqual(self.posted(), "")

    # ── a silent live-session query
    def test_a_silent_query_leaves_only_that_harness_roles(self):
        self.claude_silent()
        out = self.tmp / "cmd.out"
        self.registry('name = "steward"\nrelaunch = "on"',
                      f'name = "boxer"\ncmd = ["touch", "{out}"]',
                      self.codex_entry("coder"))
        inbox.Inbox("boxer").put("x")
        inbox.Inbox("coder").put("x")
        self.once()          # does not abort
        self.assertTrue(out.exists(), "the cmd wake ran")
        self.assertIn("coder exec -C", self.codex_calls())
        self.assertEqual(self.calls(), "", "no Claude role resumed blind")
        self.assertIn("did not answer", self.dlog())
        self.assertNotIn("nobody to wake", self.dlog())

    def test_a_silent_query_leaves_an_unregistered_role_alone_too(self):
        self.claude_silent()
        self.wake_list()
        inbox.set_mode("steward", "chat")
        self.box.put("two", via="chan9")
        self.once()
        self.assertEqual((self.calls(), self.posted()), ("", ""))

    # ── fire-and-forget
    def test_a_fire_and_forget_role_fires_once_per_batch_not_by_the_floor(self):
        self.registry(self.codex_entry("steward"))
        self.once()
        self.assertEqual(self.codex_calls().count("resume sess-1"), 1)
        self.assertIn("steward exec -C", self.codex_calls())     # the role is handed to the resumed session's hook
        for _ in range(3):
            self.once(AIMOST_RESUME_RETRY_S="0")
        self.assertEqual(self.codex_calls().count("resume sess-1"), 1, "no re-fire by the 15-minute floor")
        self.box.put("again")
        self.once()
        self.assertEqual(self.codex_calls().count("resume sess-1"), 2)

    def test_the_resume_floor_stays_for_a_harness_that_reports_its_end(self):
        self.registry('name = "steward"\nrelaunch = "on"')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "idle"}])
        self.once()
        self.set_agents([])
        self.once()
        self.assertEqual(self.n("--resume"), 1)
        self.once()
        self.assertEqual(self.n("--resume"), 1, "a repeated resume — not at once")
        self.once(AIMOST_RESUME_RETRY_S="0")
        self.assertEqual(self.n("--resume"), 2)

    def test_a_fire_and_forget_not_read_feeds_the_streak_and_a_resume_never_does(self):
        self.registry(self.codex_entry("steward"))
        self.once()
        self.codex_calls()
        self.assertIn("steward.verify", " ".join(x.name for x in paths.inbox_dir().iterdir()))
        self.once(AIMOST_WAKE_VERIFY_S="0")
        self.assertIn("NOT read within", self.dlog())
        self.assertEqual(self.streaks()["steward" + SEP + "adapter"]["streak"], 1)
        self.box.unread(ack=True)     # a read one ends it
        self.box.put("again")
        self.once()
        self.codex_calls()
        self.box.unread(ack=True)
        self.once()
        self.assertNotIn("steward" + SEP + "adapter", self.streaks())
        # a Claude resume that never lands: logged, the streak stays out
        self.registry('name = "steward"\nrelaunch = "on"')
        self.box.put("more")
        self.once()
        self.once(AIMOST_WAKE_VERIFY_S="0")
        self.assertEqual([k for k in self.streaks() if k.endswith("adapter")], [])

    def test_a_detached_launch_is_a_transient_unit_with_the_same_memory_cap(self):
        with mock.patch.object(dispatch, "_scope_available", return_value=True), \
                mock.patch.object(dispatch.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(dispatch.wake_detached("r1", ["codex", "exec"], "/srv/x"), 0)
        argv = run.call_args[0][0]
        self.assertEqual(argv[:3], ["systemd-run", "--user", "--quiet"])
        self.assertNotIn("--scope", argv)
        self.assertIn("MemoryMax=4G", argv)
        self.assertIn("--working-directory=/srv/x", argv)
        self.assertEqual(argv[argv.index("--") + 1:], ["codex", "exec"])
        self.assertNotIn("timeout", [k for k in run.call_args[1] if run.call_args[1][k] is None])

    def test_a_detached_launch_that_cannot_start_is_a_failure_retried_next_pass(self):
        self.registry(self.codex_entry("steward"))
        with mock.patch.object(dispatch, "wake_detached", return_value=127):
            self.once()
            self.once()
        self.assertEqual(self.streaks()["steward" + SEP + "adapter"]["streak"], 2)
        self.assertIn("failed to start", self.dlog())

    # ── nobody to wake, asked of the adapter
    def test_nobody_to_wake_asks_the_adapter_and_the_owner_hint_wins(self):
        self.registry(self.codex_entry("steward", session=""))
        self.box.put("two", via="chan9")
        self.once()
        self.assertFalse((self.tmp / "codex-calls").exists())
        self.assertRegex(self.posted(), r"nobody to wake — no session with this name exists.*AIMOST_ROLE=steward")
        self.box.put("three", via="chan9")
        self.once(AIMOST_WAKE_HINT="`agent open {role}`")
        self.assertRegex(self.posted().splitlines()[1], r"`agent open steward`")
        self.assertNotIn("AIMOST_ROLE", self.posted().splitlines()[1])

    def test_a_broken_adapter_feeds_the_streak_and_the_pass_goes_on(self):
        d = self.tmp / "ad"
        d.mkdir()
        (d / "bad.py").write_text("raise RuntimeError('x')\n")
        os.environ["AIMOST_ADAPTERS_DIR"] = str(d)
        self.registry('name = "steward"\nadapter = "bad"', 'name = "side"\nrelaunch = "on"')
        self.session("side", sid="SID-2")
        inbox.Inbox("side").put("x")
        self.once()
        self.assertEqual(self.streaks()["steward" + SEP + "adapter"]["streak"], 1)
        self.assertEqual(self.n("--resume SID-2"), 1)

    def test_a_third_party_liveness_harness_is_not_launched_over_a_live_session(self):
        d = self.tmp / "ad"
        d.mkdir()
        (d / "lv.py").write_text("def live(name):\n    return LIVE[0]\nLIVE=['idle']\n"
                                 "def wake(name, **kw):\n    open(%r, 'a').write('x'); return ['true'], '/'\n"
                                 % str(self.tmp / "lv-calls"))
        os.environ["AIMOST_ADAPTERS_DIR"] = str(d)
        self.addCleanup(os.environ.pop, "AIMOST_ADAPTERS_DIR", None)
        self.registry('name = "steward"\nadapter = "lv"\nrelaunch = "on"')
        self.once()
        self.assertFalse((self.tmp / "lv-calls").exists(), "live: nothing to launch")

    def test_a_third_party_silent_query_leaves_only_its_role(self):
        d = self.tmp / "ad"
        d.mkdir()
        (d / "lv.py").write_text("def live(name):\n    return None\n"
                                 "def wake(name, **kw):\n    open(%r, 'a').write('x'); return ['true'], '/'\n"
                                 % str(self.tmp / "lv-calls"))
        os.environ["AIMOST_ADAPTERS_DIR"] = str(d)
        self.addCleanup(os.environ.pop, "AIMOST_ADAPTERS_DIR", None)
        self.registry('name = "steward"\nadapter = "lv"\nrelaunch = "on"')
        self.once()
        self.assertFalse((self.tmp / "lv-calls").exists())


class OwnCommand(DispatchTest):
    def test_cmd_line_wakes_with_env_even_live(self):
        out = self.tmp / "cmd.out"
        self.wake_list(f'steward cmd echo "$AIMOST_WAKE_ROLE $AIMOST_WAKE_COUNT $AIMOST_WAKE_PROMPT" > {out}')
        self.set_agents([{"name": "steward", "sessionId": "SID-1", "status": "busy"}])
        self.once()
        self.assertTrue(out.read_text().startswith("steward 1 aimost dispatch → steward: 1 new in the inbox"))
        self.assertIn("own command", self.dlog())
        self.assertEqual(self.calls(), "")

    def test_cmd_failure_retried(self):
        self.wake_list("steward cmd exit 3")
        self.once()
        self.once()
        self.assertEqual(self.dlog().count("own command failed (code 3)"), 2)

    def test_without_claude_only_cmd(self):
        os.environ["AIMOST_CLAUDE_BIN"] = str(self.tmp / "no-such-claude")
        out = self.tmp / "cmd.out"
        self.wake_list(f"steward cmd touch {out}")
        self.once()
        self.assertTrue(out.exists())


class CliMode(DispatchTest):
    def test_cli_never_woken_logged_hourly(self):
        sid = self.session("hand")
        inbox.Inbox("hand").put("task")
        self.set_agents([{"name": "hand", "sessionId": sid, "status": "idle", "kind": "interactive"}])
        self.box.unread(ack=True)
        self.once()
        self.once()
        self.assertEqual(self.n("-p --model"), 0)
        self.assertEqual(self.dlog().count("hand: cli, 1 in the inbox"), 1)

    def test_cli_label_beats_wake_list(self):
        inbox.set_mode("steward", "cli")
        self.once()
        self.assertEqual(self.n("--resume"), 0)
        inbox.set_mode("steward", "chat")
        self.once()
        self.assertEqual(self.n("--resume SID-1"), 1)

    def test_live_background_or_role_without_label_becomes_chat(self):
        self.box.unread(ack=True)
        g = self.session("ghost")
        inbox.Inbox("ghost").put("job")
        self.set_agents([{"name": "ghost", "sessionId": g, "status": "idle", "kind": "background"}])
        self.once()
        self.assertEqual(self.n("named 'ghost'"), 1)
        r = self.session("idler")
        self.append(r, {"type": "agent-setting", "agentSetting": "devops", "sessionId": r})
        inbox.Inbox("idler").put("job")
        self.set_agents([{"name": "idler", "sessionId": r, "status": "idle", "kind": "interactive"}])
        # a transcript is never read whole: they grow to hundreds of MB, the service has a memory cap
        real = Path.read_text
        def guard(path, *a, **kw):
            if str(path).endswith(".jsonl") and "projects" in str(path):
                raise AssertionError(f"a transcript read whole: {path}")
            return real(path, *a, **kw)
        with mock.patch.object(Path, "read_text", guard):
            self.once()
        self.assertEqual(self.n("named 'idler'"), 1)
        self.assertEqual(inbox.mode_of("idler")[0], "chat")


class Scope(DispatchTest):
    @unittest.skipUnless(shutil.which("systemd-run") and subprocess.run(
        ["systemctl", "--user", "show-environment"], capture_output=True).returncode == 0, "no user systemd")
    def test_wakes_run_in_their_own_scope(self):
        os.environ.pop("AIMOST_WAKE_NO_SCOPE")
        dispatch._scope_ok = None
        self.addCleanup(setattr, dispatch, "_scope_ok", None)
        exe = self.tmp / "claude" / "claude"
        exe.write_text('#!/bin/sh\nd=$(dirname "$0")\nif [ "$1" = agents ]; then cat "$d/agents.json"; '
                       'else cat /proc/self/cgroup >> "$d/calls"; fi\n')
        self.once()
        self.assertIn("aimost-wake-steward-", self.calls())


class Cli(DispatchTest):
    def test_usage(self):
        self.assertEqual(self.aimost("dispatch").returncode, 2)
        self.assertEqual(self.aimost("dispatch", "once").returncode, 0)


if __name__ == "__main__":
    unittest.main()
