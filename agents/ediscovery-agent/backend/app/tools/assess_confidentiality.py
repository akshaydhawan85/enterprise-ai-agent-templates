"""Tool: Identify PII, trade secrets, and confidential business information."""

from __future__ import annotations

import re
import uuid
from typing import Any

SPEC = {
    "name": "assess_confidentiality",
    "description": "Assess a document for PII, trade secrets, and confidential business information requiring redaction or special handling.",
    "input_schema": {
        "type": "object",
        "properties": {
            "document_id": {"type": "string", "description": "UUID of the document"},
            "text": {"type": "string", "description": "Document text"},
            "metadata": {"type": "object", "description": "Document metadata"},
        },
        "required": ["document_id", "text"],
    },
}

# PII patterns
PII_PATTERNS = {
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
    "phone": r"\b(?:\+1[-.]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    "credit_card": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
    "date_of_birth": r"\b(?:DOB|Date of Birth|born)\s*[:;]?\s*\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}\b",
    "drivers_license": r"\b(?:DL|Driver'?s?\s+License)\s*[:;#]?\s*[A-Z0-9]{5,15}\b",
    "passport": r"\b(?:Passport)\s*[:;#]?\s*[A-Z0-9]{6,12}\b",
    "bank_account": r"\b(?:Account|Acct)\s*[:;#]?\s*\d{8,17}\b",
    "ip_address": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "medical_record": r"\b(?:MRN|Medical Record)\s*[:;#]?\s*[A-Z0-9]{5,15}\b",
}

# Trade secret indicators
TRADE_SECRET_KEYWORDS = [
    "trade secret", "proprietary", "confidential formula", "secret process",
    "proprietary algorithm", "source code", "technical specification",
    "manufacturing process", "customer list", "pricing model",
    "competitive analysis", "market strategy", "unreleased product",
    "patent pending", "invention disclosure", "r&d", "research and development",
]

# Confidential business keywords
CONFIDENTIAL_KEYWORDS = [
    "confidential", "restricted", "internal only", "not for distribution",
    "nda", "non-disclosure", "sensitive", "classified", "under seal",
    "attorneys' eyes only", "highly confidential", "outside counsel only",
    "board confidential", "executive session", "material non-public",
]


async def assess_confidentiality(
    document_id: str,
    text: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assess document confidentiality."""
    findings: list[dict[str, Any]] = []
    pii_found: list[dict[str, Any]] = []
    trade_secrets: list[dict[str, Any]] = []
    confidential_markers: list[dict[str, Any]] = []

    # Check PII patterns
    for pii_type, pattern in PII_PATTERNS.items():
        for match in re.finditer(pattern, text, re.IGNORECASE):
            pii_found.append({
                "type": pii_type,
                "value_redacted": _redact_value(match.group(), pii_type),
                "position": match.start(),
                "needs_redaction": True,
            })

    # Check trade secrets
    text_lower = text.lower()
    for kw in TRADE_SECRET_KEYWORDS:
        if kw in text_lower:
            idx = text_lower.index(kw)
            start = max(0, idx - 50)
            end = min(len(text), idx + len(kw) + 50)
            trade_secrets.append({
                "keyword": kw,
                "context": text[start:end],
                "position": idx,
            })

    # Check confidentiality markers
    for kw in CONFIDENTIAL_KEYWORDS:
        if kw in text_lower:
            idx = text_lower.index(kw)
            confidential_markers.append({
                "marker": kw,
                "position": idx,
            })

    # Determine confidentiality level
    level = "public"
    if confidential_markers:
        level = "confidential"
        # Check for heightened designations
        heightened = {"attorneys' eyes only", "highly confidential", "outside counsel only"}
        for marker in confidential_markers:
            if marker["marker"] in heightened:
                level = "attorneys_eyes_only"
                break
            if "highly" in marker["marker"]:
                level = "highly_confidential"
    elif trade_secrets:
        level = "highly_confidential"
    elif pii_found:
        level = "confidential"

    # Redaction recommendations
    redaction_recs = []
    for pii in pii_found:
        redaction_recs.append({
            "type": pii["type"],
            "reason": f"PII: {pii['type']}",
            "action": "redact",
        })
    for ts in trade_secrets:
        redaction_recs.append({
            "type": "trade_secret",
            "reason": f"Trade secret indicator: {ts['keyword']}",
            "action": "review",
        })

    return {
        "document_id": document_id,
        "confidentiality_level": level,
        "pii_found": pii_found,
        "pii_count": len(pii_found),
        "trade_secrets": trade_secrets,
        "trade_secret_count": len(trade_secrets),
        "confidential_markers": confidential_markers,
        "redaction_recommendations": redaction_recs,
        "needs_special_handling": level in ("highly_confidential", "attorneys_eyes_only"),
    }


def _redact_value(value: str, pii_type: str) -> str:
    """Partially redact a PII value for display."""
    if pii_type == "ssn":
        return f"***-**-{value[-4:]}"
    elif pii_type == "phone":
        return f"***-***-{value[-4:]}"
    elif pii_type == "email":
        parts = value.split("@")
        return f"{parts[0][:2]}***@{parts[1]}" if len(parts) == 2 else "***"
    elif pii_type == "credit_card":
        return f"****-****-****-{value[-4:]}"
    else:
        return f"{value[:3]}***"
