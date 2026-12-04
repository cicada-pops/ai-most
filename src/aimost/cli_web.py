"""``aimost web`` — the read-only viewer on the loopback address (status spec). See ``aimost.web``."""

from __future__ import annotations

import argparse
import secrets
import sys
from typing import List

from . import web


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(prog="aimost web", description="A read-only viewer of the decision log, the roles and the "
                                "bridge's logs, on a loopback address. It writes nothing.")
    p.add_argument("--port", type=int, default=8731, help="the port (default 8731)")
    p.add_argument("--bind", default="127.0.0.1", help="a loopback address only: 127.0.0.1 (default) or ::1")
    p.add_argument("--token", action="store_true",
                   help="require a one-off token (printed in the address; kept in a cookie): for a machine other people log in to")
    a = p.parse_args(argv)
    if not 0 <= a.port <= 65535:
        print("aimost web: --port must be 0-65535", file=sys.stderr)
        return 2
    try:
        srv = web.make_server(a.bind, a.port, token=secrets.token_urlsafe(18) if a.token else None)
    except ValueError as e:
        print(f"aimost web: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"aimost web: cannot listen on {a.bind}:{a.port} ({e})", file=sys.stderr)
        return 1
    host, port = srv.server_address[0], srv.server_address[1]
    host = f"[{host}]" if ":" in host else host
    print(f"aimost web: http://{host}:{port}/" + (f"?token={srv.token}" if srv.token else "") + "  (Ctrl-C stops it)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
