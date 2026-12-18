import base64
import hashlib
import hmac
import json
import os
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import server

ISSUER, AUDIENCE, SECRET = "https://idp.example.test", "example-mcp", "test-secret-at-least-32-bytes-long!!"
ENV = {"MCP_JWT_ISSUER": ISSUER, "MCP_JWT_AUDIENCE": AUDIENCE, "MCP_JWT_HS256_SECRET": SECRET}


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_token(scope="echo:use profile:read", sub="alice", alg="HS256", secret=SECRET, **overrides) -> str:
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": sub, "scope": scope, "exp": int(time.time()) + 300}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    head = b64(json.dumps({"alg": alg, "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    sig = b64(hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()) if alg == "HS256" else ""
    return f"{head}.{body}.{sig}"


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        patcher = mock.patch.dict(os.environ, ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        quiet = mock.patch.object(server, "audit")
        self.audit = quiet.start()
        self.addCleanup(quiet.stop)

    def post(self, body: dict, token: str | None = None):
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
        return self.post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                         make_token() if token is None else token)

    # ------------------------------------------------------------ identity

    def test_health_needs_no_auth(self):
        with urllib.request.urlopen(self.base + "/health") as r:
            self.assertEqual(json.load(r), {"status": "ok"})

    def test_missing_token_is_challenged(self):
        code, _, headers = self.post({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(code, 401)
        self.assertIn("Bearer", headers["WWW-Authenticate"])

    def test_bad_tokens_are_rejected(self):
        bad = {
            "wrong signature": make_token(secret="another-secret-of-sufficient-length!!"),
            "wrong audience": make_token(aud="some-other-api"),
            "wrong issuer": make_token(iss="https://evil.example"),
            "expired": make_token(exp=int(time.time()) - 3600),
            "no signature (alg none)": make_token(alg="none"),
            "not a JWT": "abc",
        }
        for why, token in bad.items():
            with self.subTest(why):
                code, body, headers = self.rpc("tools/list", token=token)
                self.assertEqual(code, 401)
                self.assertEqual(body["error"], "invalid_token")
                self.assertIn('error="invalid_token"', headers["WWW-Authenticate"])

    def test_fails_closed_without_configuration(self):
        with mock.patch.dict(os.environ, {"MCP_JWT_HS256_SECRET": ""}):
            self.assertEqual(self.rpc("tools/list")[0], 401)

    def test_audience_may_be_a_list(self):
        self.assertEqual(self.rpc("tools/list", token=make_token(aud=["other", AUDIENCE]))[0], 200)

    # -------------------------------------------------------------- scopes

    def test_tools_list_shows_only_permitted_tools(self):
        _, body, _ = self.rpc("tools/list", token=make_token(scope="echo:use"))
        self.assertEqual([t["name"] for t in body["result"]["tools"]], ["echo"])

    def test_tool_without_scope_gets_insufficient_scope(self):
        code, body, headers = self.rpc("tools/call", {"name": "whoami"}, token=make_token(scope="echo:use"))
        self.assertEqual((code, body["error"]), (403, "insufficient_scope"))
        self.assertIn('scope="profile:read"', headers["WWW-Authenticate"])
        self.audit.assert_called_once()
        self.assertFalse(self.audit.call_args.args[2])

    def test_tools_act_for_the_user_in_the_token(self):
        _, body, _ = self.rpc("tools/call", {"name": "whoami"}, token=make_token(sub="bob"))
        self.assertEqual(json.loads(body["result"]["content"][0]["text"])["user"], "bob")
        _, body, _ = self.rpc("tools/call", {"name": "echo", "arguments": {"message": "hi"}})
        self.assertEqual(body["result"], {"content": [{"type": "text", "text": "hi"}], "isError": False})

    def test_scp_claim_is_accepted(self):  # some IdPs put scopes in "scp"
        token = make_token(scope=None, scp=["echo:use"])
        _, body, _ = self.rpc("tools/list", token=token)
        self.assertEqual([t["name"] for t in body["result"]["tools"]], ["echo"])

    # ------------------------------------------------------------ protocol

    def test_initialize_negotiates_the_version(self):
        _, body, _ = self.rpc("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(body["result"]["protocolVersion"], "2025-06-18")
        _, body, _ = self.rpc("initialize", {"protocolVersion": "1999-01-01"})
        self.assertEqual(body["result"]["protocolVersion"], server.SUPPORTED_VERSIONS[0])

    def test_notifications_get_202(self):
        code, body, _ = self.post({"jsonrpc": "2.0", "method": "notifications/initialized"}, make_token())
        self.assertEqual((code, body), (202, None))

    def test_unknown_tool_and_method(self):
        self.assertEqual(self.rpc("tools/call", {"name": "x"})[1]["error"]["code"], -32602)
        self.assertEqual(self.rpc("nope")[1]["error"]["code"], -32601)


try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:  # the production path needs `pip install "pyjwt[crypto]"`
    jwt = None


@unittest.skipIf(jwt is None, "PyJWT with cryptography is not installed")
class JwksTests(unittest.TestCase):
    """The production path: RS256 tokens checked against the IdP's published keys."""

    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        jwks = json.dumps({"keys": [{**jwk, "kid": "k1", "use": "sig", "alg": "RS256"}]}).encode()

        class Keys(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(jwks)

            def log_message(self, *args):
                pass

        cls.idp = ThreadingHTTPServer(("127.0.0.1", 0), Keys)
        threading.Thread(target=cls.idp.serve_forever, daemon=True).start()
        cls.env = {"MCP_JWT_ISSUER": ISSUER, "MCP_JWT_AUDIENCE": AUDIENCE, "MCP_JWT_HS256_SECRET": "",
                   "MCP_JWKS_URL": f"http://127.0.0.1:{cls.idp.server_address[1]}/jwks.json"}

    @classmethod
    def tearDownClass(cls):
        cls.idp.shutdown()

    def token(self, **overrides):
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "carol", "scope": "echo:use", "exp": int(time.time()) + 300}
        return jwt.encode({**claims, **overrides}, self.key, algorithm="RS256", headers={"kid": "k1"})

    def test_rs256_token_from_the_idp(self):
        with mock.patch.dict(os.environ, self.env):
            caller = server.verify_token(self.token())
        self.assertEqual((caller["sub"], caller["scopes"]), ("carol", {"echo:use"}))

    def test_rs256_token_for_another_audience(self):
        with mock.patch.dict(os.environ, self.env), self.assertRaises(server.InvalidToken):
            server.verify_token(self.token(aud="other"))


if __name__ == "__main__":
    unittest.main()
