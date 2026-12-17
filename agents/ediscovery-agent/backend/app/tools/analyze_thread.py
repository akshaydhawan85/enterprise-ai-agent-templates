"""Tool: Reconstruct and analyze email threads."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.thread_analyzer import ThreadAnalyzer

SPEC = {
    "name": "analyze_thread",
    "description": "Reconstruct email threads, identify inclusive emails, and analyze conversation patterns from a collection of email documents.",
    "input_schema": {
        "type": "object",
        "properties": {
            "documents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "subject": {"type": "string"},
                        "from": {"type": "string"},
                        "to": {"type": "array", "items": {"type": "string"}},
                        "cc": {"type": "array", "items": {"type": "string"}},
                        "date": {"type": "string"},
                        "message_id": {"type": "string"},
                        "in_reply_to": {"type": "string"},
                        "references": {"type": "array", "items": {"type": "string"}},
                        "text": {"type": "string"},
                    },
                },
                "description": "Array of email documents with metadata",
            },
        },
        "required": ["documents"],
    },
}


async def analyze_thread(documents: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze email threads."""
    # Convert string IDs to UUIDs
    for doc in documents:
        if isinstance(doc.get("id"), str):
            try:
                doc["id"] = uuid.UUID(doc["id"])
            except ValueError:
                doc["id"] = uuid.uuid4()

    analyzer = ThreadAnalyzer()
    result = await analyzer.analyze_threads(documents)

    return {
        "total_threads": result.total_threads,
        "total_inclusive_emails": result.total_inclusive_emails,
        "completeness_rate": result.completeness_rate,
        "threads": [
            {
                "thread_id": str(t.thread_id),
                "subject": t.subject,
                "document_count": t.total_messages,
                "participants": list(t.participants),
                "inclusive_email_id": str(t.inclusive_email_id) if t.inclusive_email_id else None,
                "is_complete": t.is_complete,
            }
            for t in result.threads
        ],
        "orphan_count": len(result.orphan_documents),
        "clusters": [
            {
                "cluster_id": c.cluster_id,
                "topic": c.topic,
                "thread_count": len(c.threads),
                "document_count": c.document_count,
            }
            for c in result.clusters
        ],
    }
