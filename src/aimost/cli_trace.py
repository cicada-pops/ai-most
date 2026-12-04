"""``aimost trace`` — why was a message not delivered or woken (status spec). Reads the decision log and the inbox files;
writes nothing."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import List

from . import paths, trace, trace_story

DAY_S = 24 * 3600


def _nothing(kind: str, log_files: bool, since_text: str, arg: str) -> str:
    if os.environ.get("AIMOST_TRACE") == "0":
        return ("nothing found: the log is off (AIMOST_TRACE=0 is set here; the bridge's own environment may differ)")
    if not log_files:
        return f"nothing found: the log is empty ({paths.trace_dir()} has no records yet)"
    if kind == "role":
        return f"nothing found: the log has no record in the last {since_text} for {arg}, and it has no inbox here"
    return f"nothing found: no record names this id ({arg})"


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(prog="aimost trace", description="Why was a message not delivered or woken: the story of a "
                                "post or thread id, or the recent decisions of a role, from the decision log.")
    p.add_argument("target", help="a role name, a post id or a thread id")
    p.add_argument("--since", help="90m, 6h, 2d, HH:MM or YYYY-MM-DD (a role: the last 24 h by default; an id: the whole log)")
    p.add_argument("--conn", help="only this connection (records without one stay)")
    p.add_argument("--limit", type=int, default=200, help="keep the newest N lines (default 200)")
    p.add_argument("--json", action="store_true", help="the matching records, one per line, as stored")
    p.add_argument("--as", dest="force", choices=["role", "id"], help="what the argument is, when it could be both")
    a = p.parse_args(argv)
    if a.limit < 1:
        print("aimost trace: --limit must be at least 1", file=sys.stderr)
        return 2
    now = time.time()
    try:
        since = trace_story.parse_since(a.since, now) if a.since else None
    except ValueError as e:
        print(f"aimost trace: {e}", file=sys.stderr)
        return 2
    recs = trace.read_all()
    try:
        kind = trace_story.resolve(a.target, recs, a.force)
    except trace_story.Ambiguous as e:
        print(f"aimost trace: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"aimost trace: {e}", file=sys.stderr)
        return 2
    if kind == "role":
        res = trace_story.role_view(a.target, recs, since if since is not None else now - DAY_S, now, a.limit, a.conn)
    else:
        res = trace_story.story(a.target, recs, now, since, a.limit, a.conn)
    if not res.found:
        print(_nothing(kind, bool(recs), a.since or "24 h", a.target))
        return 1
    if a.json:
        for r in res.records[-a.limit:]:
            print(json.dumps(trace_story.clean(r), ensure_ascii=False, separators=(",", ":")))
        return 0
    print("\n".join(res.lines))
    return 0
