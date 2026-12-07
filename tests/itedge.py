"""The edge account on the disposable server, for tests that stand in for a press: a record in the pressed post's thread,
authored by the real edge account (its token is in ``it.env``), with what the edge would have read from the server."""

from __future__ import annotations

import time
from typing import Optional

from itenv import IT

from aimost import attest
from aimost import mattermost as mm


def record(conn: dict, post_id: str, kind: str, user_id: str, at: Optional[int] = None, **fields) -> dict:
    tok = IT["AIMOST_IT_EDGE_TOKEN"]
    post = mm.api(conn, "GET", f"/posts/{post_id}", token=tok)
    rec = dict({"post": post_id, "kind": kind, "user_id": user_id, "by": "?", "at": at or int(time.time() * 1000),
                "hash": attest.text_hash(post.get("message") or ""), "author": post.get("user_id") or ""}, **fields)
    return mm.api(conn, "POST", "/posts", {"channel_id": post["channel_id"], "root_id": post.get("root_id") or post_id,
                                           "message": f"🔒 press recorded: {kind}", "props": {attest.PRESS: rec}}, token=tok)


def records_for_mark(conn: dict, post_id: str, key: str, value: dict) -> None:
    """The records a press behind the property ``key`` = ``value`` would have left (a ``done`` entry is a plugin's own)."""
    for name, m in value.items():
        if not isinstance(m, dict) or m.get("done"):
            continue
        if key == "aimost_answers":
            extra = {k: m[k] for k in ("option", "text") if k in m}
            record(conn, post_id, "answer", m.get("user_id") or "", m.get("at"), part=name, **extra)
        elif key == "aimost_waiting_drop":
            record(conn, post_id, "waiting-drop", m.get("user_id") or "", m.get("at"), q=name, asker=m.get("asker"))
        elif key == "aimost_waiting_snooze":
            record(conn, post_id, "waiting-snooze", m.get("user_id") or "", m.get("at"), key=name or m.get("value"),
                   value=m.get("value"), asker=m.get("asker"))
        elif key == "aimost_discuss":
            record(conn, post_id, "discuss", name, m.get("at"))
