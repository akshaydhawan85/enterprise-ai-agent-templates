import base64
import csv
import hashlib
import hmac
import importlib.util
import inspect
import io
import json
import os
import sys
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import auth
import jobs
import server
import signed_links

ISSUER, AUDIENCE, SECRET = "https://idp.example.test", "support-export", "test-secret-at-least-32-bytes-long!!"
ENV = {"MCP_JWT_ISSUER": ISSUER, "MCP_JWT_AUDIENCE": AUDIENCE, "MCP_JWT_HS256_SECRET": SECRET, "MCP_JWKS_URL": ""}
ALL_SCOPES = "export:create export:read export:download"
LINK_SECRET = b"link-secret-for-tests-0123456789abcdef"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_token(sub="alice", scope=ALL_SCOPES, secret=SECRET, **overrides) -> str:
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": sub, "scope": scope, "exp": int(time.time()) + 300, **overrides}
    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    sig = b64(hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{sig}"


class AppTestCase(unittest.TestCase):
    """Runs the real HTTP server; each test gets a fresh app (store, worker, signer and a clock it controls)."""

    @classmethod
    def setUpClass(cls):
        cls.handler = server.make_handler(None)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), cls.handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        env = mock.patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        quiet = mock.patch.object(server, "audit")
        self.audit = quiet.start()
        self.addCleanup(quiet.stop)
        self.now = time.time()
        self.app = self.make_app()
        self.handler.app = self.app

    def make_app(self, source=jobs.synthetic_tickets):
        store = jobs.InMemoryJobStore()
        worker = jobs.ExportWorker(store, source=source, threads=1, step_delay=0)
        signer = signed_links.LinkSigner(LINK_SECRET, ttl_seconds=300, clock=lambda: self.now)
        return server.ExportApp(store=store, worker=worker, signer=signer, public_url=self.base)

    # ---------------------------------------------------------------- helpers

    def post(self, body: dict, token: str | None):
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(self.base + "/mcp", data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else None), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.load(e), e.headers

    def rpc(self, method, params=None, token=None):
        _, body, _ = self.post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                               make_token() if token is None else token)
        return body

    def call(self, tool, arguments=None, token=None) -> dict:
        return self.rpc("tools/call", {"name": tool, "arguments": arguments or {}}, token)["result"]

    def get(self, url: str, token: str | None = None):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def finished_export(self, token=None, filters=None) -> str:
        job_id = self.call("start_export", {"filters": filters or {}}, token)["structuredContent"]["job_id"]
        self.app.worker.join()
        return job_id

    def link_for(self, job_id, token=None) -> str:
        return self.call("get_download_link", {"job_id": job_id}, token)["_meta"]["download"]["url"]

    def last_download_audit(self) -> dict:
        calls = [c for c in self.audit.call_args_list if c.args[0] == "export.download"]
        return calls[-1].kwargs


class ProtocolAndUiTests(AppTestCase):
    def test_health_needs_no_auth(self):
        self.assertEqual(self.get(self.base + "/health")[0], 200)

    def test_bad_or_missing_tokens_are_refused(self):
        bad = {"missing": None, "wrong signature": make_token(secret="another-secret-of-sufficient-length!!"),
               "expired": make_token(exp=int(time.time()) - 3600), "wrong audience": make_token(aud="other-api")}
        for why, token in bad.items():
            with self.subTest(why):
                code, _, headers = self.post({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, token)
                self.assertEqual(code, 401)
                self.assertIn("Bearer", headers["WWW-Authenticate"])

    def test_initialize_advertises_the_apps_extension(self):
        result = self.rpc("initialize", {"protocolVersion": "2025-11-25"})["result"]
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertIn("resources", result["capabilities"])
        self.assertIn("io.modelcontextprotocol/ui", result["capabilities"]["extensions"])

    def test_tools_list_links_each_tool_to_its_ui_resource(self):
        tools = {t["name"]: t for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertEqual(set(tools), {"start_export", "get_export_status", "get_download_link"})
        for tool in tools.values():
            with self.subTest(tool["name"]):
                self.assertEqual(tool["_meta"]["ui"]["resourceUri"], "ui://support-export/export-status.html")
                self.assertTrue(tool["_meta"]["openai/outputTemplate"].startswith("ui://"))
                self.assertIn("outputSchema", tool)

    def test_download_link_tool_is_for_the_view_only(self):
        tools = {t["name"]: t["_meta"] for t in self.rpc("tools/list")["result"]["tools"]}
        self.assertEqual(tools["get_download_link"]["ui"]["visibility"], ["app"])
        self.assertEqual(tools["get_download_link"]["openai/visibility"], "private")
        self.assertEqual(tools["start_export"]["ui"]["visibility"], ["model", "app"])
        self.assertTrue(tools["start_export"]["openai/widgetAccessible"])

    def test_tools_list_shows_only_permitted_tools(self):
        tools = self.rpc("tools/list", token=make_token(scope="export:read"))["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["get_export_status"])

    def test_tool_without_scope_gets_insufficient_scope(self):
        code, body, headers = self.post({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                         "params": {"name": "start_export", "arguments": {}}},
                                        make_token(scope="export:read"))
        self.assertEqual((code, body["error"]), (403, "insufficient_scope"))
        self.assertIn('scope="export:create"', headers["WWW-Authenticate"])

    def test_ui_resource_is_served_as_an_mcp_app(self):
        contents = self.rpc("resources/read", {"uri": server.WIDGET_URI})["result"]["contents"]
        self.assertEqual(len(contents), 1)
        self.assertEqual(contents[0]["mimeType"], "text/html;profile=mcp-app")
        self.assertTrue(contents[0]["text"].startswith("<!DOCTYPE html>"))
        self.assertEqual(contents[0]["_meta"]["ui"]["csp"]["connectDomains"], [])

    def test_chatgpt_template_uses_its_own_mime_type(self):
        contents = self.rpc("resources/read", {"uri": server.OPENAI_WIDGET_URI})["result"]["contents"]
        self.assertEqual(contents[0]["mimeType"], "text/html+skybridge")
        self.assertEqual(contents[0]["text"], server.WIDGET_HTML)

    def test_every_linked_resource_exists_and_is_listed(self):
        listed = {r["uri"]: r["mimeType"] for r in self.rpc("resources/list")["result"]["resources"]}
        for tool in self.rpc("tools/list")["result"]["tools"]:
            for uri in (tool["_meta"]["ui"]["resourceUri"], tool["_meta"]["openai/outputTemplate"]):
                self.assertIn(uri, listed)
                self.assertIn("result", self.rpc("resources/read", {"uri": uri}))
        self.assertEqual(self.rpc("resources/read", {"uri": "ui://nope"})["error"]["code"], -32002)

    def test_widget_is_self_contained(self):
        html = server.WIDGET_HTML
        self.assertNotRegex(html, r"""(?:src|href)\s*=\s*["']?(?:https?:)?//""")  # no CDN or remote assets
        self.assertNotRegex(html, r"<script[^>]+src|<link\b|@import")
        self.assertNotRegex(html, r"\bfetch\(|XMLHttpRequest|WebSocket|EventSource")
        self.assertIn("http-equiv=\"Content-Security-Policy\"", html)
        self.assertIn("connect-src 'none'", html)

    def test_widget_treats_host_data_as_text(self):
        html = server.WIDGET_HTML
        self.assertNotRegex(html, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function")
        self.assertIn("event.source !== window.parent", html)  # ignores messages from anything but the host
        for message in ("ui/initialize", "ui/notifications/initialized", "ui/notifications/tool-result",
                        "ui/open-link", '"2026-01-26"'):
            self.assertIn(message, html)


class JobLifecycleTests(AppTestCase):
    def test_start_export_returns_a_job_id_and_structured_content(self):
        result = self.call("start_export", {"filters": {"status": ["open"]}})
        job = result["structuredContent"]
        self.assertFalse(result["isError"])
        self.assertRegex(job["job_id"], jobs.JOB_ID.pattern)
        self.assertEqual((job["status"], job["progress"], job["filters"]), ("queued", 0, {"status": ["open"]}))
        self.assertIn(job["job_id"], result["content"][0]["text"])  # text for hosts without MCP Apps

    def test_job_runs_in_the_background_and_reports_progress(self):
        gate = threading.Event()
        self.app = self.handler.app = self.make_app(source=lambda: (gate.wait(5), jobs.synthetic_tickets())[1])
        job_id = self.call("start_export")["structuredContent"]["job_id"]
        status = self.call("get_export_status", {"job_id": job_id})["structuredContent"]
        self.assertIn(status["status"], ("queued", "running"))
        self.assertFalse(status["download_ready"])
        gate.set()
        self.app.worker.join()
        result = self.call("get_export_status", {"job_id": job_id})
        done = result["structuredContent"]
        self.assertEqual((done["status"], done["progress"]), ("succeeded", 100))
        self.assertEqual(done["rows_done"], done["rows_total"])
        self.assertTrue(done["download_ready"])
        self.assertIn("finished", result["content"][0]["text"])

    def test_invalid_filters_are_refused(self):
        cases = {"unknown key": {"assignee": "x"}, "bad value": {"status": ["lost"]},
                 "not a list": {"priority": "high"}, "bad date": {"created_from": "soon"},
                 "reversed range": {"created_from": "2026-05-01", "created_to": "2026-04-01"}}
        for why, filters in cases.items():
            with self.subTest(why):
                result = self.call("start_export", {"filters": filters})
                self.assertTrue(result["isError"])
        self.assertIsNone(self.app.store.get("x" * 24))

    def test_bad_arguments_are_rejected(self):
        body = self.rpc("tools/call", {"name": "get_export_status", "arguments": {"job_id": "a" * 20, "extra": 1}})
        self.assertEqual(body["error"]["code"], -32602)
        self.assertTrue(self.call("get_export_status", {"job_id": "../../etc/passwd"})["isError"])

    def test_active_exports_are_limited_per_user(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        self.app = self.handler.app = self.make_app(source=lambda: (gate.wait(5), [])[1])
        for _ in range(server.MAX_ACTIVE_JOBS_PER_USER):
            self.assertFalse(self.call("start_export")["isError"])
        self.assertTrue(self.call("start_export")["isError"])
        self.assertFalse(self.call("start_export", token=make_token(sub="bob"))["isError"])  # bob has his own limit

    def test_failed_export_reports_the_error_without_internals(self):
        def broken():
            raise RuntimeError("internal detail that must not reach the model")
        self.app = self.handler.app = self.make_app(source=broken)
        job_id = self.finished_export()
        status = self.call("get_export_status", {"job_id": job_id})["structuredContent"]
        self.assertEqual(status["status"], "failed")
        self.assertEqual(status["error"], "export failed (RuntimeError)")
        self.assertNotIn("internal detail", json.dumps(status))

    def test_no_download_link_before_the_export_succeeds(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        self.app = self.handler.app = self.make_app(source=lambda: (gate.wait(5), [])[1])
        job_id = self.call("start_export")["structuredContent"]["job_id"]
        self.assertTrue(self.call("get_download_link", {"job_id": job_id})["isError"])

    def test_export_contains_only_matching_rows(self):
        filters = {"status": ["open", "pending"], "priority": ["urgent"], "created_from": "2026-03-01"}
        job_id = self.finished_export(filters=filters)
        code, data, _ = self.get(self.link_for(job_id))
        self.assertEqual(code, 200)
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        expected = [t for t in jobs.synthetic_tickets() if jobs.matches(t, jobs.validate_filters(filters))]
        self.assertEqual(len(rows), len(expected))
        self.assertTrue(rows and all(r["status"] in ("open", "pending") and r["priority"] == "urgent" for r in rows))


class IsolationTests(AppTestCase):
    def test_another_user_cannot_see_a_job(self):
        job_id = self.finished_export()
        theirs = self.call("get_export_status", {"job_id": job_id}, token=make_token(sub="bob"))
        missing = self.call("get_export_status", {"job_id": "z" * 24}, token=make_token(sub="bob"))
        self.assertTrue(theirs["isError"])
        self.assertNotIn("structuredContent", theirs)
        self.assertEqual(theirs["content"], missing["content"])  # no hint that the job exists

    def test_another_user_cannot_get_a_download_link(self):
        job_id = self.finished_export()
        result = self.call("get_download_link", {"job_id": job_id}, token=make_token(sub="bob"))
        self.assertTrue(result["isError"])
        self.assertNotIn("_meta", result)


class SignedLinkTests(AppTestCase):
    def test_valid_link_downloads_once(self):
        job_id = self.finished_export()
        url = self.link_for(job_id)
        code, data, headers = self.get(url)
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(data.decode().splitlines()[0], ",".join(jobs.COLUMNS))
        self.assertEqual(hashlib.sha256(data).hexdigest(), self.app.store.get(job_id).sha256)
        self.assertEqual(self.get(url)[0], 410)  # single use
        self.assertEqual(self.last_download_audit()["reason"], "used")

    def test_expired_link_is_refused(self):
        url = self.link_for(self.finished_export())
        self.now += 301
        self.assertEqual(self.get(url)[0], 410)
        self.assertEqual(self.last_download_audit()["reason"], "expired")

    def test_tampered_links_are_refused(self):
        job_id, other_job = self.finished_export(), self.finished_export()
        url = urllib.parse.urlsplit(self.link_for(job_id))
        params = dict(urllib.parse.parse_qsl(url.query))
        flipped = params["sig"][:-1] + ("A" if params["sig"][-1] != "A" else "B")
        variants = {
            "signature": {**params, "sig": flipped},
            "expiry pushed later": {**params, "exp": str(int(params["exp"]) + 60)},
            "nonce": {**params, "nonce": "x" * 22},
            "missing signature": {k: v for k, v in params.items() if k != "sig"},
        }
        for why, query in variants.items():
            with self.subTest(why):
                self.assertEqual(self.get(f"{self.base}{url.path}?{urllib.parse.urlencode(query)}")[0], 403)
        with self.subTest("same signature, another job of the same user"):
            self.assertEqual(self.get(f"{self.base}/downloads/{other_job}?{url.query}")[0], 403)
            self.assertEqual(self.last_download_audit()["reason"], "bad_signature")
        self.assertEqual(self.get(urllib.parse.urlunsplit(url))[0], 200)  # failed attempts did not spend it

    def test_link_signed_for_another_user_is_refused(self):
        job_id = self.finished_export()  # alice's job
        forged = self.app.signer.sign(job_id, "bob")  # even with the real key, bob's subject does not match
        code, _, _ = self.get(f"{self.base}/downloads/{job_id}?{urllib.parse.urlencode(forged)}")
        self.assertEqual(code, 403)
        self.assertEqual(self.last_download_audit()["reason"], "bad_signature")

    def test_link_presented_by_another_user_is_refused_and_not_spent(self):
        url = self.link_for(self.finished_export())
        self.assertEqual(self.get(url, token=make_token(sub="bob"))[0], 403)
        self.assertEqual(self.last_download_audit()["reason"], "wrong_user")
        self.assertEqual(self.get(url, token=make_token(sub="alice"))[0], 200)

    def test_unknown_job_and_overlong_expiry_are_refused(self):
        job_id = self.finished_export()
        exp, nonce = int(self.now) + 3600, "n" * 22  # correctly signed, but longer-lived than we ever issue
        sig = self.app.signer._signature(job_id, "alice", exp, nonce)
        self.assertEqual(self.get(f"{self.base}/downloads/{job_id}?exp={exp}&nonce={nonce}&sig={sig}")[0], 403)
        self.assertEqual(self.get(f"{self.base}/downloads/{'q' * 24}?exp=1&nonce=n&sig=s")[0], 403)
        self.assertEqual(self.last_download_audit()["reason"], "unknown_job")

    def test_link_uses_the_configured_base_url_and_stays_out_of_model_text(self):
        result = self.call("get_download_link", {"job_id": self.finished_export()})
        url = result["_meta"]["download"]["url"]
        self.assertTrue(url.startswith(self.base + "/downloads/"))
        self.assertNotIn(url, json.dumps(result["content"]) + json.dumps(result["structuredContent"]))
        self.assertTrue(result["structuredContent"]["single_use"])


class UnitTests(unittest.TestCase):
    def test_link_secret_comes_from_the_environment(self):
        self.assertEqual(signed_links.secret_from_env({"EXPORT_LINK_SECRET": "s" * 40}), b"s" * 40)
        with self.assertRaises(ValueError):
            signed_links.secret_from_env({"EXPORT_LINK_SECRET": "too-short"})
        with mock.patch("sys.stderr", io.StringIO()) as err:
            first, second = signed_links.secret_from_env({}), signed_links.secret_from_env({})
        self.assertEqual(len(first), 32)
        self.assertNotEqual(first, second)  # random per process, never a fixed default
        self.assertIn("development", err.getvalue())

    def test_signer_refuses_a_short_key(self):
        with self.assertRaises(ValueError):
            signed_links.LinkSigner(b"short")

    def test_csv_cells_cannot_become_formulas(self):
        self.assertEqual(jobs.csv_safe("=HYPERLINK(\"http://x\")"), "'=HYPERLINK(\"http://x\")")
        self.assertEqual(jobs.csv_safe("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(jobs.csv_safe("Refund not received"), "Refund not received")

    def test_store_hands_out_copies_and_drops_old_finished_jobs(self):
        now = [1000.0]
        store = jobs.InMemoryJobStore(max_age_seconds=60, clock=lambda: now[0])
        old = jobs.new_job("alice", {})
        store.add(old)
        store.get(old.id).status = "tampered"
        self.assertEqual(store.get(old.id).status, "queued")
        store.update(old.id, status="succeeded")
        now[0] += 120
        store.add(jobs.new_job("alice", {}))
        self.assertIsNone(store.get(old.id))

    def test_token_check_matches_the_mcp_server_template(self):
        original = Path(__file__).resolve().parent.parent / "mcp-server" / "server.py"
        if not original.exists():
            self.skipTest("copied without ../mcp-server")
        spec = importlib.util.spec_from_file_location("mcp_server_template", original)
        template = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = template  # inspect looks classes up through sys.modules
        self.addCleanup(sys.modules.pop, spec.name, None)
        spec.loader.exec_module(template)
        for name in ("InvalidToken", "_b64decode", "_check_claims", "_verify_hs256", "_verify_jwks", "verify_token"):
            with self.subTest(name):
                self.assertEqual(inspect.getsource(getattr(auth, name)), inspect.getsource(getattr(template, name)))
        self.assertEqual(auth.LEEWAY_SECONDS, template.LEEWAY_SECONDS)


if __name__ == "__main__":
    unittest.main()
