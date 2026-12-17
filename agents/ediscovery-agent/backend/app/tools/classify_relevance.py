"""Tool: Classify document relevance to case issues."""

from __future__ import annotations

import uuid
from typing import Any

from app.services.relevance_classifier import ClassificationConfig, RelevanceClassifier

SPEC = {
    "name": "classify_relevance",
    "description": "Classify a document's relevance to case issues. Returns relevance code, confidence, matched issues, and key passages.",
    "input_schema": {
        "type": "object",
        "properties": {
            "document_id": {"type": "string", "description": "UUID of the document"},
            "text": {"type": "string", "description": "Extracted text of the document"},
            "issues": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Case issues to classify against",
            },
            "metadata": {"type": "object", "description": "Document metadata"},
        },
        "required": ["document_id", "text", "issues"],
    },
}


async def classify_relevance(
    document_id: str,
    text: str,
    issues: list[str],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify document relevance."""
    config = ClassificationConfig(issues=issues)
    classifier = RelevanceClassifier(config=config)

    result = await classifier.classify_document(
        document_id=uuid.UUID(document_id),
        text=text,
        issues=issues,
        metadata=metadata,
    )

    return {
        "document_id": str(result.document_id),
        "relevance": result.relevance,
        "confidence": result.confidence,
        "issues": result.issues,
        "key_passages": result.key_passages,
        "explanation": result.explanation,
        "is_hot": result.is_hot,
        "should_auto_code": classifier.should_auto_code(result.confidence),
        "needs_manual_review": classifier.needs_manual_review(result.confidence),
    }
