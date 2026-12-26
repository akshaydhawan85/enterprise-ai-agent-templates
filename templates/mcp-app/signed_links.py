"""Short-lived, single-use download links signed with HMAC-SHA256.

A link names a job and carries an expiry, a random nonce and a signature. The signature covers the job id,
the *owner's subject*, the expiry and the nonce, so a link minted for one user's job cannot be edited into a
link for another job or another user. The subject is not in the URL: the server looks up the job's owner
and recomputes the signature, so a link signed for anyone else does not verify.

  EXPORT_LINK_SECRET   at least 32 bytes. Unset: a random secret per process (development only: links die on
                       restart and do not work across replicas). Never commit one.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import threading
import time
from typing import Callable

PURPOSE = "export-download/v1"
MIN_SECRET_BYTES = 32


class LinkRejected(Exception):
    """Raised with a short reason: malformed, bad_signature, expired, used."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def secret_from_env(env=os.environ) -> bytes:
    value = env.get("EXPORT_LINK_SECRET", "")
    if not value:
        print("EXPORT_LINK_SECRET is not set: using a random development secret; links will not survive a restart",
              file=sys.stderr, flush=True)
        return secrets.token_bytes(MIN_SECRET_BYTES)
    secret = value.encode()
    if len(secret) < MIN_SECRET_BYTES:
        raise ValueError(f"EXPORT_LINK_SECRET must be at least {MIN_SECRET_BYTES} bytes")
    return secret


class LinkSigner:
    def __init__(self, secret: bytes, ttl_seconds: int = 300, clock: Callable[[], float] = time.time):
        if len(secret) < MIN_SECRET_BYTES:
            raise ValueError(f"link secret must be at least {MIN_SECRET_BYTES} bytes")
        self._secret, self.ttl, self._clock = secret, ttl_seconds, clock
        self._used: dict[str, int] = {}  # nonce -> expiry, kept until the link would have expired anyway
        self._lock = threading.Lock()

    def _signature(self, job_id: str, subject: str, exp: int, nonce: str) -> str:
        # A JSON array keeps the fields unambiguous whatever characters a subject contains.
        message = json.dumps([PURPOSE, job_id, subject, exp, nonce], separators=(",", ":")).encode()
        return _b64(hmac.new(self._secret, message, hashlib.sha256).digest())

    def sign(self, job_id: str, subject: str) -> dict:
        exp = int(self._clock()) + self.ttl
        nonce = secrets.token_urlsafe(16)
        return {"exp": exp, "nonce": nonce, "sig": self._signature(job_id, subject, exp, nonce)}

    def check(self, job_id: str, subject: str, params: dict) -> dict:
        """Verify signature and expiry without spending the link. Raises LinkRejected."""
        try:
            exp, nonce, sig = int(params["exp"]), str(params["nonce"]), str(params["sig"])
        except (KeyError, TypeError, ValueError):
            raise LinkRejected("malformed") from None
        if not hmac.compare_digest(self._signature(job_id, subject, exp, nonce), sig):
            raise LinkRejected("bad_signature")
        now = int(self._clock())
        if exp < now:
            raise LinkRejected("expired")
        if exp > now + self.ttl:  # signed with our key but longer-lived than we ever issue: refuse
            raise LinkRejected("bad_signature")
        return {"exp": exp, "nonce": nonce}

    def consume(self, nonce: str, exp: int) -> None:
        """Spend a checked link exactly once. Raises LinkRejected("used") on any later attempt."""
        with self._lock:
            now = int(self._clock())
            for old in [n for n, e in self._used.items() if e < now]:
                del self._used[old]
            if nonce in self._used:
                raise LinkRejected("used")
            self._used[nonce] = exp
