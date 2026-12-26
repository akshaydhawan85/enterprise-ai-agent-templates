"""Per-user token check: a copy of the one in ../mcp-server/server.py.

Every request carries a JWT issued to the *user* for this server's audience. The check verifies signature,
issuer, audience, expiry and subject, and fails closed when nothing is configured. A test compares this copy
with the original so the two do not drift.

  MCP_JWT_ISSUER, MCP_JWT_AUDIENCE   required
  MCP_JWKS_URL                       production: RS256 keys from your IdP (needs `pip install "pyjwt[crypto]"`)
  MCP_JWT_HS256_SECRET               local development and tests only: shared-secret HS256, standard library
"""
import base64
import hashlib
import hmac
import json
import os
import time

LEEWAY_SECONDS = 30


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
