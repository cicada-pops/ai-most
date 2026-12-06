"""The first-run chain (first-run-bootstrap spec): --check names every gap with the command that fixes it, and
--fix rewrites a lagging unit and completes wake.list — without ever writing the person's Claude Code settings."""

from __future__ import annotations

import json
import os
import unittest

from helpers import IsolatedTest

from aimost import firstrun, install, wake_registry

PLUGIN = "ai-most@ai-most"
STALE = "0.9.8"
CACHED = "0.9.9"


class FirstRun(IsolatedTest):
    def setUp(self):
        super().setUp()
        cfg = self.tmp / "config"
        (cfg / "connections").mkdir(parents=True)
        (cfg / "connections" / "w.env").write_text(f"URL=http://127.0.0.1:1\nTEAM=t\nOWNER=o\nSESSIONS=review\n")
        bots = cfg / "bots" / "w"
        bots.mkdir(parents=True)
        (bots / "review").write_text("tok")
        home = self.tmp / "claude"
        cached = home / "plugins" / "cache" / "ai-most" / "ai-most" / CACHED
        (cached / "src" / "aimost").mkdir(parents=True)
        (cached / "src" / "aimost" / "__init__.py").write_text(f'__version__ = "{CACHED}"\n')
        stale = home / "plugins" / "cache" / "ai-most" / "ai-most" / STALE
        (stale / "src" / "aimost").mkdir(parents=True)
        (stale / "src" / "aimost" / "__init__.py").write_text(f'__version__ = "{STALE}"\n')
        (home / "plugins" / "installed_plugins.json").write_text(
            json.dumps({"plugins": {PLUGIN: [{"installPath": str(cached)}]}}))
        self.settings = home / "settings.json"
        self.settings.write_text(json.dumps({"enabledPlugins": {PLUGIN: True}, "crossSessionInbound": "accept"}))
        self.units = self.tmp / "units"
        self.units.mkdir()
        for k, v in (("AIMOST_CLAUDE_HOME", str(home)), ("AIMOST_CLAUDE_SETTINGS", str(self.settings)),
                     ("AIMOST_UNIT_DIR", str(self.units)), ("AIMOST_SYSTEMCTL", "/bin/true"),
                     ("AIMOST_WAKE_LIST", str(self.tmp / "wake.list")),
                     ("AIMOST_SERVICE_MANAGER", "systemd")):
            os.environ[k] = v
        self.cached, self.stale = cached, stale

    def lines(self):
        out = []
        bad = firstrun.check(out=out.append)
        return bad, out

    def test_clean_machine_passes(self):
        for u in install.CORE_UNITS:
            (self.units / u).write_text(install.render(
                (install.DATA / "systemd" / u).read_text(),
                dict(install.values(), PYTHONPATH=str(self.cached / "src"))))
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)

    def test_units_lag_behind_the_plugin(self):
        for u in install.CORE_UNITS:
            (self.units / u).write_text(f"Environment=PYTHONPATH={self.stale / 'src'}\n")
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1)
        self.assertTrue(any(STALE in line and "aimost setup --fix" in line for line in out), out)
        firstrun.fix(out=lambda s: None)
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)

    def test_bare_install_names_the_plugin_command(self):
        (self.tmp / "wake.list").write_text("review\n")
        (self.tmp / "claude" / "plugins" / "installed_plugins.json").write_text('{"plugins": {}}')
        bad, out = self.lines()
        self.assertEqual(bad, 1)
        self.assertTrue(any("/plugin install" in line for line in out), out)

    def test_disabled_or_stale_plugin_named(self):
        self.settings.write_text(json.dumps({"enabledPlugins": {}, "crossSessionInbound": "accept"}))
        bad, out = self.lines()
        self.assertEqual(bad, 1)
        self.assertTrue(any("not enabled" in line for line in out), out)
        self.settings.write_text(json.dumps({"enabledPlugins": {PLUGIN: True}, "crossSessionInbound": "accept"}))
        reg = self.tmp / "claude" / "plugins" / "installed_plugins.json"
        reg.write_text(json.dumps({"plugins": {PLUGIN: [{"installPath": str(self.stale)}]}}))
        (self.tmp / "claude" / "plugins" / "cache" / "ai-most" / "ai-most" / "0.9.10").mkdir()
        bad, out = self.lines()
        self.assertTrue(any("/plugin update" in line for line in out), out)

    def clean_machine(self):
        for u in install.CORE_UNITS:
            (self.units / u).write_text(install.render(
                (install.DATA / "systemd" / u).read_text(),
                dict(install.values(), PYTHONPATH=str(self.cached / "src"))))
        (self.tmp / "wake.list").write_text("review\n")

    def test_Ambiguous_role_with_two_live_sessions_is_a_failure_naming_them(self):
        self.clean_machine()
        self.shadow_claude("def sessions():\n    return [\n"
                           "        {'name': 'review', 'status': 'idle', 'session_id': 'SID-A', 'background': False},\n"
                           "        {'name': 'review', 'status': 'idle', 'session_id': 'SID-B', 'background': True},\n"
                           "        {'name': 'other', 'status': 'idle', 'session_id': 'SID-C'}]\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1, out)
        line, = [x for x in out if "✗" in x]
        self.assertIn("review", line)
        self.assertIn("SID-A", line)
        self.assertIn("SID-B", line)
        self.assertNotIn("SID-C", line)

    def test_Ambiguous_check_is_quiet_with_one_session_or_no_sessions_list(self):
        self.clean_machine()
        self.shadow_claude("def sessions():\n    return [{'name': 'review', 'status': 'idle', 'session_id': 'SID-A'}]\n")
        self.assertEqual(self.lines()[0], 0)
        self.shadow_claude("def live(name):\n    return 'none'\n")
        self.assertEqual(self.lines()[0], 0)

    def test_inbound_gate_is_named_never_written(self):
        self.settings.write_text(json.dumps({"enabledPlugins": {PLUGIN: True}}))
        before = self.settings.read_bytes()
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1)
        self.assertTrue(any("crossSessionInbound" in line and str(self.settings) in line for line in out), out)
        firstrun.fix(out=lambda s: None)
        self.assertEqual(self.settings.read_bytes(), before, "fix never writes Claude Code settings")

    def test_fix_adds_wake_lines_and_prints_the_residue(self):
        printed = []
        firstrun.fix(out=printed.append)
        self.assertEqual(sorted(wake_registry.load(self.tmp / "wake.list").entries), ["review"])
        residue = "\n".join(printed)
        for frag in ("aimost bot add", "/bot-token", "aimost commands register", "crossSessionInbound"):
            self.assertIn(frag, residue, "the residue names the manual step as a command")
        self.assertEqual(sorted(p.name for p in (self.tmp / "config" / "bots" / "w").iterdir()), ["review"],
                         "fix touched no token and no connection file")

    def test_role_without_admission_named(self):
        (self.tmp / "config" / "connections" / "w.env").write_text("URL=http://127.0.0.1:1\nTEAM=t\nOWNER=o\n")
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1)
        self.assertTrue(any("aimost bot add review --admit --via w" in line for line in out), out)


    def test_admin_bot_is_not_a_role(self):
        """The admin relay's bot posts requests for people to press; it is no session: not asked into SESSIONS, not
        into wake.list, and --fix does not add it."""
        for u in install.CORE_UNITS:
            (self.units / u).write_text(install.render(
                (install.DATA / "systemd" / u).read_text(),
                dict(install.values(), PYTHONPATH=str(self.cached / "src"))))
        (self.tmp / "config" / "bots" / "w" / "admin").write_text("tok")
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)
        self.assertFalse(any("admin" in line for line in out), out)
        firstrun.fix(out=lambda s: None)
        self.assertEqual(sorted(wake_registry.load(self.tmp / "wake.list").entries), ["review"])

    def test_admin_bot_named_by_the_connection(self):
        """ADMIN_BOT names another bot as the admin relay's; that one is skipped, a bot called admin is a role then."""
        for u in install.CORE_UNITS:
            (self.units / u).write_text(install.render(
                (install.DATA / "systemd" / u).read_text(),
                dict(install.values(), PYTHONPATH=str(self.cached / "src"))))
        (self.tmp / "config" / "connections" / "w.env").write_text(
            "URL=http://127.0.0.1:1\nTEAM=t\nOWNER=o\nSESSIONS=review\nADMIN_BOT=relay\n")
        (self.tmp / "config" / "bots" / "w" / "relay").write_text("tok")
        (self.tmp / "wake.list").write_text("review\n")
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)


class NoPluginMachine(IsolatedTest):
    def test_services_only_machine_is_not_blamed(self):
        os.environ["AIMOST_CLAUDE_HOME"] = str(self.tmp / "absent")
        out = []
        self.assertEqual(firstrun.check(out=out.append), 0, out)


if __name__ == "__main__":
    unittest.main()
