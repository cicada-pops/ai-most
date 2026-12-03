"""The per-connection context the bridge and question upkeep share: the connection's bots (admitted roles and the relay),
their user ids and usernames, the owner's id, the co-owners of a role, a user cache.

A bot whose token the server refuses as invalid (401/403 — a retired bot's file left behind) is skipped: a warning names
it, the role waits in ``dead``, the rest of the connection comes up (delivery spec). Any other probe failure is not
"dead" — it raises, the connection genuinely is not up and belongs in the retry queue.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
from pathlib import Path
from typing import Dict, Optional

from . import connections, mattermost, paths


def _wanted(conn: dict) -> set:
    relay = conn.get("RELAY", "").strip()
    return {n for n in connections.bots(conn) if n == relay or connections.admitted(conn, n)}


class OwnerGone(RuntimeError):
    """The owner remembered for ``OWNER`` is no longer on the server (404): the bridge cannot tell whose words are the
    owner's, and the login must not take the memory's place — another person may hold it."""


class OwnerNotTheirs(OwnerGone):
    """``OWNER`` answers a person made after the connection's bots, and nobody else can be named as their owner: that
    account cannot have made them, so the bridge stops as it did for a login that answers nobody."""


class Ctx:
    """The connection's bots (admitted roles and the relay), their user ids, the owner's id, small caches."""

    def __init__(self, conn: dict):
        self.c, self.name = conn, conn["NAME"]
        relay = conn.get("RELAY", "").strip()
        wanted = {n: t for n, t in connections.bots(conn).items() if n == relay or connections.admitted(conn, n)}
        self.wanted = set(wanted)          # remembered so a skipped role does not rebuild the context every call
        self.bots: Dict[str, str] = {}
        self.ids: Dict[str, str] = {}
        self.handle: Dict[str, str] = {}   # role → its bot's username (a role ``hash`` may post as ``@me-hash``)
        self.dead: Dict[str, str] = {}     # role → why its token was refused; the file is the owner's to remove
        for n, t in wanted.items():
            try:
                me = mattermost.api(conn, "GET", "/users/me", token=t)
            except urllib.error.HTTPError as e:
                if e.code not in (401, 403):
                    raise
                self.dead[n] = f"HTTP {e.code}"
                sys.stderr.write(f"aimost link: [{self.name}] {n}: the token is refused ({e}) — the role is skipped; "
                                 f"if its bot was retired, `aimost bot rm {n} --forget` removes the file here\n")
                sys.stderr.flush()
                continue
            self.bots[n] = t
            self.ids[n], self.handle[n] = me["id"], me.get("username") or n
        self.users: Dict[str, dict] = {}
        self.owner = self._find_owner() if self.bots and conn.get("OWNER") else None
        self.owner_login = self.user(self.owner).get("username") or conn.get("OWNER", "") if self.owner else ""
        self._owner_ids: Dict[str, set] = {}

    def _person_by_login(self, login: str) -> Optional[dict]:
        try:
            u = self.user_by_name(login)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        return None if u.get("is_bot") else u

    def _bots_owner(self) -> tuple:
        """(the owner, the age) of the connection's bots named under ``OWNER`` as the admin token of this machine reads
        them (``GET /bots/{id}``; shared bots — no prefix — left out). The owner is the one id that owns them, or None:
        no admin token, or the bots name none or several. The admin token's own holder is no owner candidate: bots made
        with it by the person who typed ``aimost bot add`` belong to that account, which says nothing about whose
        prefix they carry. The age is the earliest ``create_at`` among those bots (ms), or None when not read. A bot's
        own token reads no bot record (design Q13), so only the admin token can say."""
        from . import botadmin
        tok = botadmin.admin_token(self.c)
        if not tok:
            return None, None
        pre, found, born = self.c["OWNER"] + "-", set(), []
        for n, uid in self.ids.items():
            if not self.handle[n].startswith(pre):
                continue
            try:
                b = mattermost.api(self.c, "GET", f"/bots/{uid}?include_deleted=true", token=tok)
            except urllib.error.HTTPError:
                continue
            found.add(b.get("owner_id") or "")
            if isinstance(b.get("create_at"), int) and b["create_at"] > 0:
                born.append(b["create_at"])
        found.discard("")
        try:
            found.discard(mattermost.api(self.c, "GET", "/users/me", token=tok).get("id") or "")
        except urllib.error.HTTPError:
            pass
        return (found.pop() if len(found) == 1 else None), (min(born) if born else None)

    def _find_owner(self) -> str:
        """The owner's id. The id remembered for this ``OWNER`` login wins — the login may have changed on the server, or
        the old one may be another person's now; else the person ``OWNER`` names (remembered from then on) unless that
        account was made after the bots, which it cannot own; else the bots' owner as the admin token reads it; else
        ``OWNER``'s 404 raises, as before. Without a memory the person ``OWNER`` names keeps the place while it is older
        than the bots: another owner of the bots (an earlier admin's) is no reason to take it away."""
        login = self.c["OWNER"]
        mem = remembered_owner(self.c)
        if mem:
            try:
                if not self.user(mem).get("is_bot"):
                    return mem
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                raise OwnerGone(f"the owner remembered for OWNER={login} ({mem}) is not on the server any more")
        u = self._person_by_login(login)
        theirs, born = self._bots_owner()
        younger = bool(u and born and isinstance(u.get("create_at"), int) and u["create_at"] > born)
        if u and not younger:
            found = u["id"]
        elif theirs:
            found = theirs
        elif u:
            raise OwnerNotTheirs(f"OWNER={login} answers a person made after the connection's bots, who cannot be "
                                 f"their owner, and the admin token names no other")
        else:
            found = self.user_by_name(login)["id"]
        remember_owner(self.c, found)
        return found

    def api(self, method: str, path: str, body: object = None, who: Optional[str] = None):
        tok = self.bots[who] if who else next(iter(self.bots.values()))
        return mattermost.api(self.c, method, path, body, token=tok)

    def user(self, uid: str) -> dict:
        if uid not in self.users:
            self.users[uid] = self.api("GET", f"/users/{uid}")
        return self.users[uid]

    def user_by_name(self, login: str) -> dict:
        return self.api("GET", f"/users/username/{login}")

    def ids_of(self, logins) -> set:
        out = set()
        for login in logins or []:
            try:
                out.add(self.user_by_name(login)["id"])
            except Exception:
                pass
        return out

    def owner_ids(self, role: str) -> set:
        """The owner and the role's co-owners (CO_OWNERS) — chat ids."""
        if role not in self._owner_ids:
            self._owner_ids[role] = {self.owner} | self.ids_of(x for x in connections.owners(self.c, role)
                                                                if x != self.c.get("OWNER"))
        return self._owner_ids[role]

    def state(self, suffix: str) -> Path:
        return paths.link_state_dir() / f"{self.name}.{suffix}.json"

    def link(self, post_id: str) -> str:
        return self.c.get("URL", "").rstrip("/") + "/" + self.c.get("TEAM", "") + "/pl/" + str(post_id)


def _owner_file(conn: dict) -> Path:
    return paths.link_state_dir() / f"{conn['NAME']}.owner.json"


def remembered_owner(conn: dict) -> str:
    """The id the bridge resolved for this connection's ``OWNER`` login, or "" — a memory of another login is none."""
    try:
        m = json.loads(_owner_file(conn).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return m.get("id") or "" if isinstance(m, dict) and m.get("login") == conn.get("OWNER") else ""


def remember_owner(conn: dict, uid: str) -> None:
    f = _owner_file(conn)
    try:
        paths.private_dir(f.parent)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps({"login": conn.get("OWNER", ""), "id": uid}), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass        # a memory that cannot be kept only costs the next login change its by-id start


_ctx: Dict[tuple, Ctx] = {}


def context(conn: dict) -> Ctx:
    """Cached per connection and config location; rebuilt when either or its bots change (``aimost bot add``)."""
    key = (conn["NAME"], str(paths.config_dir()))
    c = _ctx.get(key)
    if c is None or c.c != conn or c.wanted != _wanted(conn):
        c = _ctx[key] = Ctx(conn)
    return c
