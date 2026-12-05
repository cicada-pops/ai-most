"""The bundled ``claude`` adapter: Claude Code's session registry and transcripts. The mechanics are the dispatcher's
closed launch of today — ``claude --bg <owner flags> -n <role> [--settings s] --resume <id> [--model m] /inbox`` from the
session's own directory — moved behind the adapter interface."""

from __future__ import annotations

import json
import os
import threading
import time
from typing import List, Optional, Tuple

NAME = "claude"
MODEL_FLAG = "--model"
# Session commands the harness's tools print into the pane: they are not the owner typing (see ``turn_origin``).
LIFECYCLE = ("wake-up", "compact", "self-compact")


def find(name: str) -> Optional[str]:
    """The newest session whose latest title (the transcripts' custom title) is ``name``."""
    from .. import connections
    p = connections.newest_titled(name)
    return p.stem if p else None


def session_dir(sid: str) -> str:
    """Directory to resume in: ``--resume`` looks the session up in the project of the current directory."""
    from .. import dispatch
    p = dispatch.transcript_of(sid)
    if p:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                for _, line in zip(range(50), f):
                    if '"cwd"' in line:
                        try:
                            cwd = json.loads(line).get("cwd")
                        except ValueError:
                            continue
                        if cwd and os.path.isdir(cwd):
                            return cwd
        except OSError:
            pass
    return os.path.expanduser("~")


_snap: dict = {}
_snap_lock = threading.Lock()


def agents() -> Optional[list]:
    """``claude agents --json`` as one snapshot: kept ``AIMOST_LIVE_TTL_S`` seconds (10), so the roles of a pass cost one
    query and not one each. [] without Claude Code installed; None when the query did not answer (kept the same way)."""
    from .. import dispatch
    ttl = dispatch._env_f("AIMOST_LIVE_TTL_S", 10)
    with _snap_lock:
        key = dispatch.claude_bin()   # a snapshot is of one binary's answer
        if _snap.get("key") == key and time.monotonic() - _snap["t"] < ttl:
            return _snap["v"]
        v = dispatch.agents_list()
        _snap.update(key=key, t=time.monotonic(), v=v)
        return v


def live(name: str) -> Optional[str]:
    """``none`` | ``idle`` | ``busy`` | ``waiting`` from ``claude agents --json``; None when the query did not answer.
    ``busy`` is ``idle`` when the turn has ended or the transcript has been silent for ``AIMOST_BUSY_QUIET_S`` (120 s):
    the "busy" is then background work after the turn."""
    from .. import dispatch, turn_origin
    lst = agents()
    if lst is None:
        return None
    st = dispatch.status(lst, name)
    if st != "busy":
        return st
    sid = str((dispatch.live(lst, name) or [{}])[0].get("sessionId") or "")
    tp = dispatch.transcript_of(sid)
    age = int(time.time()) - int(tp.stat().st_mtime) if tp else 0
    if tp and turn_origin.turn_ended(str(tp)):
        dispatch.log(f"{name}: busy, but the turn has ended — waking by message")
        return "idle"
    if age >= dispatch._env_f("AIMOST_BUSY_QUIET_S", 120):
        dispatch.log(f"{name}: busy, but the transcript has been silent for {age} s — waking by message")
        return "idle"
    return st


def hint(name: str) -> str:
    return f"`claude -n {name}` in its directory, or `aimost wake add {name} --relaunch on`"


def wake(name: str, *, model: Optional[str], args: List[str], flags: dict, unread: int) -> Optional[Tuple[List[str], str]]:
    from .. import dispatch
    sid = find(name)
    if not sid:
        return None
    argv = [dispatch.claude_bin(), "--bg"] + [str(x) for x in flags.get("args") or []] + ["-n", name]
    if flags.get("settings"):
        argv += ["--settings", str(flags["settings"])]
    argv += ["--resume", sid] + [str(x) for x in args]
    if model:
        argv += [MODEL_FLAG, model]
    argv.append("/inbox")   # the bare wake word, the unread count does not ride in it
    return argv, session_dir(sid)
