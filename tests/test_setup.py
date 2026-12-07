"""The first-run chain (first-run-bootstrap spec): --check names every gap with the command that fixes it, and
--fix rewrites a lagging unit and completes wake.list — without ever writing the person's Claude Code settings."""

from __future__ import annotations

import json
import os
import re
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


class GuardCheck(IsolatedTest):
    """``--check`` names, per adapter, which of the guards' harness facts it does not name, and fails for a harness left
    unguarded (delivery: "Setup checks and fixes the first-run chain")."""

    FULL = ("WRITE_TOOLS = {'Bash': 'shell'}\nREAD_TOOLS = ()\nrole_of = lambda hi: None\n"
            "turn_origin = lambda hi, since: 'unknown'\nrefuse = lambda r: ('', r, 2)\n")

    def setUp(self):
        super().setUp()
        os.environ["AIMOST_CLAUDE_HOME"] = str(self.tmp / "absent")   # a services-only machine: the chain itself is quiet
        os.environ["AIMOST_WAKE_LIST"] = str(self.tmp / "wake.list")
        self.adapters = self.tmp / "adapters"
        self.adapters.mkdir()
        os.environ["AIMOST_ADAPTERS_DIR"] = str(self.adapters)

    def register(self, role, adapter):
        wake_registry.update(self.tmp / "wake.list", lambda e: e.update({role: {"name": role, "adapter": adapter}}))

    def adapter(self, name, source):
        (self.adapters / f"{name}.py").write_text(source)
        self.register(f"{name}-role", name)

    def lines(self):
        out = []
        bad = firstrun.check(out=out.append)
        return bad, out

    def test_bundled_adapters_are_guarded(self):
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)
        self.assertFalse([x for x in out if "guard" in x or "WRITE_TOOLS" in x], out)

    def test_an_unguarded_harness_is_named(self):
        self.adapter("gemini", "NAME = 'gemini'\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1, out)
        text = "\n".join(out)
        self.assertIn("the peer guard is not enforced for gemini sessions", text)
        self.assertIn("decide on the marks alone", text)
        self.assertTrue(any("gemini" in x and "WRITE_TOOLS" in x for x in out), out)
        self.assertTrue(any("gemini" in x and "role_of" in x for x in out), out)

    def test_each_missing_fact_has_its_own_line(self):
        for fact, words in (("WRITE_TOOLS", "not enforced"), ("role_of", "no guard applies"),
                            ("READ_TOOLS", "every tool but the writing ones is refused"),
                            ("turn_origin", "marks alone"), ("refuse", "Claude Code form")):
            with self.subTest(missing=fact):
                src = "".join(ln + "\n" for ln in self.FULL.splitlines() if not ln.startswith(fact))
                self.adapter("probe", src)
                bad, out = self.lines()
                mine = [x for x in out if "probe" in x]
                self.assertEqual(len(mine), 1, out)
                self.assertIn(fact, mine[0])
                self.assertIn(words, mine[0])
                self.assertEqual(bad, 1 if fact in ("WRITE_TOOLS", "role_of") else 0, out)

    def test_a_harness_with_all_the_facts_is_quiet(self):
        self.adapter("probe", self.FULL)
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)
        self.assertFalse([x for x in out if "probe" in x], out)

    def test_no_guarded_line_without_write_tools_or_role_of(self):
        self.adapter("probe", "READ_TOOLS = ()\n")
        bad, out = self.lines()
        self.assertEqual(bad, 1, out)
        self.assertFalse([x for x in out if re.search(r"(?<!un)guarded", x)], out)

    def test_a_shadowing_file_does_not_change_what_a_bundled_adapter_is_said_to_name(self):
        (self.adapters / "codex.py").write_text("NAME = 'codex'\n")   # shadows the bundled codex for the dispatcher
        self.register("c", "codex")
        bad, out = self.lines()
        self.assertEqual(bad, 0, "the hooks read the bundled codex, and so does the check")
        self.assertFalse([x for x in out if "codex" in x], out)

    def test_an_unreadable_peer_tools_is_named(self):
        cfg = self.tmp / "config"
        cfg.mkdir(exist_ok=True)
        (cfg / "peer-tools").mkdir()   # a directory cannot be read as the file
        bad, out = self.lines()
        self.assertEqual(bad, 1, out)
        self.assertTrue(any("peer-tools" in x and str(cfg / "peer-tools") in x for x in out), out)
        (cfg / "peer-tools").rmdir()
        bad, out = self.lines()
        self.assertEqual(bad, 0, "a missing file is an empty one")
        (cfg / "peer-tools").write_text("mcp__x__read\n")
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)
        self.assertFalse([x for x in out if "peer-tools" in x], out)

    def test_an_unreadable_api_plugins_is_named(self):
        cfg = self.tmp / "config"
        cfg.mkdir(exist_ok=True)
        (cfg / "api-plugins").mkdir()
        bad, out = self.lines()
        self.assertEqual(bad, 1, out)
        self.assertTrue(any("api-plugins" in x and str(cfg / "api-plugins") in x for x in out), out)
        (cfg / "api-plugins").rmdir()
        self.assertEqual(self.lines()[0], 0, "a missing file allows no plugin")
        (cfg / "api-plugins").write_text("ai-playbooks\n")
        bad, out = self.lines()
        self.assertEqual(bad, 0, out)


if __name__ == "__main__":
    unittest.main()
