"""``aimost api`` against a fake HTTP server (spec: extensions, a tool calls an allowed plugin's routes)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import IsolatedTest

from aimost import cli_api, paths

TOKEN = "tok-ops-SECRET"


class Fake:
    """A server that records every request and answers by a table of ``path → (status, body)``."""

    def __init__(self):
        self.requests = []
        self.answers = {}
        self.delay = 0.0
        outer = self

        class H(BaseHTTPRequestHandler):
            def handle_any(self):
                n = int(self.headers.get("Content-Length") or 0)
                outer.requests.append({"method": self.command, "path": self.path, "auth": self.headers.get("Authorization"),
                                       "ctype": self.headers.get("Content-Type"), "body": self.rfile.read(n)})
                if outer.delay:
                    time.sleep(outer.delay)
                status, body = outer.answers.get(self.path, (200, b"{}"))
                try:
                    self.send_response(status)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = handle_any

            def log_message(self, *a):
                pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Api(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.fake = Fake()
        self.addCleanup(self.fake.close)
        c = paths.config_dir()
        (c / "connections").mkdir(parents=True)
        (c / "connections" / "t.env").write_text(f"URL={self.fake.url}\nOWNER=owner\nTEAM=t\nSESSIONS=ops,nobot\n")
        (c / "bots" / "t").mkdir(parents=True)
        (c / "bots" / "t" / "ops").write_text(TOKEN + "\n")
        (c / "api-plugins").write_text("# allowed\n\nai-playbooks\n")
        import os
        os.environ["AIMOST_ROLE"] = "ops"

    def run_api(self, *args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        old = sys.stdin
        sys.stdin = io.StringIO(stdin)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli_api.main(list(args))
        finally:
            sys.stdin = old
        self.assertNotIn(TOKEN, out.getvalue() + err.getvalue())
        return rc, out.getvalue(), err.getvalue()

    def test_allowed_get(self):
        self.fake.answers["/plugins/ai-playbooks/playbooks"] = (200, b'{"items":[1]}')
        rc, out, err = self.run_api("GET", "/plugins/ai-playbooks/playbooks")
        self.assertEqual((rc, out), (0, '{"items":[1]}'), err)
        (r,) = self.fake.requests
        self.assertEqual((r["method"], r["auth"], r["body"]), ("GET", "Bearer " + TOKEN, b""))

    def test_query_of_an_allowed_route_is_kept(self):
        rc, _, err = self.run_api("get", "/plugins/ai-playbooks/x?a=1&b=2")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.fake.requests[0]["path"], "/plugins/ai-playbooks/x?a=1&b=2")

    def test_refused_before_network(self):
        for path in ("/api/v4/users/me", "/plugins/ai-playbooks/../../api/v4/users/me", "/plugins/other/x",
                     "/plugins/ai-playbooks/%2e%2e/x", "/plugins/ai-playbooks/a%2Fb", "/plugins/ai-playbooks/a%5cb",
                     "/plugins/ai-playbooks/./x", "/plugins/ai-playbooks//x", "/plugins/ai-playbooks",
                     "/plugins/ai-playbooks/", "http://evil.test/plugins/ai-playbooks/x", "//evil.test/plugins/ai-playbooks/x",
                     "plugins/ai-playbooks/x", "/plugins/ai-playbooks/x#/../../api", "/plugins/ai-playbooks/x\\..\\y",
                     "/plugins/ai-playbooks/x y", "/plugins/ai-playbooks/x\n/api", "/plugins/ai-playbooks/%2E%2E/x",
                     "/plugins/ai-playbooks/x?next=/../../api/v4/users/me#frag", "/plugins/%61i-playbooks/x"):
            rc, out, err = self.run_api("GET", path)
            self.assertEqual((rc, out), (3, ""), (path, err))
            self.assertTrue(err.strip(), path)
        self.assertEqual(self.fake.requests, [])

    def test_missing_or_unreadable_allow_list_allows_nothing(self):
        (paths.config_dir() / "api-plugins").unlink()
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x")[0], 3)
        (paths.config_dir() / "api-plugins").mkdir()
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x")[0], 3)
        self.assertEqual(self.fake.requests, [])

    def test_no_role_no_bot_not_admitted(self):
        import os
        os.environ["AIMOST_ROLE"] = "nobot"
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x")[0], 3)
        os.environ["AIMOST_ROLE"] = "stranger"
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x")[0], 3)
        os.environ["AIMOST_ROLE"] = "ops"
        self.assertEqual(self.run_api("--via", "nope", "GET", "/plugins/ai-playbooks/x")[0], 3)
        del os.environ["AIMOST_ROLE"]
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x")[0], 3)
        self.assertEqual(self.fake.requests, [])

    def test_via_names_the_connection(self):
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/x", "--via", "t")[0], 0)

    def test_status_codes(self):
        self.fake.answers["/plugins/ai-playbooks/a"] = (404, b'{"error":"gone"}')
        self.fake.answers["/plugins/ai-playbooks/b"] = (500, b"boom")
        self.fake.answers["/plugins/ai-playbooks/r"] = (302, b"")
        rc, out, err = self.run_api("GET", "/plugins/ai-playbooks/a")
        self.assertEqual((rc, out), (1, '{"error":"gone"}'))
        self.assertIn("404", err)
        rc, out, err = self.run_api("GET", "/plugins/ai-playbooks/b")
        self.assertEqual(rc, 2)
        self.assertIn("500", err)
        self.assertEqual(self.run_api("GET", "/plugins/ai-playbooks/r")[0], 2)
        self.fake.delay = 0.6
        rc, out, err = self.run_api("GET", "/plugins/ai-playbooks/slow", "--timeout", "0.2")
        self.assertEqual(rc, 2, err)
        self.assertIn("timeout", err)

    def test_network_error_is_2(self):
        self.fake.close()
        rc, _, err = self.run_api("GET", "/plugins/ai-playbooks/x")
        self.assertEqual(rc, 2, err)
        self.fake.srv = type("S", (), {"shutdown": lambda s: None, "server_close": lambda s: None})()

    def test_data_json_and_text(self):
        rc, _, err = self.run_api("POST", "/plugins/ai-playbooks/p", "--data", "-", stdin='{"a": 1}')
        self.assertEqual(rc, 0, err)
        r = self.fake.requests[-1]
        self.assertEqual((r["method"], r["ctype"], json.loads(r["body"])), ("POST", "application/json", {"a": 1}))
        self.run_api("PUT", "/plugins/ai-playbooks/p", "--data", "-", stdin="plain words")
        r = self.fake.requests[-1]
        self.assertEqual((r["ctype"], r["body"]), ("text/plain; charset=utf-8", b"plain words"))
        self.run_api("DELETE", "/plugins/ai-playbooks/p")
        self.assertEqual((self.fake.requests[-1]["body"], self.fake.requests[-1]["method"]), (b"", "DELETE"))

    def test_usage(self):
        for args in ((), ("GET",), ("FETCH", "/plugins/ai-playbooks/x"), ("GET", "/plugins/ai-playbooks/x", "--data", "x"),
                     ("GET", "/plugins/ai-playbooks/x", "--timeout", "soon"), ("GET", "/plugins/ai-playbooks/x", "--timeout", "0"),
                     ("GET", "/plugins/ai-playbooks/x", "--what"), ("GET", "/plugins/ai-playbooks/x", "extra")):
            self.assertEqual(self.run_api(*args)[0], 64, args)
        self.assertEqual(self.fake.requests, [])

    def test_command_is_listed(self):
        from aimost import cli
        self.assertIn("api", cli.commands())


if __name__ == "__main__":
    unittest.main()
