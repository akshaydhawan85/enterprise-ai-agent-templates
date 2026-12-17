"""Tool: Extract key entities and relationships from a document."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.entity_extractor import EntityExtractor

SPEC = {
    "name": "extract_entities",
    "description": "Extract named entities (people, orgs, dates, monetary amounts), relationships, and key terms from a document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "document_id": {"type": "string", "description": "UUID of the document"},
            "text": {"type": "string", "description": "Extracted text of the document"},
            "metadata": {"type": "object", "description": "Document metadata"},
        },
        "required": ["document_id", "text"],
    },
}


async def extract_entities(
    document_id: str,
    text: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract entities from a document."""
    extractor = EntityExtractor()
    result = await extractor.extract_entities(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=metadata,
    )

    return {
        "document_id": str(result.document_id),
        "entities": [
            {
                "text": e.text,
                "type": e.entity_type,
                "confidence": e.confidence,
            }
            for e in result.entities
        ],
        "relationships": [
            {
                "source": r.source,
                "target": r.target,
                "type": r.relationship_type,
            }
            for r in result.relationships
        ],
        "timeline_events": [
            {
                "date": t.date,
                "description": t.description[:200],
                "entities": t.entities_involved,
            }
            for t in result.timeline_events
        ],
        "key_terms": result.key_terms,
    }
