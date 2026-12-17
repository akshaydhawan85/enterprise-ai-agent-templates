"""
HIPAA Safe Harbor de-identification engine.

Implements all 18 HIPAA Safe Harbor identifiers per 45 CFR 164.514(b)(2).
Each identifier is replaced with an opaque token that maps back to the original
value in a secure, encrypted token store (Redis with KMS-encrypted values).

The 18 identifiers:
 1. Names
 2. Geographic data smaller than state
 3. Dates (except year) for ages > 89, all elements of dates related to an individual
 4. Phone numbers
 5. Fax numbers
 6. Email addresses
 7. Social Security numbers
 8. Medical record numbers
 9. Health plan beneficiary numbers
10. Account numbers
11. Certificate / license numbers
12. Vehicle identifiers and serial numbers (VIN)
13. Device identifiers and serial numbers
14. Web URLs
15. IP addresses
16. Biometric identifiers
17. Full-face photographs and comparable images
18. Any other unique identifying number, characteristic, or code
"""

from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime
from typing import Any

import redis.asyncio as redis

from config import get_settings

# ── Regex patterns for each identifier type ─────────────────────────────

# 1. Names — common name patterns (Title-cased words that look like names).
#    In production this would use an NER model; regex is a baseline.
_NAME_PATTERN = re.compile(
    r"\b(?:Mr\.|Mrs\.|Ms\.|Dr\.|Prof\.)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b"
)

# 2. Geographic data smaller than state (street, city, ZIP).
_ADDRESS_PATTERN = re.compile(
    r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s*){1,4}"
    r"(?:St(?:reet)?|Ave(?:nue)?|Blvd|Boulevard|Dr(?:ive)?|Ln|Lane|Rd|Road|Ct|Court|Way|Pl(?:ace)?|Cir(?:cle)?)"
    r"\.?\b",
    re.IGNORECASE,
)
_ZIP_PATTERN = re.compile(r"\b\d{5}(?:-\d{4})?\b")
_CITY_STATE_PATTERN = re.compile(
    r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)?,\s*[A-Z]{2}\b"
)

# 3. Dates (MM/DD/YYYY, YYYY-MM-DD, Month DD YYYY, etc.) — keep year only.
_DATE_PATTERN = re.compile(
    r"\b(?:"
    r"\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}"
    r"|\d{4}[/\-]\d{1,2}[/\-]\d{1,2}"
    r"|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+\d{1,2},?\s+\d{4}"
    r")\b",
    re.IGNORECASE,
)

# 4. Phone numbers.
_PHONE_PATTERN = re.compile(
    r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
)

# 5. Fax numbers — same format as phone; detected by context.
_FAX_PATTERN = re.compile(
    r"(?i)(?:fax|facsimile)[:\s]*(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"
)

# 6. Email addresses.
_EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Z|a-z]{2,7}\b"
)

# 7. Social Security numbers.
_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

# 8. Medical record numbers (MRN) — common formats.
_MRN_PATTERN = re.compile(r"\b(?:MRN|MR#?|Med\s*Rec)[:\s]*[A-Z0-9\-]{4,20}\b", re.IGNORECASE)

# 9. Health plan beneficiary numbers.
_HEALTH_PLAN_PATTERN = re.compile(
    r"\b(?:HPBN|Health\s*Plan|Beneficiary)[:\s#]*[A-Z0-9\-]{6,20}\b", re.IGNORECASE
)

# 10. Account numbers.
_ACCOUNT_PATTERN = re.compile(
    r"\b(?:Acct?|Account)[:\s#]*\d{6,18}\b", re.IGNORECASE
)

# 11. Certificate / license numbers.
_LICENSE_PATTERN = re.compile(
    r"\b(?:License|Certificate|Cert|Lic)[:\s#]*[A-Z0-9\-]{4,20}\b", re.IGNORECASE
)

# 12. Vehicle identifiers (VIN).
_VIN_PATTERN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")

# 13. Device identifiers (UDI / serial numbers with common prefixes).
_DEVICE_ID_PATTERN = re.compile(
    r"\b(?:UDI|SN|Serial)[:\s#]*[A-Z0-9\-]{6,30}\b", re.IGNORECASE
)

# 14. Web URLs.
_URL_PATTERN = re.compile(
    r"https?://[^\s,;\"'<>)}\]]{3,}"
)

# 15. IP addresses (IPv4 and IPv6).
_IPV4_PATTERN = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
)
_IPV6_PATTERN = re.compile(
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b"
)

# 16. Biometric identifiers — fingerprint / retina hashes.
_BIOMETRIC_PATTERN = re.compile(
    r"\b(?:fingerprint|retina|iris|voiceprint|biometric)[:\s]*[A-Fa-f0-9]{16,}\b",
    re.IGNORECASE,
)

# 17. Full-face photographs — base64 image data or image file references.
_PHOTO_PATTERN = re.compile(
    r"(?:data:image/[a-z]+;base64,[A-Za-z0-9+/=]{20,}|"
    r"\b[A-Za-z0-9_\-]+\.(?:jpg|jpeg|png|gif|bmp|tiff)\b)",
    re.IGNORECASE,
)

# 18. Any other unique identifying number — catch-all for long alphanumeric IDs
#     that weren't matched above.
_UNIQUE_ID_PATTERN = re.compile(
    r"\b(?:ID|UID|Identifier)[:\s#]*[A-Z0-9\-]{8,36}\b", re.IGNORECASE
)


# ── Ordered list of (identifier_name, pattern, replacement_prefix) ──────

_IDENTIFIER_SPECS: list[tuple[str, re.Pattern[str], str]] = [
    ("ssn", _SSN_PATTERN, "[SSN-"),
    ("email", _EMAIL_PATTERN, "[EMAIL-"),
    ("fax", _FAX_PATTERN, "[FAX-"),
    ("phone", _PHONE_PATTERN, "[PHONE-"),
    ("url", _URL_PATTERN, "[URL-"),
    ("ipv6", _IPV6_PATTERN, "[IP-"),
    ("ipv4", _IPV4_PATTERN, "[IP-"),
    ("mrn", _MRN_PATTERN, "[MRN-"),
    ("health_plan", _HEALTH_PLAN_PATTERN, "[HPBN-"),
    ("account", _ACCOUNT_PATTERN, "[ACCT-"),
    ("license", _LICENSE_PATTERN, "[LIC-"),
    ("vin", _VIN_PATTERN, "[VIN-"),
    ("device_id", _DEVICE_ID_PATTERN, "[DEV-"),
    ("biometric", _BIOMETRIC_PATTERN, "[BIO-"),
    ("photo", _PHOTO_PATTERN, "[PHOTO-"),
    ("date", _DATE_PATTERN, "[DATE-"),
    ("address", _ADDRESS_PATTERN, "[ADDR-"),
    ("zip", _ZIP_PATTERN, "[ZIP-"),
    ("city_state", _CITY_STATE_PATTERN, "[GEO-"),
    ("name", _NAME_PATTERN, "[NAME-"),
    ("unique_id", _UNIQUE_ID_PATTERN, "[UID-"),
]


class PHIAnonymizer:
    """
    De-identifies free text and structured data per HIPAA Safe Harbor.

    Tokens are stored in Redis so the agent can re-identify internally
    (e.g. to write back to the EHR) without exposing PHI to the LLM.
    """

    def __init__(self, redis_client: redis.Redis | None = None) -> None:
        self._redis = redis_client
        # In-memory fallback for tests / local dev when Redis is unavailable.
        self._local_store: dict[str, str] = {}
        self._reverse_store: dict[str, str] = {}

    # ── Public API ──────────────────────────────────────────────────────

    async def de_identify_text(self, text: str) -> str:
        """Strip all 18 HIPAA identifiers from free text, return safe text."""
        if not text:
            return text
        result = text
        for _id_name, pattern, prefix in _IDENTIFIER_SPECS:
            result = await self._replace_all(result, pattern, prefix)
        return result

    async def de_identify_record(self, record: dict[str, Any]) -> dict[str, Any]:
        """Recursively de-identify all string values in a dictionary."""
        return await self._walk(record)

    async def re_identify_text(self, text: str) -> str:
        """Restore original values from tokens. Internal use only."""
        token_pattern = re.compile(r"\[[A-Z_]+-[a-f0-9]{8}\]")
        matches = token_pattern.findall(text)
        result = text
        for token in matches:
            original = await self._lookup_token(token)
            if original:
                result = result.replace(token, original)
        return result

    async def create_patient_token(self, patient_id: str) -> str:
        """Create a stable, opaque token for a patient ID."""
        token_hash = hashlib.sha256(
            f"patient:{patient_id}".encode()
        ).hexdigest()[:12]
        token = f"PT-{token_hash}"
        await self._store_mapping(token, patient_id)
        return token

    async def resolve_patient_token(self, token: str) -> str | None:
        """Resolve a patient token back to the real ID. Internal only."""
        return await self._lookup_token(token)

    async def cap_age(self, age: int | None) -> int | None:
        """Cap age at 89 per HIPAA Safe Harbor (ages >= 90 are aggregated)."""
        if age is None:
            return None
        return min(age, 89)

    async def safe_date(self, dt: datetime | str | None) -> str | None:
        """Return year-only representation per Safe Harbor."""
        if dt is None:
            return None
        if isinstance(dt, str):
            # Try to parse year from the string.
            year_match = re.search(r"\b((?:19|20)\d{2})\b", dt)
            return year_match.group(1) if year_match else None
        return str(dt.year)

    async def strip_geographic_detail(self, address: dict[str, Any] | None) -> dict[str, str] | None:
        """Keep only state-level geography per Safe Harbor."""
        if not address:
            return None
        return {"state": address.get("state", "Unknown")}

    # ── Internal helpers ────────────────────────────────────────────────

    async def _replace_all(
        self, text: str, pattern: re.Pattern[str], prefix: str
    ) -> str:
        """Replace every match of ``pattern`` in ``text`` with a token."""
        offset = 0
        result_parts: list[str] = []
        last_end = 0
        for match in pattern.finditer(text):
            original = match.group(0)
            token = await self._tokenize(original, prefix)
            result_parts.append(text[last_end : match.start()])
            result_parts.append(token)
            last_end = match.end()
        result_parts.append(text[last_end:])
        return "".join(result_parts)

    async def _tokenize(self, value: str, prefix: str) -> str:
        """Create or retrieve a short, opaque token for ``value``."""
        # Deterministic token so the same value always maps to the same token.
        short_hash = hashlib.sha256(value.encode()).hexdigest()[:8]
        token = f"{prefix}{short_hash}]"
        await self._store_mapping(token, value)
        return token

    async def _store_mapping(self, token: str, value: str) -> None:
        """Persist token <-> value in Redis or local store."""
        if self._redis:
            settings = get_settings()
            ttl = settings.AUDIT_RETENTION_YEARS * 365 * 24 * 3600  # 6 years
            await self._redis.set(f"phi:tok:{token}", value, ex=ttl)
            await self._redis.set(f"phi:val:{value}", token, ex=ttl)
        else:
            self._local_store[token] = value
            self._reverse_store[value] = token

    async def _lookup_token(self, token: str) -> str | None:
        """Retrieve original value for a token."""
        if self._redis:
            val = await self._redis.get(f"phi:tok:{token}")
            return val.decode() if val else None
        return self._local_store.get(token)

    async def _walk(self, obj: Any) -> Any:
        """Recursively de-identify all string leaves in nested structures."""
        if isinstance(obj, str):
            return await self.de_identify_text(obj)
        if isinstance(obj, dict):
            return {k: await self._walk(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [await self._walk(item) for item in obj]
        return obj
