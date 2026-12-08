"""Asking for an admin action from the owner's machine (admin spec). It is only ASKED here: there is no admin password or
token on this machine; the edge on the chat server executes after the confirmer's press.

The request is checked by the same rules as the edge's (``executor.validate`` — one source; the server's list of who may ask
is checked there). It is sent by the asking role's own bot — the role of this session (``AIMOST_ROLE`` or the session's
name), the same bot that asks the edge for a card: the bot writes the request post (props ``<prefix>_admin`` {action,
target, why, place}) into its direct message with the edge account (``EDGE_ACCOUNT``), where no person reads it, with
``place`` = {channel_id, root_id?} naming the role's channel and thread — the running chat turn's thread, else the
direct message of the bot and the connection's ``OWNER``, else ``--channel``/``--thread`` —, calls ``/agent admin <post id>``
there and deletes the request post once the edge has answered. The edge takes the origin — who asks — from the server:
the person who owns the bot. It answers with the request card's id and the id of the status line it posted into ``place``.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Optional, Tuple

from aimost import attest, connections, mattermost

from . import executor

REQUEST_TEXT = "🛠 admin request — the edge takes it"


class RequestError(Exception):
    def __init__(self, msg: str, code: int = 2):
        super().__init__(msg)
        self.code = code


def normalize(req) -> dict:
    """The form the edge checks, without an origin: the edge takes that from the server."""
    try:
        action, target = executor.validate(req, need_origin=False)
    except executor.Refused as e:
        raise RequestError(f"the form is wrong — {e}")
    return {"action": action, "target": target, "why": req["why"].strip()}


def first_bot_hint(role: str) -> str:
    return (f"a machine without a bot orders its first one in the chat: `/bot add {role or '<role>'} \"<purpose>\"`, "
            f"then `/bot-token <bot>` gives its token and `aimost bot add {role or '<role>'} --admit` admits it")


def asking_bot(conn: dict, role: Optional[str] = None) -> Tuple[str, str]:
    """``(role, token)`` of the asking role's own bot on ``conn``; ``RequestError`` (2) naming ``/bot add`` without one."""
    if role is None:
        from aimost import inbox
        role = inbox.session_name() or ""
    if not role:
        raise RequestError("no role name (not in a session and no AIMOST_ROLE): a request is sent by the asking role's "
                           "own bot — " + first_bot_hint(""))
    tok = connections.bot(conn, role)
    if not tok:
        raise RequestError(f"role {role} has no bot on connection {conn['NAME']}: a request is sent by the asking "
                           f"role's own bot — " + first_bot_hint(role))
    return role, tok


def _api(conn: dict, tok: str):
    return lambda method, path, body=None: mattermost.api(conn, method, path, body, token=tok)


def _place(conn: dict, api, me: str, role: str, channel: str, thread: str) -> dict:
    """The role's channel and thread the edge's status line goes into."""
    if thread:
        root = api("GET", f"/posts/{thread}")
        return {"channel_id": root["channel_id"], "root_id": root.get("root_id") or root["id"]}
    if channel:
        team = api("GET", f"/teams/name/{urllib.parse.quote(conn.get('TEAM', ''))}")["id"]
        return {"channel_id": api("GET", f"/teams/{team}/channels/name/{urllib.parse.quote(channel)}")["id"]}
    from aimost import activity
    turn = activity.turn(role) or {}
    if not turn.get("ended") and turn.get("via") == conn.get("NAME") and turn.get("root"):
        try:
            root = api("GET", f"/posts/{turn['root']}")
            return {"channel_id": root["channel_id"], "root_id": root.get("root_id") or root["id"]}
        except mattermost.HTTPError:
            pass
    owner = (conn.get("OWNER") or "").strip().lstrip("@")
    if not owner:
        raise RequestError(f"connection {conn['NAME']} has no OWNER — say where the status line goes: --channel or --thread")
    peer = api("GET", f"/users/username/{urllib.parse.quote(owner)}")["id"]
    return {"channel_id": api("POST", "/channels/direct", [me, peer])["id"]}


def send(conn: dict, req: dict, channel: str = "", thread: str = "", ids: bool = False, role: Optional[str] = None):
    """Post the request as the asking role's bot, call the command, delete the post. → a line for the operator, or with
    ``ids`` that line plus ``{"request": post id, "card": the request card the edge named, "status": its status line}``
    (each "" when the edge named none)."""
    req = normalize(req)
    role, tok = asking_bot(conn, role)
    api = _api(conn, tok)
    try:
        me = api("GET", "/users/me")["id"]
        edge = attest.resolve_edge(conn, api)
        if not edge:
            raise RequestError(f"connection {conn['NAME']} names no edge account the server knows (EDGE_ACCOUNT) — "
                               "`aimost setup`")
        place = _place(conn, api, me, role, channel, thread)
        dm = api("POST", "/channels/direct", [me, edge])["id"]
        team = api("GET", f"/teams/name/{urllib.parse.quote(conn.get('TEAM', ''))}")["id"]
        post = api("POST", "/posts", {"channel_id": dm, "message": REQUEST_TEXT,
                                      "props": {executor.REQ: dict(req, place=place), "agent": role}})
        try:
            r = api("POST", "/commands/execute", {"channel_id": dm, "team_id": team,
                                                  "command": f"/agent admin {post['id']}"}) or {}
        finally:
            try:
                api("DELETE", f"/posts/{post['id']}")      # the bot deletes its own request once the edge answered
            except (mattermost.HTTPError, OSError):
                pass
    except mattermost.HTTPError as e:
        raise RequestError(f"the chat answered {e.code}", 3)
    except OSError as e:
        raise RequestError(f"the chat is unreachable ({type(e).__name__})", 3)
    text = r.get("text") or NO_ANSWER
    line = f"admin: request {post['id']} by @{role}; edge: {text}"
    if not ids:
        return line
    card = re.search(r"request card ([a-z0-9]{26})", text)
    status = re.search(r"status line ([a-z0-9]{26})", text)
    return line, {"request": post["id"], "card": card.group(1) if card else "",
                  "status": status.group(1) if status else ""}


NO_ANSWER = "no answer from the edge"

# The edge's refusal text of a rename dry run → the exit code the local run of the same rename gives (status spec).
_REFUSED = re.compile(re.escape(executor.REFUSED_AS) + r"(.*)", re.S)
_CODES = ((9, re.compile(r"is taken|refused as a whole")),
          (10, re.compile(r"has no prefix to drop")),
          (7, re.compile(r"someone else's|carries no prefix|must keep the prefix|is not @\S+'s|of @\S+ is not ")),
          (10, re.compile(r"owns no bot|is retired")),
          (4, re.compile(r"is not a bot")))


def refusal(out: str) -> Optional[Tuple[int, str]]:
    """``(exit code, the reason)`` unless the edge answered a request with its dry run (``send`` returns the answer as a
    plain line), else None. Only the dry run is success: anything else is no step taken. Codes as the local rename
    gives them for a refusal: 9 a taken name, 7 not the asker's, 10 no bot to move, 4 a person's account, else 2; 3 for
    no answer at all."""
    out = out or ""
    if executor.DRY_RUN_READY in out:
        return None
    m = _REFUSED.search(out)
    if m:
        why = m.group(1).strip()
        return next((c for c, rx in _CODES if rx.search(why)), 2), why
    if NO_ANSWER in out:
        return 3, "the edge gave no answer — the edge may be older than this bridge, or down"
    return 2, "the edge's answer is not a dry run: " + out.split("edge: ", 1)[-1].strip()[:200]


def claim(conn: dict, card_id: str, role: Optional[str] = None) -> str:
    """``/agent admin claim <request card id>`` as the bot that asked: the response text reaches only this caller (admin
    spec: the held token of a confirmed self-create, once). Empty text — the edge did not answer."""
    role, tok = asking_bot(conn, role)
    api = _api(conn, tok)
    try:
        me = api("GET", "/users/me")["id"]
        edge = attest.resolve_edge(conn, api)
        if not edge:
            raise RequestError(f"connection {conn['NAME']} names no edge account the server knows (EDGE_ACCOUNT)")
        dm = api("POST", "/channels/direct", [me, edge])["id"]
        team = api("GET", f"/teams/name/{urllib.parse.quote(conn.get('TEAM', ''))}")["id"]
        r = api("POST", "/commands/execute", {"channel_id": dm, "team_id": team,
                                              "command": f"/agent admin claim {card_id}"}) or {}
    except mattermost.HTTPError as e:
        raise RequestError(f"the chat answered {e.code}", 3)
    except OSError as e:
        raise RequestError(f"the chat is unreachable ({type(e).__name__})", 3)
    return r.get("text") or ""


def status(conn: dict, status_id: str, role: Optional[str] = None) -> dict:
    """The status line's props ``<prefix>_admin_status`` ({card, result, until}) as the asking bot reads them."""
    _, tok = asking_bot(conn, role)
    post = mattermost.api(conn, "GET", f"/posts/{status_id}", token=tok) or {}
    st = (post.get("props") or {}).get(executor.STATUS)
    return st if isinstance(st, dict) else {}


def bot_request(conn: dict, role_bot: str, owner: str, desc: str, channels, enable: bool, delete: bool = False,
                origin: Optional[str] = None, rename: Optional[str] = None,
                prefix_rename: Optional[Tuple[str, str]] = None, drop_prefix: bool = False) -> dict:
    """The request ``aimost bot add``/``rm`` sends without an admin token: create a role's bot, enable a disabled one,
    or retire one, or rename one to the login ``rename`` (``drop_prefix``: removing its owner's prefix), or (``prefix_rename`` = old, new) move all of the owner's bots
    to another prefix — one request for the batch, which the edge derives from the server."""
    del origin                       # the edge takes who asks from the server: the bot owner of the asking bot
    if prefix_rename:
        old, new = prefix_rename
        return {"action": "bot-prefix-rename", "why": f"move the bots of {owner} from the prefix {old} to {new}",
                "target": {"owner": owner, "prefix": old, "new_prefix": new}}
    if rename:
        return {"action": "bot-rename", "why": f"rename the role bot {role_bot} to {rename}",
                "target": {"username": role_bot, "new_username": rename, **({"drop_prefix": True} if drop_prefix else {})}}
    if enable:
        return {"action": "bot-enable", "why": f"enable the role bot {role_bot}",
                "target": {"username": role_bot}}
    if delete:
        return {"action": "bot-delete", "why": f"retire the role bot {role_bot}",
                "target": {"username": role_bot}}
    return {"action": "bot-create", "why": f"role bot {role_bot}",
            "target": {"team": conn.get("TEAM", ""), "username": role_bot, "display_name": role_bot, "description": desc,
                       "owner": owner, "channels": list(channels)}}
