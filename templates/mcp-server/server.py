"""Minimal MCP server over streamable HTTP (JSON responses), with per-user tokens and per-tool scopes.

  GET  /health   liveness probe (no auth)
  POST /mcp      JSON-RPC 2.0: initialize, tools/list, tools/call

Every call to /mcp needs a JWT issued to the *user* for this server's audience. The server:
  - verifies signature, issuer, audience and expiry (401 if any fails),
  - lists only the tools the token's scopes allow,
  - refuses a tool the token has no scope for with 403 insufficient_scope, so clients can ask for more,
  - passes the caller's identity to the tool and writes one audit line per call.

Configure with environment variables (no configuration means every call is refused):
  MCP_JWT_ISSUER, MCP_JWT_AUDIENCE   required
  MCP_JWKS_URL                       production: RS256 keys from your IdP (needs `pip install "pyjwt[crypto]"`)
  MCP_JWT_HS256_SECRET               local development and tests only: shared-secret HS256, standard library
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SUPPORTED_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
LEEWAY_SECONDS = 30
MAX_BODY_BYTES = 1_000_000


# ----------------------------------------------------------------------- tools
# Each tool names the scope a caller needs. Tools receive the verified caller first.

def echo(caller: dict, message: str) -> str:
    return message


def whoami(caller: dict) -> str:
    return json.dumps({"user": caller["sub"], "scopes": sorted(caller["scopes"])})


TOOLS = {
    "echo": {
        "description": "Return the message that was sent.",
        "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
        "scope": "echo:use",
        "fn": echo,
    },
    "whoami": {
        "description": "Return the user this server is acting for and the scopes they granted.",
        "inputSchema": {"type": "object", "properties": {}},
        "scope": "profile:read",
        "fn": whoami,
    },
}


# ----------------------------------------------------------------------- tokens

class InvalidToken(Exception):
    pass


def _b64decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def _check_claims(claims: dict, issuer: str, audience: str) -> dict:
    now = time.time()
    audiences = claims.get("aud") if isinstance(claims.get("aud"), list) else [claims.get("aud")]
    if claims.get("iss") != issuer:
        raise InvalidToken("wrong issuer")
    if audience not in audiences:
        raise InvalidToken("token was not issued for this server")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - LEEWAY_SECONDS:
        raise InvalidToken("token expired")
    if isinstance(claims.get("nbf"), (int, float)) and claims["nbf"] > now + LEEWAY_SECONDS:
        raise InvalidToken("token not yet valid")
    if not claims.get("sub"):
        raise InvalidToken("token has no subject")
    return claims


def _verify_hs256(token: str, secret: str, issuer: str, audience: str) -> dict:
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        if json.loads(_b64decode(header_b64)).get("alg") != "HS256":
            raise InvalidToken("unexpected algorithm")
        expected = hmac.new(secret.encode(), f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(signature_b64)):
            raise InvalidToken("bad signature")
        claims = json.loads(_b64decode(payload_b64))
    except (ValueError, TypeError, AttributeError) as exc:
        raise InvalidToken("malformed token") from exc
    return _check_claims(claims, issuer, audience)


_jwks_clients: dict = {}


def _verify_jwks(token: str, jwks_url: str, issuer: str, audience: str) -> dict:
    import jwt  # PyJWT, only needed for this path

    client = _jwks_clients.setdefault(jwks_url, jwt.PyJWKClient(jwks_url, cache_keys=True))
    try:
        key = client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=audience, issuer=issuer,
                            leeway=LEEWAY_SECONDS, options={"require": ["exp", "iss", "aud", "sub"]})
    except jwt.PyJWTError as exc:
        raise InvalidToken(str(exc)) from exc
    return _check_claims(claims, issuer, audience)


def verify_token(token: str) -> dict:
    """Return the caller ({"sub", "scopes", "claims"}) or raise InvalidToken. Fails closed when unconfigured."""
    issuer, audience = os.environ.get("MCP_JWT_ISSUER"), os.environ.get("MCP_JWT_AUDIENCE")
    jwks_url, secret = os.environ.get("MCP_JWKS_URL"), os.environ.get("MCP_JWT_HS256_SECRET")
    if not (issuer and audience and (jwks_url or secret)):
        raise InvalidToken("server has no token verification configured")
    claims = (_verify_jwks(token, jwks_url, issuer, audience) if jwks_url
              else _verify_hs256(token, secret, issuer, audience))
    scopes = claims.get("scope") or claims.get("scp") or ""
    scopes = set(scopes.split() if isinstance(scopes, str) else scopes)
    return {"sub": str(claims["sub"]), "scopes": scopes, "claims": claims}


# ------------------------------------------------------------------- JSON-RPC

class InsufficientScope(Exception):
    def __init__(self, scope: str):
        super().__init__(scope)
        self.scope = scope


def rpc_result(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def rpc_error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def audit(caller: dict, tool: str, allowed: bool, reason: str = "") -> None:
    print(json.dumps({"ts": round(time.time(), 3), "event": "mcp.tools.call", "user": caller["sub"],
                      "tool": tool, "allowed": allowed, "reason": reason}), file=sys.stderr, flush=True)


def handle_rpc(req: dict, caller: dict) -> dict:
    rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        return rpc_result(rid, {"protocolVersion": version, "capabilities": {"tools": {}},
                                "serverInfo": {"name": "example-mcp-server", "version": "0.2.0"}})
    if method == "ping":
        return rpc_result(rid, {})
    if method == "tools/list":
        tools = [{"name": n, "description": t["description"], "inputSchema": t["inputSchema"]}
                 for n, t in TOOLS.items() if t["scope"] in caller["scopes"]]
        return rpc_result(rid, {"tools": tools})
    if method == "tools/call":
        name = params.get("name")
        tool = TOOLS.get(name)
        if not tool:
            return rpc_error(rid, -32602, f"unknown tool: {name!r}")
        if tool["scope"] not in caller["scopes"]:
            audit(caller, name, False, f"missing scope {tool['scope']}")
            raise InsufficientScope(tool["scope"])
        try:
            out = tool["fn"](caller, **(params.get("arguments") or {}))
        except TypeError as exc:
            return rpc_error(rid, -32602, str(exc))
        except Exception as exc:  # a tool failure is a result the model can read, not a protocol error
            audit(caller, name, True, f"tool error: {type(exc).__name__}")
            return rpc_result(rid, {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                                    "isError": True})
        audit(caller, name, True)
        return rpc_result(rid, {"content": [{"type": "text", "text": str(out)}], "isError": False})
    return rpc_error(rid, -32601, f"method not found: {method!r}")


# ------------------------------------------------------------------------ HTTP

class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict | None, extra_headers: dict | None = None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"status": "ok"})
        if self.path == "/mcp":  # this server does not open a server-to-client event stream
            return self._send(405, {"error": "method not allowed"}, {"Allow": "POST"})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/mcp":
            return self._send(404, {"error": "not found"})
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return self._send(401, {"error": "unauthorized"}, {"WWW-Authenticate": 'Bearer realm="mcp"'})
        try:
            caller = verify_token(auth.removeprefix("Bearer ").strip())
        except InvalidToken as exc:
            return self._send(401, {"error": "invalid_token", "error_description": str(exc)},
                              {"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token"'})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            return self._send(413, {"error": "request too large"})
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, UnicodeDecodeError):
            return self._send(400, rpc_error(None, -32700, "parse error"))
        if not isinstance(req, dict):
            return self._send(400, rpc_error(None, -32600, "expected one JSON-RPC request object"))
        if "id" not in req:  # notifications (e.g. notifications/initialized) get no response body
            return self._send(202, None)
        try:
            self._send(200, handle_rpc(req, caller))
        except InsufficientScope as exc:
            self._send(403, {"error": "insufficient_scope", "error_description": f"requires scope {exc.scope}"},
                       {"WWW-Authenticate": f'Bearer realm="mcp", error="insufficient_scope", scope="{exc.scope}"'})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8081"))), Handler).serve_forever()
