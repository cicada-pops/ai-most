"""``aimost web`` — a read-only viewer of the decision log and the inbox state (status spec: "``aimost web`` is a read-only
viewer on the loopback address", "The viewer shows roles, decisions and the services' logs").

Standard library only. Loopback only; ``GET`` and ``HEAD`` only; a ``Host`` header that is not the bound name and port is
refused (a page open in a browser can make the browser call ``localhost``). It writes no file of the state directory,
opens no connection to the chat server and runs no command taken from a request: the one command it runs is the journal
of the two core units, by fixed names. Everything shown is redacted again and escaped as text; the pages carry no script
and load no remote resource."""

from __future__ import annotations

import hashlib
import hmac
import html
import ipaddress
import re
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from . import dispatch, install, paths, trace, trace_story

LIVE_TTL_S = 15
LIVE_ASK_S = 2         # the viewer's own work (a query, a journal read) is bounded well under the request deadline
JOURNAL_S = 2
ROWS = 200
Q_MAX = 200            # characters of the search word; a longer one is refused
REQUEST_S = 5.0        # the whole request must arrive within this (a stalled or dribbling client is cut off); the server's own
#                        work after the request is read is not under it
MAX_CONNECTIONS = 32   # at once; a connection over it is closed unanswered
FILE_TAIL = 64 * 1024
REFRESH_S = 10
COOKIE = "aimost_web"
SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
CSP = "default-src 'none'; style-src 'unsafe-inline'"
CSS = ("body{font:14px/1.4 system-ui,sans-serif;margin:1.5em;color:#222;background:#fff}"
       "nav a{margin-right:1em}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:2px 8px;text-align:left;"
       "vertical-align:top}td.n{text-align:right}pre{background:#f6f6f6;padding:8px;overflow:auto;white-space:pre-wrap}"
       "form label{margin-right:1em}.dim{color:#777}")


def loopback(bind: str) -> str:
    """The address to bind, or ValueError: a loopback address (``127.0.0.0/8`` or ``::1``), ``localhost`` for 127.0.0.1."""
    text = "127.0.0.1" if bind == "localhost" else bind
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        raise ValueError(f"--bind {bind!r}: the viewer binds a loopback address only (127.0.0.1, ::1)") from None
    if not ip.is_loopback:
        raise ValueError(f"--bind {bind!r}: the viewer binds a loopback address only (127.0.0.1, ::1)")
    return str(ip)


# ── liveness: the dispatcher's own query, cached ──────────────────────────────────────────────────────────────────────
_live_lock = threading.Lock()
_live: Dict[str, object] = {"at": 0.0, "agents": None, "have": False}


def live_cache_clear() -> None:
    with _live_lock:
        _live.update(at=0.0, agents=None, have=False)


def _agents() -> Optional[list]:
    """``claude agents --json`` through the dispatcher's query, at most once per 15 s; None — it did not answer."""
    with _live_lock:
        now = time.time()
        if not _live["have"] or now - float(_live["at"]) >= LIVE_TTL_S:   # type: ignore[arg-type]
            _live.update(at=now, agents=dispatch.agents_list(timeout=LIVE_ASK_S), have=True)
        return _live["agents"]  # type: ignore[return-value]


def live_word(role: str, agents: Optional[list]) -> str:
    if agents is None:
        return "unknown"
    return "yes" if dispatch.live(agents, role) else "no"


# ── rendering ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def e(v: object) -> str:
    """A value on a page: redacted as the log is, then escaped as text."""
    return html.escape(trace.redact(str(v)), quote=True)


def page(title: str, body: str, refresh: bool = True) -> str:
    meta = f'<meta http-equiv="refresh" content="{REFRESH_S}">' if refresh else ""
    return ("<!doctype html><html><head><meta charset=\"utf-8\">" + meta + f"<title>aimost — {e(title)}</title>"
            f"<style>{CSS}</style></head><body><nav><a href=\"/\">roles</a><a href=\"/events\">events</a>"
            f"<a href=\"/logs\">logs</a></nav><h1>{e(title)}</h1>{body}</body></html>")


def _when(t: Optional[float], now: float) -> str:
    return e(trace_story._clock(t, now, seconds=True)) if t else "<span class=\"dim\">none</span>"


def _last_end(role: str, recs: List[dict], wake: Optional[float]) -> str:
    """How the last wake ended: the newest verdict of the role after it, else the pending check."""
    if not wake:
        return ""
    v = [r for r in recs if r.get("code") == "wake-verdict" and r.get("role") == role and trace_story._ts(r) >= wake]
    if v:
        d = v[-1].get("data") if isinstance(v[-1].get("data"), dict) else {}
        return f"{d.get('result', '')} ({d.get('seconds', '?')} s)"
    try:
        if (paths.inbox_dir() / f"{role}.verify").is_file():
            return "waiting for the check"
    except OSError:
        pass
    return ""


def roles_page(now: float) -> str:
    recs = trace.read_all()
    agents = _agents()
    rows = []
    for role in trace_story.inbox_roles():
        s = trace_story.present(role, recs)
        end = _last_end(role, recs, s["last_wake"])  # type: ignore[arg-type]
        rows.append(f"<tr><td>{e(role)}</td><td>{e(s['mode'])} <span class=\"dim\">({e(s['source'])})</span></td>"
                    f"<td class=\"n\">{e(s['unread'])}</td><td>{_when(s['last_event'], now)}</td>"  # type: ignore[arg-type]
                    f"<td>{_when(s['last_wake'], now)} {e(end)}</td><td>{e(live_word(role, agents))}</td></tr>")  # type: ignore[arg-type]
    if not rows:
        return page("roles", "<p>No inbox on this machine yet.</p>")
    head = "<tr><th>role</th><th>mode</th><th>unread</th><th>last event</th><th>last wake</th><th>live</th></tr>"
    return page("roles", f"<table>{head}{''.join(rows)}</table>")


def _first(q: Dict[str, List[str]], k: str) -> str:
    return (q.get(k) or [""])[0].strip()


class BadQuery(Exception):
    pass


def events_page(q: Dict[str, List[str]], now: float) -> str:
    f = {k: _first(q, k) for k in ("role", "code", "post", "thread", "since", "q")}
    try:
        since = trace_story.parse_since(f["since"], now) if f["since"] else None
    except ValueError as ex:
        raise BadQuery(str(ex)) from None
    recs = trace.select(trace.read_all(), role=f["role"] or None, post=f["post"] or None, thread=f["thread"] or None,
                        since=since)
    if f["code"]:
        recs = [r for r in recs if r.get("code") == f["code"]]
    if len(f["q"]) > Q_MAX:
        raise BadQuery(f"the search word is longer than {Q_MAX} characters")
    if f["q"]:
        needle = f["q"].lower()
        recs = [r for r in recs if needle in str(trace_story.clean(r)).lower()]
    recs.sort(key=trace_story._ts, reverse=True)
    form = ("<form method=\"get\" action=\"/events\">"
            + "".join(f'<label>{k} <input name="{k}" value="{e(f[k])}" size="{12 if k != "q" else 20}"></label>'
                      for k in ("role", "code", "post", "thread", "since", "q"))
            + "<button>filter</button></form>")
    rows = []
    for r in recs[:ROWS]:
        post = str(r.get("post") or "")
        link = f'<a href="/story/{e(post)}">{e(trace_story._short(post))}</a>' if post and SAFE_ID.match(post) else ""
        text = trace_story.detail(r)
        if r.get("preview"):
            text += f"  “{r['preview']}”"
        rows.append(f"<tr class=\"r\"><td>{_when(trace_story._ts(r), now)}</td><td>{e(r.get('src') or '')}</td>"
                    f"<td>{e(r.get('code') or '')}</td><td>{e(r.get('role') or '')}</td><td>{link}</td><td>{e(text)}</td></tr>")
    note = ""
    if not recs:
        note = ("<p>The log is off here (AIMOST_TRACE=0 is set).</p>" if _trace_off()
                else "<p>No decision matches.</p>")
    head = "<tr><th>time</th><th>from</th><th>code</th><th>role</th><th>post</th><th>what</th></tr>"
    table = f"<table>{head}{''.join(rows)}</table>" if rows else ""
    more = f"<p class=\"dim\">newest {ROWS} of {len(recs)}</p>" if len(recs) > ROWS else ""
    return page("events", form + note + table + more)


def _trace_off() -> bool:
    import os
    return os.environ.get("AIMOST_TRACE") == "0"


def story_page(ident: str, force: Optional[str], now: float) -> Optional[str]:
    recs = trace.read_all()
    try:
        kind = trace_story.resolve(ident, recs, force if force in ("role", "id") else None)
    except (trace_story.Ambiguous, ValueError) as ex:
        return page(ident, f"<p>{e(ex)}</p><p><a href=\"/story/{e(ident)}?as=role\">as a role</a> "
                           f"<a href=\"/story/{e(ident)}?as=id\">as an id</a></p>")
    res = trace_story.role_view(ident, recs, now - 24 * 3600, now) if kind == "role" else trace_story.story(ident, recs, now)
    if not res.found:
        return None
    return page(ident, "<pre>" + "\n".join(e(x) for x in res.lines) + "</pre>")


def _tail_file(path: Path) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - FILE_TAIL))
            raw = f.read()
    except OSError:
        return ""
    text = raw.decode("utf-8", "replace")
    return text.split("\n", 1)[1] if size > FILE_TAIL and "\n" in text else text


def logs_page() -> str:
    parts = []
    for unit in install.CORE_UNITS:   # fixed names: a request value never reaches the command
        argv = ["journalctl", "--user", "-u", unit, "-n", "200", "--no-pager", "-o", "short-iso"]
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=JOURNAL_S)
            out = r.stdout if r.returncode == 0 else f"(journalctl exited {r.returncode})"
        except FileNotFoundError:
            out = "(the journal is not available here: no journalctl)"
        except subprocess.TimeoutExpired:
            out = f"(the journal did not answer in {JOURNAL_S} s)"
        except OSError as ex:
            out = f"(the journal is not available: {ex.__class__.__name__})"
        parts.append(f"<h2>{e(unit)}</h2><pre>{e(out.rstrip())}</pre>")
    tail = _tail_file(paths.inbox_dir() / "dispatch.log")
    parts.append(f"<h2>dispatch.log</h2><pre>{e(tail.rstrip()) if tail else '(empty or missing)'}</pre>")
    return page("logs", "".join(parts))


# ── the server ─────────────────────────────────────────────────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):
    server_version = "aimost-web"
    protocol_version = "HTTP/1.1"

    def setup(self) -> None:
        self.timeout = REQUEST_S                 # per read; the timer below bounds the whole request
        super().setup()
        self._deadline = threading.Timer(REQUEST_S, self._expire, (self.request,))
        self._deadline.daemon = True
        self._deadline.start()

    @staticmethod
    def _expire(sock: socket.socket) -> None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def parse_request(self) -> bool:
        ok = super().parse_request()
        self._deadline.cancel()                  # the request is read: the deadline covered only that
        return ok

    def finish(self) -> None:
        self._deadline.cancel()
        super().finish()

    def log_message(self, *a: object) -> None:   # nothing is logged: the viewer leaves no trace of its own
        pass

    def _send(self, status: int, body: str = "", ctype: str = "text/html; charset=utf-8",
              extra: Optional[Dict[str, str]] = None) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("Connection", "close")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)
        self.close_connection = True

    def _text(self, status: int, msg: str, extra: Optional[Dict[str, str]] = None) -> None:
        self._send(status, page(f"{status}", f"<p>{e(msg)}</p>", refresh=False), extra=extra)

    def _allowed_host(self) -> bool:
        return (self.headers.get("Host") or "") in self.server.allowed_hosts  # type: ignore[attr-defined]

    def _token_ok(self, q: Dict[str, List[str]]) -> Tuple[bool, bool]:
        """(allowed, set the cookie)."""
        tok = self.server.token  # type: ignore[attr-defined]
        if not tok:
            return True, False
        given = _first(q, "token")
        if given and hmac.compare_digest(given.encode(), tok.encode()):
            return True, True
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and v and hmac.compare_digest(v.encode(), _cookie_value(tok).encode()):
                return True, False
        return False, False

    def _serve(self) -> None:
        if not self._allowed_host():
            return self._text(403, "This name is not the one the viewer is bound to.")
        if self.command not in ("GET", "HEAD"):
            return self._text(405, "The viewer is read-only: GET and HEAD only.", {"Allow": "GET, HEAD"})
        u = urlsplit(self.path)
        q = parse_qs(u.query, keep_blank_values=True)
        ok, setc = self._token_ok(q)
        if not ok:
            return self._text(401, "A token is required: open the address the command printed.")
        extra = {"Set-Cookie": f"{COOKIE}={_cookie_value(self.server.token)}; HttpOnly; SameSite=Strict; Path=/"} \
            if setc else None   # type: ignore[attr-defined]
        now = time.time()
        path = u.path
        try:
            if path == "/":
                return self._send(200, roles_page(now), extra=extra)
            if path == "/events":
                return self._send(200, events_page(q, now), extra=extra)
            if path == "/logs":
                return self._send(200, logs_page(), extra=extra)
            m = re.fullmatch(r"/story/([^/]+)", path)
            if m and SAFE_ID.match(m.group(1)):
                body = story_page(m.group(1), _first(q, "as") or None, now)
                if body is not None:
                    return self._send(200, body, extra=extra)
        except BadQuery as ex:
            return self._text(400, str(ex))
        except Exception as ex:   # a page that cannot be built is an answer, never a dead connection
            return self._text(500, f"the page could not be built ({ex.__class__.__name__})")
        self._text(404, "No such page.")

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _serve


def _cookie_value(token: str) -> str:
    return hashlib.sha256(("aimost-web:" + token).encode()).hexdigest()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    allowed_hosts: frozenset = frozenset()
    token: Optional[str] = None

    def __init__(self, *a: object, **kw: object) -> None:
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(*a, **kw)  # type: ignore[arg-type]

    def process_request(self, request: object, client_address: object) -> None:  # type: ignore[override]
        if not self._slots.acquire(blocking=False):
            return self.shutdown_request(request)   # no thread: the descriptor goes back at once
        try:
            super().process_request(request, client_address)  # type: ignore[arg-type]
        except BaseException:
            self._slots.release()
            raise

    def handle_error(self, request: object, client_address: object) -> None:  # type: ignore[override]
        if isinstance(sys.exc_info()[1], (ConnectionError, socket.timeout)):
            return   # a client that went away is no news
        super().handle_error(request, client_address)  # type: ignore[arg-type]

    def process_request_thread(self, request: object, client_address: object) -> None:  # type: ignore[override]
        try:
            super().process_request_thread(request, client_address)  # type: ignore[arg-type]
        finally:
            self._slots.release()


class Server6(Server):
    address_family = socket.AF_INET6


def make_server(bind: str, port: int, token: Optional[str] = None) -> Server:
    """A viewer bound to a loopback address; ValueError for any other. ``port`` 0 takes a free one."""
    addr = loopback(bind)
    srv = (Server6 if ":" in addr else Server)((addr, port), Handler)
    p = srv.server_address[1]
    host = f"[{addr}]" if ":" in addr else addr
    names = {f"{host}:{p}", f"localhost:{p}"}
    if addr == "::1":
        names.add(f"[::1]:{p}")
    srv.allowed_hosts = frozenset(names)
    srv.token = token or None
    return srv
