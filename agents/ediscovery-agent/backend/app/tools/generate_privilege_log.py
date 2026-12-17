"""Tool: Generate privilege log entry for withheld documents."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.privilege_detector import PrivilegeConfig, PrivilegeDetector, PrivilegeResult

SPEC = {
    "name": "generate_privilege_log",
    "description": "Generate a privilege log entry for a withheld document, including date, parties, subject, privilege basis, and description.",
    "input_schema": {
        "type": "object",
        "properties": {
            "document_id": {"type": "string", "description": "UUID of the document"},
            "text": {"type": "string", "description": "Document text"},
            "metadata": {
                "type": "object",
                "description": "Document metadata (from, to, cc, subject, date)",
            },
            "privilege_code": {
                "type": "string",
                "description": "Privilege determination (attorney_client, work_product, etc.)",
            },
            "confidence": {
                "type": "number",
                "description": "Confidence in the privilege determination",
            },
        },
        "required": ["document_id", "text", "metadata", "privilege_code"],
    },
}


async def generate_privilege_log(
    document_id: str,
    text: str,
    metadata: dict[str, Any],
    privilege_code: str,
    confidence: float = 0.8,
) -> dict[str, Any]:
    """Generate a privilege log entry."""
    detector = PrivilegeDetector()

    priv_result = PrivilegeResult(
        document_id=uuid.UUID(document_id),
        privilege_code=privilege_code,
        confidence=confidence,
    )

    entry = detector.generate_privilege_log_entry(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=metadata,
        privilege_result=priv_result,
    )

    return entry
