"""Tool: Detect attorney-client privilege indicators."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.privilege_detector import PrivilegeConfig, PrivilegeDetector

SPEC = {
    "name": "detect_privilege",
    "description": "Analyze a document for attorney-client privilege and work product indicators. Returns privilege code, confidence, indicators, and waiver risks.",
    "input_schema": {
        "type": "object",
        "properties": {
            "document_id": {"type": "string", "description": "UUID of the document"},
            "text": {"type": "string", "description": "Extracted text of the document"},
            "metadata": {"type": "object", "description": "Document metadata (from, to, cc, subject)"},
            "attorney_domains": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Known attorney email domains",
            },
            "attorney_names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Known attorney names",
            },
        },
        "required": ["document_id", "text"],
    },
}


async def detect_privilege(
    document_id: str,
    text: str,
    metadata: dict[str, Any] | None = None,
    attorney_domains: list[str] | None = None,
    attorney_names: list[str] | None = None,
) -> dict[str, Any]:
    """Detect privilege in a document."""
    config = PrivilegeConfig(
        attorney_domains=attorney_domains or [],
        attorney_names=attorney_names or [],
    )
    detector = PrivilegeDetector(config=config)

    result = await detector.analyze_document(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=metadata,
    )

    return {
        "document_id": str(result.document_id),
        "privilege_code": result.privilege_code,
        "confidence": result.confidence,
        "indicators": result.indicators,
        "waiver_risks": result.waiver_risks,
        "explanation": result.explanation,
        "is_clawback_candidate": result.is_clawback_candidate,
        "privilege_log_description": result.privilege_log_description,
    }
