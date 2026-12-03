"""The admin relay over a REAL Mattermost (admin spec): the whole `/new-bot` chain with no mocks — the CLI asks,
the edge dry-runs and posts, the ✅ is pressed on the edge exactly as the chat server presses it, the edge creates the
bot (two-step) and holds the token, the CLI claims it once and self-configures; a decline creates nothing; a hold
that nobody claims expires and the token is revoked. The `/bot add` chain runs with no bridge process at all: the
edge is up, every answer to the person is posted by code."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import secrets
import threading
import time
import unittest
import urllib.error

from helpers import IsolatedTest
from itenv import IT, requires_mattermost

from aimost import cli_bot, connections, mattermost
from aimost_admin import executor, request


@requires_mattermost
@unittest.skipUnless(IT.get("AIMOST_IT_ADMIN_BOT_TOKEN"), "old it.env — re-run tests/integration/up.sh")
class Chain(IsolatedTest):
    """The connection, the log channel and the press as a person makes them — the base of the chain tests."""

    def setUp(self):
        super().setUp()
        cfg = self.tmp / "config"
        (cfg / "connections").mkdir(parents=True)
        (cfg / "connections" / "itworld.env").write_text(
            f"URL={IT['AIMOST_IT_URL']}\nTEAM={IT['AIMOST_IT_TEAM']}\nOWNER=owner\n"
            f"ADMIN_BOT=itadmin\nADMIN_CHANNEL=admin-log\n")
        bots = cfg / "bots" / "itworld"
        bots.mkdir(parents=True)
        (bots / "itadmin").write_text(IT["AIMOST_IT_ADMIN_BOT_TOKEN"])
        for k, v in (("AIMOST_CONFIG_DIR", str(cfg)), ("AIMOST_NO_RESTART", "1")):
            os.environ[k] = v
            self.addCleanup(os.environ.pop, k, None)
        self.conn = connections.connections()["itworld"]

    # the channel as an operator sees it
    def log_posts(self):
        # a real Mattermost returns posts as a map id→post (the fake chat returns a list)
        posts = mattermost.api(self.conn, "GET", f"/channels/{IT['AIMOST_IT_ADMIN_CHANNEL']}/posts?per_page=100",
                               token=IT["AIMOST_IT_TOKEN_OWNER"])["posts"]
        return list(posts.values()) if isinstance(posts, dict) else list(posts)

    def confirm_post(self, bot_username, timeout=20):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for p in self.log_posts():
                msg = p.get("message") or ""
                if executor.CONFIRM in (p.get("props") or {}) and f"@{bot_username}" in msg:
                    return p
            time.sleep(0.3)
        raise AssertionError("no confirmation post on the edge")

    def press(self, post, answer="yes"):
        """As a person does it in the UI: Mattermost itself delivers the press to the edge with the integration
        context it stored (the API hides that context from clients, only the action id comes back)."""
        aid = "adminyes" if answer == "yes" else "adminno"
        mattermost.api(self.conn, "POST", f"/posts/{post['id']}/actions/{aid}", {},
                       token=IT["AIMOST_IT_TOKEN_OWNER"])


class AdminChain(Chain):
    def test_wait_end_to_end(self):
        role = "probe" + secrets.token_hex(3)
        bot = f"owner-{role}"
        out = {}

        def run():
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                out["rc"] = cli_bot.main(["add", role, "--desc", "chain test", "--wait", "--timeout", "60",
                                          "--via", "itworld"])
            out["print"] = buf.getvalue()
        t = threading.Thread(target=run)
        t.start()
        confirm = self.confirm_post(bot)
        names = [a["name"] for att in confirm["props"]["attachments"] for a in att.get("actions") or []]
        self.assertEqual(names, ["✅ do it", "❌ no"])
        self.press(confirm)
        t.join(90)
        self.assertEqual(out.get("rc"), 0, out.get("print", "the CLI did not finish"))

        # the bot is real, owned by the asker, and its token answers
        tokf = self.tmp / "config" / "bots" / "itworld" / role
        tok = tokf.read_text().strip()
        self.assertEqual(oct(tokf.stat().st_mode)[-3:], "600")
        me = mattermost.api(self.conn, "GET", "/users/me", token=tok)
        self.assertEqual(me["username"], bot)
        self.assertIn(role, (self.tmp / "config" / "connections" / "itworld.env").read_text(), "SESSIONS admits it")

        # the edge said so on the post, the value is in no post, and the claim was single-use
        fresh = mattermost.api(self.conn, "GET", f"/posts/{confirm['id']}", token=IT["AIMOST_IT_TOKEN_OWNER"])
        self.assertIn("✅ done", fresh["message"])
        self.assertIn("/admin claim", fresh["message"], "the held token is announced to the thread, without its value")
        self.assertNotIn(tok, "\n".join((p.get("message") or "") for p in self.log_posts()), "no post carries it")
        pid = next(p["id"] for p in self.log_posts()
                   if "**bot-create**" in (p.get("message") or "") and f"role bot {bot}" in (p.get("message") or ""))
        again = request.claim(self.conn, pid)
        self.assertIn("nothing is held", again, "once")
        mattermost.api(self.conn, "POST", f"/bots/{me['id']}/disable", token=IT["AIMOST_IT_TOKEN_OWNER"])

    def test_decline_creates_nothing(self):
        role = "gone" + secrets.token_hex(3)
        bot = f"owner-{role}"
        out = {}
        t = threading.Thread(target=lambda: out.update(
            rc=cli_bot.main(["add", role, "--desc", "declined", "--wait", "--timeout", "30", "--via", "itworld"])))
        t.start()
        self.press(self.confirm_post(bot), answer="no")
        t.join(60)
        self.assertEqual(out.get("rc"), 1, "a decline exits 1")
        with self.assertRaises(mattermost.HTTPError) as e:
            mattermost.api(self.conn, "GET", f"/users/username/{bot}", token=IT["AIMOST_IT_TOKEN_OWNER"])
        self.assertEqual(e.exception.code, 404, "the bot was never made")
        self.assertFalse((self.tmp / "config" / "bots" / "itworld" / role).exists())

    def test_unclaimed_hold_expires(self):
        role = "late" + secrets.token_hex(3)
        bot = f"owner-{role}"
        req = request.bot_request(self.conn, bot, "owner", "nobody waits", (), False)
        out, ids = request.send(self.conn, req, ids=True)
        self.press(self.confirm_post(bot))
        bot_id = mattermost.api(self.conn, "GET", f"/users/username/{bot}",
                                token=IT["AIMOST_IT_TOKEN_OWNER"])["id"]
        time.sleep(12)                       # the stand sets EDGE_ADMIN_HOLD_S=10
        late = request.claim(self.conn, ids["request"])
        self.assertIn("expired", late)
        live = [t for t in mattermost.api(self.conn, "GET", f"/users/{bot_id}/tokens", token=IT["AIMOST_IT_TOKEN_OWNER"])
                if t.get("is_active")]
        self.assertEqual(live, [], "the expired hold revoked the token")
        mattermost.api(self.conn, "POST", f"/bots/{bot_id}/disable", token=IT["AIMOST_IT_TOKEN_OWNER"])


@requires_mattermost
@unittest.skipUnless(IT.get("AIMOST_IT_EDGE_BOT_ID"), "no edge on the stand — re-run tests/integration/edge-up.sh")
class BotAddChat(IsolatedTest):
    """`/bot add` over a REAL Mattermost (commands spec): the `colleague` account has no bridge, no connection file
    and no bot — a chat login is all it has. Nothing here starts a bridge: recording, confirmation, creation, the
    owner DM and `/bot-token` all complete on code."""

    def api(self, token, method, path, body=None):
        return mattermost.api({"URL": IT["AIMOST_IT_URL"]}, method, path, body, token=token)

    def cmd(self, token, command):
        return self.api(token, "POST", "/commands/execute",
                        {"channel_id": IT["AIMOST_IT_CHANNEL_AGENTS"], "command": command}) or {}

    def log_posts(self):
        posts = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET",
                         f"/channels/{IT['AIMOST_IT_ADMIN_CHANNEL']}/posts?per_page=100")["posts"]
        return list(posts.values())

    def confirm_post(self, bot, timeout=25):
        deadline = time.time() + timeout
        while time.time() < deadline:
            for p in self.log_posts():
                if executor.CONFIRM in (p.get("props") or {}) and f"@{bot}" in (p.get("message") or ""):
                    return p
            time.sleep(0.3)
        raise AssertionError("no confirmation post for " + bot)

    def test_colleague_orders_and_the_path_finishes_on_code(self):
        col = IT["AIMOST_IT_TOKEN_COLLEAGUE"]
        role = "chat" + secrets.token_hex(3)
        bot = "colleague-" + role
        out = self.cmd(col, f'/bot add {role} "real e2e order"').get("text") or ""
        self.assertIn(f"Ordered `@{bot}`", out, "the recording answer is the command response — ephemeral")
        card = self.confirm_post(bot)
        asks = [p for p in self.log_posts() if (p.get("props") or {}).get(executor.REQ)
                and p["id"] == card["props"][executor.CONFIRM]["post"]]
        self.assertEqual(len(asks), 1)
        self.assertIn("(asks `colleague`", asks[0]["message"], "the name came from the callback")
        self.assertEqual(asks[0]["user_id"], IT["AIMOST_IT_EDGE_BOT_ID"], "posted by the edge's own bot")
        self.api(IT["AIMOST_IT_TOKEN_OWNER"], "POST", f"/posts/{card['id']}/actions/adminyes", {})
        deadline = time.time() + 60
        while time.time() < deadline:
            fresh = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/posts/{card['id']}")
            if "✅ done" in (fresh.get("message") or ""):
                break
            time.sleep(0.3)
        self.assertIn("✅ done", fresh["message"])
        self.assertNotIn("/admin claim", fresh["message"], "no hold: a chat person has no bot to claim with")

        uid = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/users/username/{bot}")["id"]
        self.assertEqual(self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/bots/{uid}")["owner_id"],
                         IT["AIMOST_IT_USER_ID_COLLEAGUE"], "the server made the colleague the owner")

        dm = self.api(col, "POST", "/channels/direct",
                      [IT["AIMOST_IT_USER_ID_COLLEAGUE"], IT["AIMOST_IT_EDGE_BOT_ID"]])["id"]
        want = f"/bot-token {bot}"          # by name: an earlier order may have DM'd the same pair before
        msg = ""
        deadline = time.time() + 20
        while time.time() < deadline and want not in msg:
            posts = self.api(col, "GET", f"/channels/{dm}/posts?per_page=20")["posts"]
            msg = next((p["message"] for p in posts.values()
                        if p["user_id"] == IT["AIMOST_IT_EDGE_BOT_ID"] and want in p["message"]), "")
            time.sleep(0.3)
        self.assertIn(want, msg, "the owner DM arrived from the edge's code")
        for frag in (f"/bot-token {bot}", "you are its owner", "joined no channel"):
            self.assertIn(frag, msg)

        tok_text = self.cmd(col, f"/bot-token {bot}").get("text") or ""
        m = re.search(r"```\n([^`\n]+)\n```", tok_text)
        self.assertTrue(m, "the person gets a real token from the command")
        tok = m.group(1).strip()
        self.assertEqual(self.api(tok, "GET", "/users/me")["username"], bot, "the token answers as the bot")

        # leave the stand as it was: the token revoked, the bot retired (the bot's tokens are listed by an admin only)
        adm = IT["AIMOST_IT_TOKEN_OWNER"]
        for t in self.api(adm, "GET", f"/users/{uid}/tokens"):
            if t.get("is_active"):
                self.api(adm, "POST", "/users/tokens/revoke", {"token_id": t["id"]})
        self.api(adm, "POST", f"/bots/{uid}/disable")


@unittest.skipUnless(IT.get("AIMOST_IT_EDGE_BOT_ID"), "no edge on the stand — re-run tests/integration/edge-up.sh")
class PrefixRaceChat(BotAddChat):
    """Two people and one prefix over a REAL Mattermost (commands spec): the held prefix refuses a foreign claim
    before any card, names future bots of its holder, and frees for the other when the carrying bot is retired."""

    def claim_cards(self, tok, person):
        return [p for p in self.log_posts() if (p.get("props") or {}).get(executor.REQ)
                and (p["props"][executor.REQ] or {}).get("action") == "bot-prefix-claim"
                and (p["props"][executor.REQ] or {}).get("target", {}).get("token") == tok
                and (p["props"][executor.REQ] or {}).get("origin") == person]

    def order_cards(self, bot):
        return [p for p in self.log_posts() if (p.get("props") or {}).get(executor.REQ)
                and (p["props"][executor.REQ] or {}).get("action") == "bot-create"
                and (p["props"][executor.REQ] or {}).get("target", {}).get("username") == bot]

    def confirm_for(self, req):
        deadline = time.time() + 25
        while time.time() < deadline:
            for p in self.log_posts():
                c = (p.get("props") or {}).get(executor.CONFIRM) or {}
                if c.get("post") == req["id"]:
                    return p
            time.sleep(0.3)
        raise AssertionError("no confirmation post for claim " + req["id"])

    def press_and_wait(self, card):
        self.api(IT["AIMOST_IT_TOKEN_OWNER"], "POST", f"/posts/{card['id']}/actions/adminyes", {})
        deadline = time.time() + 60
        fresh = card
        while time.time() < deadline:
            fresh = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/posts/{card['id']}")
            if "✅ done" in (fresh.get("message") or ""):
                return
            time.sleep(0.3)
        self.fail("claim not done: " + fresh["message"])

    def test_one_prefix_two_people_and_a_free(self):
        col, out = IT["AIMOST_IT_TOKEN_COLLEAGUE"], IT["AIMOST_IT_TOKEN_OUTSIDER"]
        tok, role, role2 = "rp" + secrets.token_hex(3), "rev" + secrets.token_hex(2), "doc" + secrets.token_hex(2)
        bot, bot2, carried = f"{tok}-{role}", f"{tok}-{role2}", []
        try:
            # outsider claims first and gets a bot under the prefix
            text = self.cmd(out, f"/bot prefix {tok}").get("text") or ""
            self.assertIn(f"Claim of `{tok}` recorded", text)
            cards = self.claim_cards(tok, "outsider")
            self.assertEqual(len(cards), 1, "the claim card names the person the server saw")
            self.press_and_wait(self.confirm_for(cards[0]))
            text = self.cmd(out, f'/bot add {role} "prefix race"').get("text") or ""
            self.assertIn(f"Ordered `@{bot}`", text, "the claimed prefix names the future bot")
            self.press_and_wait(self.confirm_for(self.order_cards(bot)[0]))
            uid = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/users/username/{bot}")["id"]
            carried.append(uid)                       # whatever happens next, the stand must not keep it

            # colleague now claims the same prefix — held by outsider's live bot, refused before any card
            text = self.cmd(col, f"/bot prefix {tok}").get("text") or ""
            self.assertIn(f"`{tok}` is held by @outsider", text)
            self.assertEqual(self.claim_cards(tok, "colleague"), [], "a foreign claim made no card")

            # retire the carrying bot — the prefix is free, and colleague takes it and orders under it
            self.api(IT["AIMOST_IT_TOKEN_OWNER"], "POST", f"/bots/{uid}/disable")
            self.assertIn(f"Claim of `{tok}` recorded", self.cmd(col, f"/bot prefix {tok}").get("text") or "")
            self.press_and_wait(self.confirm_for(self.claim_cards(tok, "colleague")[-1]))
            text = self.cmd(col, f'/bot add {role2} "prefix race two"').get("text") or ""
            self.assertIn(f"Ordered `@{tok}-{role2}`", text)
            self.press_and_wait(self.confirm_for(self.order_cards(f"{tok}-{role2}")[0]))
            uid2 = self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/users/username/{tok}-{role2}")["id"]
            carried.append(uid2)
            self.assertEqual(self.api(IT["AIMOST_IT_TOKEN_OWNER"], "GET", f"/bots/{uid2}")["owner_id"],
                             IT["AIMOST_IT_USER_ID_COLLEAGUE"], "the second person owns the bot of the free prefix")
        finally:
            for uid in carried:                        # ids, not names: a leftover colleague bot poisons later suites
                try:
                    self.api(IT["AIMOST_IT_TOKEN_OWNER"], "POST", f"/bots/{uid}/disable")
                except Exception:
                    pass
            # hand the claim over too: naming follows the LAST confirmed claim even after its bots are gone, and only
            # a later claim by another person displaces it (the rebranding rule) — leave it held by colleague and the
            # next suite's orders get named by this token, not by the login
            try:
                known = {r["id"] for r in self.claim_cards(tok, "outsider")}
                if "recorded" in (self.cmd(out, f"/bot prefix {tok}").get("text") or ""):
                    fresh = [r for r in self.claim_cards(tok, "outsider") if r["id"] not in known]
                    self.press_and_wait(self.confirm_for(fresh[0]))
            except Exception:
                pass


class RenameChain(Chain):
    """A rename ordered through the edge of the stand, pressed as the person in the UI, read back from the server: the
    bots are the owner's (`owner`, a system admin, makes them over REST), each with a token of its own, a channel
    membership and a preference; the stand's edge runs this checkout's src."""

    def setUp(self):
        super().setUp()
        self.sfx = secrets.token_hex(3)
        self.team, self.ch = IT["AIMOST_IT_TEAM_ID"], IT["AIMOST_IT_CHANNEL_AGENTS"]
        self.made, self.toks = [], []
        self.addCleanup(self.retire)

    def as_owner(self, method, path, body=None):
        return mattermost.api(self.conn, method, path, body, token=IT["AIMOST_IT_TOKEN_OWNER"])

    def bot(self, login, disabled=False):
        """A bot of the owner with a live token, joined to the channel, a preference written with its own token."""
        b = self.as_owner("POST", "/bots", {"username": login, "display_name": login, "description": "it " + login})
        uid = b["user_id"]
        self.made.append(uid)
        self.as_owner("POST", f"/teams/{self.team}/members", {"team_id": self.team, "user_id": uid})
        self.as_owner("POST", f"/channels/{self.ch}/members", {"user_id": uid})
        tok = self.as_owner("POST", f"/users/{uid}/tokens", {"description": "it"})["token"]
        mattermost.api(self.conn, "PUT", f"/users/{uid}/preferences", [{"user_id": uid, "category": "aimost", "name": "hb",
                                                                         "value": "alive"}], token=tok)
        if disabled:
            self.as_owner("POST", f"/bots/{uid}/disable")
        return {"id": uid, "tok": tok, "old": login}

    def retire(self):
        for uid in self.made:
            try:
                self.as_owner("POST", f"/bots/{uid}/disable")
            except mattermost.HTTPError:
                pass

    def answers(self, b):
        """What the bot's own token says it is now."""
        return mattermost.api(self.conn, "GET", "/users/me", token=b["tok"])

    def pressed(self, who, timeout=25):
        card = self.confirm_post(who)
        self.press(card)
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = self.as_owner("GET", f"/posts/{card['id']}")["message"]
            if "✅ done" in msg or "❌" in msg:
                return msg
            time.sleep(0.3)
        raise AssertionError("the card never reported")

    def rollback(self, card, timeout=25):
        """As the requester does it: `/admin rollback <result post>` posts a new confirmation, pressed like any."""
        seen = {p["id"] for p in self.log_posts() if executor.CONFIRM in (p.get("props") or {})}
        text = mattermost.api(self.conn, "POST", "/commands/execute", {
            "channel_id": IT["AIMOST_IT_ADMIN_CHANNEL"], "command": f"/{executor.command_name(self.conn)} rollback {card['id']}"},
            token=IT["AIMOST_IT_ADMIN_BOT_TOKEN"]).get("text") or ""
        self.assertIn("dry run ready", text)
        deadline = time.time() + timeout
        while time.time() < deadline:
            fresh = [p for p in self.log_posts() if executor.CONFIRM in (p.get("props") or {}) and p["id"] not in seen]
            if fresh:
                break
            time.sleep(0.3)
        else:
            raise AssertionError("no rollback confirmation post")
        self.press(fresh[0])
        while time.time() < deadline:
            msg = self.as_owner("GET", f"/posts/{fresh[0]['id']}")["message"]
            if "✅ done" in msg or "❌" in msg:
                return msg
            time.sleep(0.3)
        raise AssertionError("the rollback card never reported")

    def whole(self, b, new):
        """The rename kept everything the bot had: the same id on the new login, the token, the membership, the
        preference, the owner, the description."""
        u = self.as_owner("GET", f"/users/{b['id']}")
        self.assertEqual(u["username"], new)
        self.assertEqual(self.as_owner("GET", f"/bots/{b['id']}?include_deleted=true")["description"], "it " + b["old"])
        self.assertEqual(self.as_owner("GET", f"/channels/{self.ch}/members/{b['id']}")["user_id"], b["id"], "membership kept")
        self.assertEqual(mattermost.api(self.conn, "GET", f"/users/{b['id']}/preferences/aimost/name/hb", token=b["tok"])["value"],
                         "alive", "the preference stays")
        with self.assertRaises(mattermost.HTTPError) as e:
            self.as_owner("GET", f"/users/username/{b['old']}")
        self.assertEqual(e.exception.code, 404, "the old login is free at once")


class BotRename(RenameChain):
    def test_rename_on_a_real_server(self):
        a = self.bot(f"owner-a{self.sfx}")
        new = f"owner-b{self.sfx}"
        self.assertEqual(self.answers(a)["username"], a["old"])
        mention = self.as_owner("POST", "/posts", {"channel_id": self.ch, "message": f"hello @{a['old']} please"})
        out = {}

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            out["rc"] = cli_bot.main(["rename", f"a{self.sfx}", f"b{self.sfx}", "--apply", "--via", "itworld"])
        out["print"] = buf.getvalue()
        self.assertEqual(out["rc"], 0, out["print"])
        msg = self.pressed(a["old"])
        self.assertIn("✅ done 1 of 1", msg)
        me = self.answers(a)
        self.assertEqual((me["id"], me["username"]), (a["id"], new), "the old token answers the new login")
        self.whole(a, new)
        self.assertEqual(self.as_owner("GET", f"/posts/{mention['id']}")["message"], f"hello @{a['old']} please",
                         "the old mention keeps its text")
        self.assertEqual(self.as_owner("GET", f"/bots/{a['id']}")["display_name"], new, "the display name followed")
        self.assertEqual(self.as_owner("GET", f"/users/username/{new}")["id"], a["id"])

        # a taken target is refused by the dry run and nothing moves; the same pair again is a refusal, not a patch
        b2 = self.bot(f"owner-c{self.sfx}")
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = cli_bot.main(["rename", f"c{self.sfx}", f"b{self.sfx}", "--apply", "--via", "itworld"])
        self.assertEqual(rc, 9, buf.getvalue() + err.getvalue())
        self.assertIn("the edge did not take the request — the name @" + new + " is taken", err.getvalue())
        self.assertNotIn("--local", buf.getvalue() + err.getvalue(), "no local step is advised after a refusal")
        self.assertEqual(self.as_owner("GET", f"/users/{b2['id']}")["username"], b2["old"])
        done = self.confirm_post(a["old"])  # the first request's card, done
        back = self.rollback(done)                         # the rollback press renames it back (admin spec)
        self.assertIn("✅ done 1 of 1", back)
        self.assertEqual(self.answers(a)["username"], a["old"], "the token answers the old login again")
        self.assertEqual(self.as_owner("GET", f"/bots/{a['id']}")["display_name"], a["old"])


class BotPrefixRename(RenameChain):
    def test_batch_on_a_real_server(self):
        old = f"zz{self.sfx}"
        rev, dep = self.bot(f"{old}-rev{self.sfx}"), self.bot(f"{old}-dep{self.sfx}")   # the targets stay taken for good: unique
        off = self.bot(f"{old}-off{self.sfx}", disabled=True)
        # another owner's bot under the same words stays where it is
        other = self.as_owner("POST", "/bots", {"username": f"{old}-x", "display_name": "x"})
        self.made.append(other["user_id"])
        self.as_owner("POST", f"/bots/{other['user_id']}/assign/{IT['AIMOST_IT_USER_ID_COLLEAGUE']}")
        out = {}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            out["rc"] = cli_bot.main(["rename", "--all", old, "owner", "--apply", "--via", "itworld"])
        self.assertEqual(out["rc"], 0, buf.getvalue())
        msg = self.pressed(f"{old}-rev{self.sfx}")
        self.assertIn("✅ done 3 of 3", msg)
        for b, role in ((rev, "rev"), (dep, "dep")):
            new = f"owner-{role}{self.sfx}"
            self.assertEqual(self.answers(b)["username"], new, "the token answers the new login")
            self.assertEqual(self.answers(b)["id"], b["id"])
            self.whole(b, new)
        off_user = self.as_owner("GET", f"/users/{off['id']}")
        self.assertEqual(off_user["username"], f"owner-off{self.sfx}", "the disabled bot is renamed")
        self.assertGreater(off_user["delete_at"], 0, "and left disabled")
        self.assertEqual(self.as_owner("GET", f"/channels/{self.ch}/members/{off['id']}")["user_id"], off["id"])
        self.assertEqual(self.as_owner("GET", f"/users/{other['user_id']}")["username"], f"{old}-x", "a foreign bot stays")
        back = self.rollback(self.confirm_post(f"{old}-rev{self.sfx}"))      # the rollback press moves the batch back
        self.assertIn("✅ done 3 of 3", back)
        for b in (rev, dep, off):
            self.assertEqual(self.answers(b)["username"] if b is not off else self.as_owner("GET", f"/users/{b['id']}")["username"],
                             b["old"], "back under the old prefix")


@requires_mattermost
@unittest.skipUnless(IT.get("AIMOST_IT_EDGE_BOT_ID"), "no edge on the stand — re-run tests/integration/edge-up.sh")
class BotRenameProbe(IsolatedTest):
    """What the server does when a bot's login changes (bot-rename design Q1–Q4, Q11). A probe, not a spec test: each
    step asserts the answer the server gave when the design recorded it, and prints it, so a different server version
    shows up as a failure with the new answer next to it. Run from `tests/`: the stand's Mattermost 12.1.0."""

    def setUp(self):
        super().setUp()
        self.admin = IT["AIMOST_IT_TOKEN_OWNER"]
        self.col, self.col_id = IT["AIMOST_IT_TOKEN_COLLEAGUE"], IT["AIMOST_IT_USER_ID_COLLEAGUE"]
        self.team, self.ch = IT["AIMOST_IT_TEAM_ID"], IT["AIMOST_IT_CHANNEL_AGENTS"]
        self.sfx = secrets.token_hex(3)
        self.made_bots, self.made_tokens = [], []
        self.addCleanup(self.cleanup)
        # the edge's own account is a human system_admin; a token of it is what the executor patches with
        self.edge = self.mint(IT["AIMOST_IT_EDGE_BOT_ID"])
        self.grant_manage_bots()

    # the answer as a client sees it: (status, parsed body), a refusal included
    def call(self, token, method, path, body=None):
        try:
            return 200, mattermost.api({"URL": IT["AIMOST_IT_URL"]}, method, path, body, token=token)
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw

    def note(self, what, code, body=None):
        text = json.dumps(body, ensure_ascii=False)[:150] if body is not None else ""
        print(f"[probe] {what}: {code} {text}")

    def cleanup(self):
        for uid in self.made_bots:
            self.call(self.admin, "POST", f"/bots/{uid}/disable")
        for uid in self.made_tokens:
            _, toks = self.call(self.admin, "GET", f"/users/{uid}/tokens")
            for t in toks if isinstance(toks, list) else []:
                if t.get("is_active") and t.get("description") == "probe":
                    self.call(self.admin, "POST", "/users/tokens/revoke", {"token_id": t["id"]})

    def grant_manage_bots(self):
        """A non-admin owner of bots: the stand's `system_user` role gets `manage_bots` (and `create_bot`, which making
        a bot needs on top of it) for the run, restored after."""
        _, role = self.call(self.admin, "GET", "/roles/name/system_user")
        had = list(role["permissions"])
        want = had + [p for p in ("manage_bots", "create_bot") if p not in had]
        if want != had:
            self.addCleanup(self.call, self.admin, "PUT", f"/roles/{role['id']}/patch", {"permissions": had})
            self.assertEqual(self.call(self.admin, "PUT", f"/roles/{role['id']}/patch", {"permissions": want})[0], 200)

    def mint(self, uid):
        code, t = self.call(self.admin, "POST", f"/users/{uid}/tokens", {"description": "probe"})
        self.assertEqual(code, 200, t)
        self.made_tokens.append(uid)
        return t["token"]

    def make_bot(self, token, name, **extra):
        code, bot = self.call(token, "POST", "/bots", {"username": name, "display_name": name, **extra})
        self.assertEqual(code, 200, bot)
        self.made_bots.append(bot["user_id"])
        return bot

    def join(self, uid):
        self.call(self.admin, "POST", f"/teams/{self.team}/members", {"team_id": self.team, "user_id": uid})
        self.assertIn(self.call(self.admin, "POST", f"/channels/{self.ch}/members", {"user_id": uid})[0], (200, 201))

    def mentions(self, uid):
        return self.call(self.admin, "GET", f"/channels/{self.ch}/members/{uid}")[1]["mention_count"]

    def post(self, text):
        return self.call(self.admin, "POST", "/posts", {"channel_id": self.ch, "message": text})[1]

    def test_rename_keeps_what_the_bot_has(self):
        """Q2, Q3: the patch passes, the id, token, preference, membership and sidebar stay, nothing is posted."""
        old, new = f"pr{self.sfx}-old", f"pr{self.sfx}-new"
        uid = self.make_bot(self.col, old, description="probe desc")["user_id"]
        tok = self.mint(uid)
        self.join(uid)
        self.assertEqual(self.call(tok, "PUT", f"/users/{uid}/preferences",
                                   [{"user_id": uid, "category": "aimost", "name": "hb", "value": "alive"}])[0], 200)
        mention = self.post(f"hello @{old} please")
        cats = f"/users/{uid}/teams/{self.team}/channels/categories"
        cats_before = self.call(tok, "GET", cats)[1]
        ids_before = set(self.call(self.admin, "GET", f"/channels/{self.ch}/posts?per_page=200")[1]["posts"])
        mentions_before = self.mentions(uid)

        code, body = self.call(self.edge, "PUT", f"/bots/{uid}", {"username": new, "display_name": new})
        self.note("rename by the edge", code, body)
        self.assertEqual(code, 200)
        self.assertEqual((body["user_id"], body["username"], body["display_name"], body["description"],
                          body["owner_id"]), (uid, new, new, "probe desc", self.col_id),
                         "the answer is the bot record: same id and owner, description untouched")

        posts = self.call(self.admin, "GET", f"/channels/{self.ch}/posts?per_page=200")[1]["posts"]
        fresh = [p["type"] for i, p in posts.items() if i not in ids_before]
        self.note("posts that appeared in the channel with the rename", len(fresh), fresh)
        self.assertEqual(fresh, [], "no system post, no 'changed username' line")
        self.assertEqual(self.call(self.admin, "GET", f"/posts/{mention['id']}")[1]["message"], f"hello @{old} please",
                         "the old mention keeps its text")
        self.assertEqual(self.mentions(uid), mentions_before, "the rename itself notified nobody")

        code, me = self.call(tok, "GET", "/users/me")
        self.note("the old token after the rename", code, me["username"])
        self.assertEqual((code, me["id"], me["username"]), (200, uid, new), "the token answers as the new login")
        self.assertEqual(self.call(self.admin, "GET", f"/users/username/{old}")[0], 404, "the old login is free at once")
        self.assertEqual(self.call(self.admin, "GET", f"/users/username/{new}")[1]["id"], uid)
        self.assertEqual(self.call(tok, "GET", f"/users/{uid}/preferences/aimost/name/hb")[1]["value"], "alive",
                         "the preference stays")
        self.assertEqual(self.call(self.admin, "GET", f"/channels/{self.ch}/members/{uid}")[0], 200,
                         "the channel membership stays")
        self.assertEqual(self.call(tok, "GET", cats)[1], cats_before, "the sidebar stays")
        live = [t for t in self.call(self.admin, "GET", f"/users/{uid}/tokens")[1] if t["is_active"]]
        self.assertEqual(len(live), 1, "no token was revoked or added")

        before = self.mentions(uid)
        self.post(f"@{old} after the rename")
        self.assertEqual(self.mentions(uid), before, "a new @<old> reaches nobody")
        self.post(f"@{new} after the rename")
        self.assertEqual(self.mentions(uid), before + 1, "a new @<new> reaches the bot")
        self.note("mentions: @old after / @new after", self.mentions(uid) - before, "only @new counted")

        # the same patch again is accepted and changes nothing; the bot's own session cannot make it
        self.assertEqual(self.call(self.edge, "PUT", f"/bots/{uid}", {"username": new})[0], 200)
        code, body = self.call(tok, "PUT", f"/bots/{uid}", {"username": new + "x"})
        self.note("the bot patches itself", code, body)
        self.assertEqual(code, 404)
        self.assertEqual(self.call(tok, "GET", "/users/me")[1]["username"], new)

    def test_taken_names_and_the_name_rule(self):
        """Q1: a taken name answers 400 `username_exists`, the deleted ones count too; and what else the server
        refuses (or half-applies)."""
        a = self.make_bot(self.col, f"pt{self.sfx}-a")["user_id"]
        _, gone = self.call(self.admin, "POST", "/users", {"username": f"pt{self.sfx}-gone", "password": "Passw0rd-it-gone",
                                                          "email": f"gone{self.sfx}@example.test"})
        self.assertEqual(self.call(self.admin, "PUT", f"/users/{gone['id']}/active", {"active": False})[0], 200)
        dead = self.make_bot(self.col, f"pt{self.sfx}-dead")["user_id"]
        self.call(self.admin, "POST", f"/bots/{dead}/disable")
        live = self.make_bot(self.col, f"pt{self.sfx}-live")["username"]

        def now():
            return self.call(self.admin, "GET", f"/bots/{a}")[1]["username"]

        start = now()
        for what, name in (("a person", "outsider"), ("a live bot", live), ("a deactivated person", gone["username"]),
                           ("a disabled bot", f"pt{self.sfx}-dead")):
            code, body = self.call(self.edge, "PUT", f"/bots/{a}", {"username": name})
            self.note("rename onto " + what, code, body)
            self.assertEqual((code, body["id"]), (400, "app.user.save.username_exists.app_error"), what)
            self.assertEqual(now(), start, "a taken name changed nothing")
            code, held = self.call(self.edge, "GET", f"/users/username/{name}")
            self.note("   the plan's lookup GET /users/username/<name>", code, held.get("delete_at") if code == 200 else "")
            self.assertEqual(code, 200, "the lookup the dry run makes finds it, deactivated or not: 404 means free")

        # the rule: 1 to 64 of a-z0-9._-, but a bot's address is `<login>@…`, so a dot may not lead, trail or double
        sfx = self.sfx
        for name in ((sfx + "a" * 58), "1" + sfx, "-" + sfx, sfx + "-", sfx + "_", f"{sfx}.b_c-d"):
            code, body = self.call(self.edge, "PUT", f"/bots/{a}", {"username": name})
            self.assertEqual(code, 200, (name, body))
            self.assertEqual(now(), name)
        for one in "abcdefghijklmnopqrstuvwxyz0123456789":       # names stay taken on the stand: take the first free one
            if self.call(self.edge, "PUT", f"/bots/{a}", {"username": one})[0] == 200:
                break
        self.assertEqual(len(now()), 1, "a one-character login")
        self.note("accepted shapes", 200, "1 and 64 chars, leading digit or dash, `.` `_` `-` inside")
        for what, name in (("trailing dot", "abc."), ("leading dot", ".abc"), ("dot only", "a."), ("double dot", "a..b"), ("65 chars", "a" * 65),
                           ("empty", ""), ("reserved all", "all"), ("reserved channel", "channel"),
                           ("reserved system", "system"), ("reserved matterbot", "matterbot")):
            before = now()
            code, body = self.call(self.edge, "PUT", f"/bots/{a}", {"username": name})
            self.note("rename to " + what, code, body["id"] if isinstance(body, dict) else body)
            self.assertEqual(code, 400, what)
            self.assertEqual(now(), before, what + " changed nothing")
        # an upper-case name is answered 400 and STILL applied, in lower case: the patch is not atomic
        code, body = self.call(self.edge, "PUT", f"/bots/{a}", {"username": f"PT-{sfx}Up"})
        self.note("rename to upper case", code, body["id"])
        self.assertEqual((code, body["id"]), (400, "model.bot.is_valid.username.app_error"))
        self.assertEqual(now(), f"pt-{sfx}up", "a refused patch left the lower-cased login behind")

    def test_foreign_bot_and_disabled_bot(self):
        """Q4: a non-admin with manage_bots on a bot it does not own; Q11: a disabled bot, listed and renamed."""
        base = f"pq{self.sfx}"
        mine = self.make_bot(self.col, f"{base}-mine")["user_id"]
        foreign = self.make_bot(IT["AIMOST_IT_TOKEN_OUTSIDER"], f"{base}-foreign")["user_id"]
        code, body = self.call(self.col, "PUT", f"/bots/{foreign}", {"username": f"{base}-fx"})
        self.note("manage_bots patches a bot of another person", code, body)
        self.assertEqual((code, body["id"]), (404, "store.sql_bot.get.missing.app_error"), "refused as if it did not exist")
        self.assertEqual(self.call(self.col, "GET", f"/bots/{foreign}")[0], 404)
        self.assertEqual(self.call(self.admin, "GET", f"/bots/{foreign}")[1]["username"], f"{base}-foreign",
                         "the foreign bot is untouched")
        code, body = self.call(self.col, "PUT", f"/bots/{mine}", {"username": f"{base}-m2"})
        self.note("manage_bots patches its own bot", code, body)
        self.assertEqual((code, body["username"], body["display_name"]), (200, f"{base}-m2", f"{base}-mine"),
                         "own bot: renamed, the display name stays when not sent")

        self.call(self.admin, "POST", f"/bots/{mine}/disable")
        listed = {}
        for who, tok in (("edge", self.edge), ("non-admin owner", self.col)):
            for q in ("", "?include_deleted=true"):
                found, page, code = False, 0, 200
                while True:                                     # the stand holds many bots: page like the edge will
                    code, lst = self.call(tok, "GET", f"/bots{q}{'&' if q else '?'}page={page}&per_page=200")
                    if code != 200 or not lst:
                        break
                    found, page = found or any(b["user_id"] == mine for b in lst), page + 1
                listed[(who, q)] = (code, found)
                self.note(f"GET /bots{q} paged as {who}: lists the disabled bot", *listed[(who, q)])
        self.assertEqual(listed[("edge", "")], (200, False), "disabled bots are left out by default")
        self.assertEqual(listed[("edge", "?include_deleted=true")], (200, True), "include_deleted lists them")
        for q in ("", "?include_deleted=true"):
            self.assertEqual(listed[("non-admin owner", q)], (403, False), "a non-admin cannot list bots at all")

        code, body = self.call(self.edge, "PUT", f"/bots/{mine}", {"username": f"{base}-e2"})
        self.note("the edge patches the disabled bot", code, body)
        self.assertEqual((code, body["username"]), (200, f"{base}-e2"))
        code, body = self.call(self.col, "PUT", f"/bots/{mine}", {"username": f"{base}-c2"})
        self.note("the non-admin owner patches the disabled bot", code, body)
        self.assertEqual((code, body["username"]), (200, f"{base}-c2"))
        user = self.call(self.admin, "GET", f"/users/{mine}")[1]
        self.note("the disabled bot afterwards", user["username"], {"delete_at": user["delete_at"]})
        self.assertEqual(user["username"], f"{base}-c2")
        self.assertGreater(user["delete_at"], 0, "the rename did not enable it")
        self.assertGreater(self.call(self.edge, "GET", f"/bots/{mine}?include_deleted=true")[1]["delete_at"], 0)
