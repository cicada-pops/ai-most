"""The bundled ``claude`` adapter: Claude Code's session registry and transcripts. The mechanics are the dispatcher's
closed launch of today — ``claude --bg <owner flags> -n <role> [--settings s] --resume <id> [--model m] /inbox`` from the
session's own directory — moved behind the adapter interface."""

from __future__ import annotations

import json
import os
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


def live(name: str) -> Optional[str]:
    """``none`` | ``idle`` | ``busy`` | ``waiting`` from ``claude agents --json``; None when the query did not answer."""
    from .. import dispatch
    agents = dispatch.agents_list()
    return None if agents is None else dispatch.status(agents, name)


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
