"""`aimost bot add` (status spec: one bot per role; bots for other people) — names offline, the rest on the real server."""

from __future__ import annotations

import io
import os
import stat
import uuid
from unittest import mock

from helpers import IsolatedTest
from itenv import IT, requires_mattermost

from aimost import botadmin, cli_bot, dispatch, services
from aimost import mattermost as mm


class Names(IsolatedTest):
    def test_prefix_rules(self):
        c = {"NAME": "x", "OWNER": "ann"}
        self.assertEqual(botadmin.bot_name(c, "deploy"), "ann-deploy")
        self.assertEqual(botadmin.bot_name(c, "ann-deploy"), "ann-deploy")
        self.assertEqual(botadmin.bot_name(c, "deploy", prefix="ax"), "ax-deploy")
        self.assertEqual(botadmin.bot_name(c, "deploy", owner="bob"), "bob-deploy")
        self.assertEqual(botadmin.bot_name(c, "deploy", shared=True), "deploy")

    def test_refusals(self):
        for kw, role, conn in (({}, "Bad Name", {"NAME": "x", "OWNER": "a"}), ({}, "deploy", {"NAME": "x"}),
                               ({"shared": True, "owner": "bob"}, "deploy", {"NAME": "x"}),
                               ({"owner": "Bob!"}, "deploy", {"NAME": "x"})):
            with self.assertRaises(botadmin.Refused) as e:
                botadmin.bot_name(conn, role, **kw)
            self.assertEqual(e.exception.code, 2)

    def test_description_required(self):
        with self.assertRaises(botadmin.Refused) as e:
            botadmin.add({"NAME": "x", "OWNER": "a"}, lambda *a: None, "deploy", "  ")
        self.assertEqual(e.exception.code, 2)

    def test_admit_session(self):
        p = self.tmp / "c.env"
        p.write_text("URL=u\nSESSIONS=a, b\n")
        self.assertTrue(botadmin.admit_session(p, "c"))
        self.assertFalse(botadmin.admit_session(p, "a"))
        self.assertIn("SESSIONS=a,b,c\n", p.read_text())
        q = self.tmp / "d.env"
        q.write_text("URL=u\n")
        botadmin.admit_session(q, "z")
        self.assertEqual(q.read_text(), "URL=u\nSESSIONS=z\n")

    def test_team_refusal_is_code_5(self):
        def api(method, path, body=None):
            if path.startswith("/users/username/"):
                raise mm.HTTPError(path, 404, "nf", {}, io.BytesIO(b"{}"))
            if path == "/bots":
                return {"user_id": "b1"}
            if path.startswith("/teams/name/"):
                return {"id": "t1"}
            if path == "/teams/t1/members":
                raise mm.HTTPError(path, 400, "full", {}, io.BytesIO(b'{"message": "team is full"}'))
            raise AssertionError(path)
        with self.assertRaises(botadmin.Refused) as e:
            botadmin.add({"NAME": "x", "OWNER": "a", "TEAM": "t"}, api, "deploy", "does")
        self.assertEqual(e.exception.code, 5)
        self.assertIn("team is full", str(e.exception))
        self.assertFalse(botadmin.token_path({"NAME": "x"}, "deploy").exists())


@requires_mattermost
class Real(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.conn = {"NAME": "it", "URL": IT["AIMOST_IT_URL"]}
        self.pre = "b" + uuid.uuid4().hex[:6]
        cfg = self.tmp / "config"
        (cfg / "connections").mkdir(parents=True)
        self.env_file = cfg / "connections" / "it.env"
        self.env_file.write_text(f"URL={IT['AIMOST_IT_URL']}\nTEAM={IT['AIMOST_IT_TEAM']}\nOWNER={self.pre}\nSESSIONS=x\n")
        self.made = []

    def tearDown(self):
        for n in self.made:
            try:
                u = self.owner("GET", f"/users/username/{n}")
            except mm.HTTPError:
                continue  # the account is gone — the test retired it
            if u.get("is_bot"):
                self.owner("POST", f"/bots/{u['id']}/disable")
        super().tearDown()

    def owner(self, method, path, body=None):
        return mm.api(self.conn, method, path, body, token=IT["AIMOST_IT_TOKEN_OWNER"])

    def add(self, *args):
        return self.aimost("bot", "add", *args, "--via", "it",
                          env={"AIMOST_ADMIN_TOKEN": IT["AIMOST_IT_TOKEN_OWNER"], "AIMOST_NO_RESTART": "1"})

    def test_own_bot_then_retry_then_bring_back(self):
        name = f"{self.pre}-scout"
        self.made.append(name)
        r = self.add("scout", "--desc", "finds things", "--channel", "agents")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"checked: @{name}", r.stdout)
        tp = self.tmp / "config" / "bots" / "it" / "scout"
        tok = tp.read_text()
        self.assertNotIn(tok, r.stdout + r.stderr)
        self.assertEqual(stat.S_IMODE(tp.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(tp.parent.stat().st_mode), 0o700)
        self.assertIn("SESSIONS=x,scout", self.env_file.read_text())
        u = self.owner("GET", f"/users/username/{name}")
        self.assertEqual(self.owner("GET", f"/bots/{u['id']}")["description"], "finds things")
        self.owner("GET", f"/channels/{IT['AIMOST_IT_CHANNEL_AGENTS']}/members/{u['id']}")

        r = self.add("scout", "--desc", "finds things")
        self.assertEqual(r.returncode, 1)

        self.owner("POST", f"/bots/{u['id']}/disable")
        tp.unlink()
        r = self.add("scout", "--desc", "finds more")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(tp.read_text(), tok)
        b = self.owner("GET", f"/bots/{u['id']}")
        self.assertEqual((b["delete_at"], b["description"]), (0, "finds more"))
        self.assertEqual(self.env_file.read_text().count("scout"), 1)

    def test_person_login_refused(self):
        r = self.add("colleague", "--shared", "--desc", "x")
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertFalse(self.owner("GET", "/users/username/colleague").get("is_bot"))

    def test_bot_for_a_colleague(self):
        before = self.env_file.read_text()
        name = f"{self.pre}-helper"
        self.made.append(name)
        r = self.add("helper", "--owner", "colleague", "--prefix", self.pre, "--desc", "helps")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"/bot-token {name}", r.stdout)
        u = self.owner("GET", f"/users/username/{name}")
        self.assertEqual(self.owner("GET", f"/bots/{u['id']}")["owner_id"], IT["AIMOST_IT_USER_ID_COLLEAGUE"])
        self.assertFalse((self.tmp / "config" / "bots").exists(), "no token is issued for someone else's bot")
        self.assertEqual(self.env_file.read_text(), before)

        r = self.add("helper", "--owner", "outsider", "--prefix", self.pre, "--desc", "helps")
        self.assertEqual(r.returncode, 7, r.stderr)
        self.assertEqual(self.owner("GET", f"/bots/{u['id']}")["owner_id"], IT["AIMOST_IT_USER_ID_COLLEAGUE"])

    def test_owner_must_be_a_person(self):
        self.assertEqual(self.add("hh", "--owner", "deployer", "--desc", "x").returncode, 6)
        self.assertEqual(self.add("h2", "--owner", "nobody-" + self.pre, "--desc", "x").returncode, 6)

    def test_no_admin_token(self):
        r = self.aimost("bot", "add", "scout", "--desc", "x", "--via", "it")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no bot of the admin role", r.stderr, "no admin token — the bot is asked for through the edge")

    def rm(self, *args):
        return self.aimost("bot", "rm", *args, "--via", "it",
                           env={"AIMOST_ADMIN_TOKEN": IT["AIMOST_IT_TOKEN_OWNER"], "AIMOST_NO_RESTART": "1"})

    def test_retire_with_an_admin_token(self):
        name = f"{self.pre}-gone"
        r = self.add("gone", "--desc", "leaves")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.made.append(name)  # before reading: the token file and the SESSIONS line exist
        tp = self.tmp / "config" / "bots" / "it" / "gone"
        tok = tp.read_text().strip()
        u = self.owner("GET", f"/users/username/{name}")

        r = self.rm("gone")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("gone → @", r.stdout)
        self.assertTrue(self.owner("GET", f"/bots/{u['id']}?include_deleted=true")["delete_at"], "the server's delete")
        self.assertFalse(tp.exists(), "the token file is gone")
        self.assertNotIn("gone", self.env_file.read_text().split("SESSIONS=")[1].split("\n")[0].split(","))
        with self.assertRaises(mm.HTTPError) as e:
            mm.api({"NAME": "it", "URL": IT["AIMOST_IT_URL"]}, "GET", "/users/me", token=tok)
        self.assertIn(e.exception.code, (401, 403), "the bot's token is dead")
        self.made.remove(name)  # the account is deleted; nothing left to clean in tearDown

        r = self.rm("gone")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("already retired", r.stdout, "the second run is a no-op")


class Rm(IsolatedTest):
    """``aimost bot rm`` on a fake chat (status spec: "The owner retires a role's bot")."""

    UID = "bot" + "0" * 23

    def setUp(self):
        super().setUp()
        os.environ["AIMOST_NO_RESTART"] = "1"
        self.addCleanup(os.environ.pop, "AIMOST_NO_RESTART", None)
        self.conn = {"NAME": "probe", "OWNER": "probe", "TEAM": "t"}
        cfg = self.tmp / "config" / "connections"
        cfg.mkdir(parents=True, exist_ok=True)
        self.env_file = cfg / "probe.env"
        self.env_file.write_text("URL=u\nTEAM=t\nOWNER=probe\nSESSIONS=x,deploy\n")
        self.tok = botadmin.token_path(self.conn, "deploy")
        botadmin.write_secret(self.tok, "secret-token")

    def chat(self, bot_owner_id="ownid", exists=True, is_bot=True, tokens=("tk1", "tk2")):
        state = {"revoked": [], "disabled": False}
        self.state = state

        def api(method, path, body=None):
            if path.startswith("/users/username/probe-deploy"):
                if not exists:
                    raise mm.HTTPError(path, 404, "nf", {}, io.BytesIO(b"{}"))
                return {"id": self.UID, "is_bot": is_bot}
            if path == "/users/me":
                return {"id": "adminid"}
            if path.startswith("/users/username/probe"):
                return {"id": "ownid"}
            if path.startswith("/bots/"):
                if method == "POST" and path.endswith("/disable"):
                    state["disabled"] = True
                    return {}
                return {"user_id": self.UID, "owner_id": bot_owner_id, "delete_at": 1 if state["disabled"] else 0}
            if path == "/users/tokens/revoke":
                state["revoked"].append(body["token_id"])
                return {}
            if path.startswith(f"/users/{self.UID}/tokens"):
                if "page=0" not in path:
                    return []
                return [{"id": t, "is_active": t not in state["revoked"]} for t in tokens]
            raise AssertionError(path)
        return api

    def test_retire_then_noop(self):
        api = self.chat()
        out = botadmin.rm(self.conn, api, "deploy")
        self.assertIn("deploy → @probe-deploy: retired", out)
        self.assertEqual(sorted(self.state["revoked"]), ["tk1", "tk2"], "the tokens die with the bot")
        self.assertTrue(self.state["disabled"])
        self.assertFalse(self.tok.exists(), "the token file is gone")
        self.assertEqual(self.env_file.read_text().splitlines()[3], "SESSIONS=x")
        out = botadmin.rm(self.conn, api, "deploy")
        self.assertIn("already retired", out)
        self.assertEqual(self.env_file.read_text().splitlines()[3], "SESSIONS=x", "the second run changes nothing")

    def test_retire_from_afar_names_the_owner_copies(self):
        """A retire run where the owner's files are not must say so (status spec: "A retire names the owner's own copies")."""
        botadmin.forget(self.conn, "deploy")      # this machine holds no state for the role — like the edge host
        out = botadmin.rm(self.conn, self.chat(), "deploy")
        self.assertIn("retired", out)
        self.assertIn("--forget", out, "the result names the local cleanup the owner must still do")

    def test_missing_bot_is_a_noop(self):
        out = botadmin.rm(self.conn, self.chat(exists=False), "deploy")
        self.assertIn("not in the chat (retired or never was)", out)
        self.assertFalse(self.tok.exists(), "local state is cleaned anyway")

    def test_refusals(self):
        with self.assertRaises(botadmin.Refused) as e:
            botadmin.rm(self.conn, self.chat(is_bot=False), "deploy")
        self.assertEqual(e.exception.code, 4)
        with self.assertRaises(botadmin.Refused) as e:
            botadmin.rm(self.conn, self.chat(bot_owner_id="eveid"), "deploy")
        self.assertEqual(e.exception.code, 7, "not silently retiring someone else's bot")
        self.assertFalse(self.state["disabled"])
        self.assertTrue(self.tok.exists(), "local state untouched on refusal")
        with self.assertRaises(botadmin.Refused) as e:
            botadmin.rm({"NAME": "probe", "TEAM": "t"}, self.chat(), "deploy", shared=True)
        self.assertEqual(e.exception.code, 2, "a shared bot without OWNER — whose is it?")

    def test_forget_is_local_only_and_safe_twice(self):
        self.assertEqual(botadmin.forget(self.conn, "deploy"), (True, True))
        self.assertFalse(self.tok.exists())
        self.assertEqual(botadmin.forget(self.conn, "deploy"), (False, False))
        self.assertEqual(self.env_file.read_text().splitlines()[3], "SESSIONS=x")

    def test_unadmit_session(self):
        p = self.tmp / "c.env"
        p.write_text("SESSIONS=a,b\n")
        self.assertTrue(botadmin.unadmit_session(p, "b"))
        self.assertEqual(p.read_text(), "SESSIONS=a\n")
        self.assertFalse(botadmin.unadmit_session(p, "b"))
        self.assertTrue(botadmin.unadmit_session(p, "a"))
        self.assertEqual(p.read_text(), "SESSIONS=\n")


class FakeChat:
    """Just what a rename reads and writes: users by login, bots by id, a log of the writes."""

    def __init__(self):
        self.users = {"ann": {"id": "u-ann", "is_bot": False}, "ann-ext-ai": {"id": "b-1", "is_bot": True}}
        self.bots = {"b-1": {"owner_id": "u-ann", "display_name": "ann-ext-ai", "description": "ext-ai does things",
                             "delete_at": 0}}
        self.me_id = "u-admin"
        self.writes = []

    def __call__(self, method, path, body=None):
        if method != "GET":
            self.writes.append((method, path, body))
        if method == "GET" and path.startswith("/users/username/"):
            u = self.users.get(path.rsplit("/", 1)[1])
            if not u:
                raise mm.HTTPError(path, 404, "nf", {}, io.BytesIO(b"{}"))
            return dict(u, username=path.rsplit("/", 1)[1])
        if method == "GET" and path == "/users/me":
            return {"id": self.me_id}
        if method == "GET" and path.startswith("/users/"):
            uid = path.rsplit("/", 1)[1]
            return {"id": uid, "username": next(k for k, v in self.users.items() if v["id"] == uid)}
        if method == "GET" and path.startswith("/bots/"):
            uid = path.split("/")[2].split("?")[0]
            return dict(self.bots[uid], user_id=uid)
        if method == "PUT" and path.startswith("/bots/"):
            uid = path.split("/")[2]
            old = next(k for k, v in self.users.items() if v["id"] == uid)
            self.users[body["username"]] = self.users.pop(old)
            if "display_name" in body:
                self.bots[uid]["display_name"] = body["display_name"]
            return self.bots[uid]
        raise AssertionError((method, path))


class Rename(IsolatedTest):
    """``aimost bot rename`` on a fake chat (status spec: "The owner renames a role's bot in place")."""

    def setUp(self):
        super().setUp()
        os.environ["AIMOST_NO_RESTART"] = "1"
        self.addCleanup(os.environ.pop, "AIMOST_NO_RESTART", None)
        self.conn = {"NAME": "probe", "OWNER": "ann", "TEAM": "t"}
        cfg = self.tmp / "config" / "connections"
        cfg.mkdir(parents=True)
        self.env_file = cfg / "probe.env"
        self.env_file.write_text("URL=u\nTEAM=t\nOWNER=ann\nSESSIONS=x,ext-ai,review\n")
        botadmin.write_secret(botadmin.token_path(self.conn, "ext-ai"), "secret-token")
        ib = self.tmp / "state" / "inbox"
        ib.mkdir(parents=True)
        (ib / "ext-ai.jsonl").write_text('{"n":1}\n')
        (ib / "review.jsonl").write_text('{"n":2}\n')
        self.chat = FakeChat()
        self.agents = []
        for p in (mock.patch.object(dispatch, "agents_list", lambda: self.agents),
                  mock.patch.object(services, "served", lambda: {}),
                  mock.patch.object(botadmin, "_me", self._me)):
            p.start()
            self.addCleanup(p.stop)
        self.me_ok = True

    def _me(self, conn, token):
        if isinstance(self.me_ok, Exception):
            raise self.me_ok
        return "ann-ai-delegate" if "ann-ai-delegate" in self.chat.users else "ann-ext-ai"

    def tree(self):
        return {str(p): p.read_bytes() for p in sorted((self.tmp).rglob("*")) if p.is_file()}

    def rename(self, old="ext-ai", new="ai-delegate", **kw):
        return botadmin.rename(self.conn, kw.pop("api", self.chat), old, new, **kw)

    def refused(self, code, **kw):
        before, writes = self.tree(), list(self.chat.writes)
        with self.assertRaises(botadmin.Refused) as e:
            self.rename(apply=True, **kw)
        self.assertEqual(e.exception.code, code, str(e.exception))
        self.assertEqual(self.tree(), before, "nothing written on disk")
        self.assertEqual(self.chat.writes, writes, "nothing written on the server")
        return str(e.exception)

    def test_plan_writes_nothing(self):
        (self.tmp / "state" / "asks").mkdir()
        (self.tmp / "state" / "asks" / "ext-ai.jsonl").write_text('{"q": "q1", "state": "open"}\n')
        (self.tmp / "config" / "services").write_text("ext-ai systemd ext-ai.service\n")
        before = self.tree()
        out = self.rename()
        self.assertEqual(self.tree(), before)
        self.assertEqual(self.chat.writes, [])
        self.assertIn("@ann-ext-ai → @ann-ai-delegate", out)
        self.assertIn("token file: will move", out)
        self.assertIn("mark .chat: not there", out)
        self.assertIn("open questions: 1", out)
        self.assertIn("settle them first", out)
        self.assertIn("/rename ai-delegate", out)
        self.assertIn("services:1:", out, "the services line is named")
        self.assertIn("aimost agents publish", out)

    def test_plan_through_the_cli_sends_nothing(self):
        before = self.tree()
        with mock.patch.object(cli_bot.mattermost, "api") as api, \
                mock.patch.dict(os.environ, {"AIMOST_ADMIN_TOKEN": "adm"}):
            api.side_effect = lambda conn, m, p, b=None, token=None: self.chat(m, p, b)
            self.assertEqual(cli_bot.main(["rename", "ext-ai", "ai-delegate", "--via", "probe"]), 0)
        self.assertEqual((self.chat.writes, self.tree()), ([], before))

    def test_with_admin_token(self):
        out = self.rename(apply=True)
        self.assertEqual(self.chat.users["ann-ai-delegate"]["id"], "b-1", "the same id")
        self.assertNotIn("ann-ext-ai", self.chat.users)
        self.assertEqual(self.chat.writes, [("PUT", "/bots/b-1", {"username": "ann-ai-delegate",
                                                                   "display_name": "ann-ai-delegate"})],
                         "no description in the patch")
        self.assertFalse(botadmin.token_path(self.conn, "ext-ai").exists())
        self.assertEqual(botadmin.token_path(self.conn, "ai-delegate").read_text(), "secret-token")
        self.assertIn("SESSIONS=x,ai-delegate,review", self.env_file.read_text())
        self.assertIn("checked: the role's token answers @ann-ai-delegate", out)
        self.assertIn("residue:", out)
        self.assertEqual((self.tmp / "state" / "inbox" / "review.jsonl").read_text(), '{"n":2}\n')

    def test_chosen_display_name_stays(self):
        self.chat.bots["b-1"]["display_name"] = "The Delegate"
        self.rename(apply=True)
        self.assertEqual(self.chat.writes[0][2], {"username": "ann-ai-delegate"})

    def test_patch_without_effect_is_not_done(self):
        self.chat.__class__ = type("Dead", (FakeChat,), {"__call__": lambda s, m, p, b=None:
                                   {} if m == "PUT" else FakeChat.__call__(s, m, p, b)})
        before = self.tree()
        with self.assertRaises(botadmin.Refused) as e:
            self.rename(apply=True)
        self.assertEqual(e.exception.code, 3)
        self.assertEqual(self.tree(), before, "nothing local moved after a patch that did not take")

    def test_local_waits_for_the_server(self):
        before = self.tree()
        with self.assertRaises(botadmin.Refused) as e:
            self.rename(api=None, apply=True, local=True)          # the token still answers the old login
        self.assertEqual(e.exception.code, 3)
        self.assertIn("still answers @ann-ext-ai", str(e.exception))
        self.me_ok = OSError("down")
        with self.assertRaises(botadmin.Refused) as e:
            self.rename(api=None, apply=True, local=True)
        self.assertEqual(e.exception.code, 3)
        self.assertEqual(self.tree(), before, "the local state never runs ahead of the server")
        self.me_ok = True
        self.chat.users["ann-ai-delegate"] = self.chat.users.pop("ann-ext-ai")     # the press happened
        out = self.rename(api=None, apply=True, local=True)
        self.assertEqual(self.chat.writes, [], "--local touches nothing on the server")
        self.assertTrue(botadmin.token_path(self.conn, "ai-delegate").exists())
        self.assertIn("SESSIONS=x,ai-delegate,review", self.env_file.read_text())
        self.assertIn("token file: moved", out)

    def test_refusals(self):
        self.assertIn("bad role name", self.refused(2, new="ai_delegate!"))
        self.assertIn("nothing to rename", self.refused(2, new="ext-ai"))
        for bad in ("Ai-Delegate", "x.", "a..b", ".a"):      # outside the role rule: refused before the server is read
            self.refused(2, new=bad, shared=True)
        self.assertIn("username rule", self.refused(2, new="all", shared=True))

    def test_person_old_login(self):
        self.chat.users["ann-ext-ai"]["is_bot"] = False
        self.refused(4)

    def test_foreign_bot(self):
        self.chat.bots["b-1"]["owner_id"] = "u-eve"
        self.refused(7)

    def test_live_session_and_silent_view(self):
        self.agents = [{"name": "ext-ai", "status": "idle"}]
        self.assertIn("ext-ai is live", self.refused(8))
        self.agents = [{"name": "ai-delegate", "status": "busy"}]
        self.refused(8)
        self.agents = None
        self.refused(8)
        self.agents = []
        with mock.patch.object(services, "served", lambda: {"ext-ai": ("systemd", "ext-ai.service")}), \
                mock.patch.object(services, "active", lambda m, u: True):
            self.refused(8)

    def test_new_login_taken(self):
        self.chat.users["ann-ai-delegate"] = {"id": "u-p", "is_bot": False}
        self.assertIn("held by a person", self.refused(9))
        self.chat.users["ann-ai-delegate"] = {"id": "u-d", "is_bot": False, "delete_at": 5}
        self.assertIn("deactivated", self.refused(9))
        self.assertNotIn("PUT", [w[0] for w in self.chat.writes], "a taken name never reaches the server")

    def test_local_state_under_the_new_name(self):
        botadmin.write_secret(botadmin.token_path(self.conn, "ai-delegate"), "other")
        self.assertIn("token file", self.refused(9))

    def test_no_bot_to_rename(self):
        del self.chat.users["ann-ext-ai"]
        self.refused(10)
        self.chat.users["ann-ext-ai"] = {"id": "b-1", "is_bot": True}
        self.chat.bots["b-1"]["delete_at"] = 7
        self.assertIn("disabled", self.refused(10))

    def test_cli_exit_codes_and_ask(self):
        """Without an admin token the CLI asks the edge; every refusal is its exit code, written nothing."""
        sent = []
        from aimost_admin import request
        with mock.patch.object(request, "send", lambda conn, req, **kw: sent.append(req) or "edge: dry run ready"), \
                mock.patch.object(cli_bot.connections, "bot", lambda c, n: None):
            r = cli_bot.main(["rename", "ext-ai", "ai-delegate", "--apply", "--via", "probe"])
        self.assertEqual(r, 0)
        self.assertEqual(sent[0]["target"], {"username": "ann-ext-ai", "new_username": "ann-ai-delegate"})
        self.assertEqual(cli_bot.main(["rename", "ext-ai", "ext-ai", "--via", "probe"]), 2)
        self.assertEqual(cli_bot.main(["rename", "ext-ai", "--via", "probe"]), 2)
        self.agents = [{"name": "ext-ai", "status": "idle"}]
        with mock.patch.object(request, "send", lambda *a, **k: self.fail("sent")), \
                mock.patch.object(cli_bot.connections, "bot", lambda c, n: None):
            self.assertEqual(cli_bot.main(["rename", "ext-ai", "ai-delegate", "--apply", "--via", "probe"]), 8)
