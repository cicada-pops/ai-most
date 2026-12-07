"""A fake chat world for what the server attests: the owner ``ann`` (and the confirmer ``cathy``, and ``eve`` who is
nobody's), the role's bot, another bot that belongs to the same owner (the "rogue" session's), and the edge account
``edge`` — a bot here, as on a live installation. One connection ``t`` whose ``mattermost.api`` is the in-memory chat.

``press_record`` writes what the edge writes on a press (a post of the edge account in the pressed post's thread);
``claim`` writes what a bot may write by itself (the properties of its own post); ``confirmed`` builds a confirmation the
owner pressed: the post, the edge's record and the mark ``confirm.request`` would have saved."""

from __future__ import annotations

import json
import time
from typing import Optional, Sequence
from unittest import mock

import fakechat
import helpers  # noqa: F401  (sys.path)

from aimost import askstore, attest, confirm, connections, linkctx, paths, waiting
from aimost import mattermost as mm
from aimost.names import P

URL = "http://srv"


class ChatWorld:
    """Mixin for an ``IsolatedTest``: ``self.chat_world(role)`` builds the world and patches ``mattermost.api``."""

    def chat_world(self, role: str = "deployer", env: str = "EDGE_ACCOUNT=edge\n", remember_edge: bool = True) -> None:
        self.role = role
        self.chat = fakechat.Chat()
        self.team = self.chat.team("t")
        self.ann, self.cathy, self.eve = (self.chat.user(n) for n in ("ann", "cathy", "eve"))
        self.bot = self.chat.user("ann-" + role, bot=True, owner=self.ann)
        self.rogue = self.chat.user("ann-rogue", bot=True, owner=self.ann)
        self.edge = self.chat.edge
        self.dm = self.chat.channel(self.team, "ann__bot", "D", {self.ann, self.bot})
        cfg = paths.config_dir()
        (cfg / "connections").mkdir(parents=True)
        (cfg / "bots" / "t").mkdir(parents=True)
        (cfg / "connections" / "t.env").write_text(
            f"URL={URL}\nTEAM=t\nOWNER=ann\nSESSIONS={role},rogue\nCONFIRMERS=*:cathy\n{env}")
        (cfg / "bots" / "t" / role).write_text("tok-" + role)
        (cfg / "bots" / "t" / "rogue").write_text("tok-rogue")
        self.tok = {"tok-" + role: self.bot, "tok-rogue": self.rogue, "tok-edge": self.edge}
        for p in (mock.patch.object(mm, "api", self._api),):
            p.start()
            self.addCleanup(p.stop)
        linkctx._ctx.clear()
        attest.forget()
        self.addCleanup(linkctx._ctx.clear)
        self.addCleanup(attest.forget)
        self.addCleanup(waiting._ctx.clear)
        if remember_edge:
            attest.remember_edge(self.conn(), self.edge)

    def _api(self, conn, method, path, body=None, token=None, timeout=None):
        if token in self.tok:
            self.chat.me = self.tok[token]
        if self.api_hook:
            self.api_hook(method, path)
        return self.chat(method, path, body)

    api_hook = None

    def conn(self) -> dict:
        return connections.connections()["t"]

    # ── what a bot can write ─────────────────────────────────────────────────────────────────────────────────────────
    def question(self, parts: int = 1, to: Sequence[str] = (), props: Optional[dict] = None, channel: str = "",
                 registry: bool = True, q: str = "ask-1") -> str:
        """A question post of the role's bot and — what ``aimost post --ask`` writes next to it — the role's own record of
        it (``registry=False``: a post nobody asked)."""
        spec = {"parts": [{"title": f"p{i}", "text": "", "options": ["yes", "no"]} for i in range(1, parts + 1)]}
        if to:
            spec["to"] = list(to)
        pr = {"agent": self.role, P("question"): q, P("ask"): spec}
        pr.update(props or {})
        pid = self.chat.post(channel or self.dm, self.bot, "deploy?", props=pr)
        sink = (pr.get(P("ask")) or {}).get("sink")
        if registry:
            askstore.ask_record(self.role, {"q": q, "post": pid, "via": "t", "thread": pid, "at": 1, "title": "p1",
                                            "to": list(to) or ["ann"], "blocking": False, "state": "open",
                                            "hash": attest.text_hash("deploy?"),
                                            **({"sink": sink} if sink and not (props or {}).get("_no_sink") else {})})
        return pid

    def claim(self, pid: str, key: str, value: dict) -> dict:
        """A bot (or anyone with its token) patches its own post's properties — the server does not say who did."""
        post = self.chat.posts[pid]
        post["props"][key] = value
        post["update_at"] = post["update_at"] + 5
        return json.loads(json.dumps(post))

    # ── what the edge writes ─────────────────────────────────────────────────────────────────────────────────────────
    def press_record(self, pid: str, kind: str = "answer", uid: Optional[str] = None, author: Optional[str] = None,
                     created: Optional[int] = None, **fields) -> str:
        post = self.chat.posts[pid]
        uid = uid or self.ann
        rec = {"post": pid, "kind": kind, "user_id": uid, "by": self.chat.users[uid]["username"],
               "at": int(time.time() * 1000), "hash": attest.text_hash(post["message"]), "author": post["user_id"]}
        rec.update(fields)
        return self.chat.post(post["channel_id"], author or self.edge, "🔒 press recorded", root=post["root_id"] or pid,
                              props={attest.PRESS: rec}, at=created)

    def confirmed(self, cid: str, commands: Sequence[str] = (), merges: Sequence[str] = (), uid: Optional[str] = None,
                  author: Optional[str] = None, at: Optional[int] = None, answer: str = "yes", save: bool = True,
                  mark: Optional[dict] = None, role: Optional[str] = None, **override) -> dict:
        """A confirmation post of the role's bot, the edge's record of a press on it, and the mark ``request`` saves. The
        record carries what the edge reads from the server: the post's text without its rule line, the author, the block
        and the rule line. ``override`` changes record fields; ``mark`` changes the mark's."""
        spec = {"do": "deploy api", "why": "asked", "steps": ["one"], "keeps": "data", "rollback": "undo",
                "commands": list(commands), "merges": list(merges), "mrs": list(merges)}
        msg, _ = confirm.render_confirm_spec(cid, spec, [], self.role, "http://edge:1/action", {})
        pid = self.chat.post(self.dm, self.bot, msg, props={"agent": self.role, P("confirm_request"): cid})
        body, rule = confirm.split_rule(msg)
        uid = uid or self.ann
        block = confirm.commands_list(body)
        fields = dict(id=cid, answer=answer, block=block, rule=rule, hash=attest.text_hash(body),
                      buttons=[["yes", "✅ Confirm"], ["no", "❌ Cancel"]])
        fields.update(override)
        rid = self.press_record(pid, "confirm", uid=uid, author=author, created=at, **fields)
        self.chat.posts[pid]["message"] = confirm.confirm_done(msg, {"answer": answer, "by": "x"})
        row = {"id": cid, "action": "deploy api", "details": "one", "by": "ann", "at": time.time(), "used": False,
               "mrs": list(merges), "merges": list(merges), "commands": list(commands), "record": rid, "post": pid,
               "via": "t"}
        row.update(mark or {})
        if save:
            confirm.save(role or self.role, row)
        return {"post": pid, "record": rid, "mark": row}
