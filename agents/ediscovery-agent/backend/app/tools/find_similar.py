"""Tool: Find conceptually similar documents (near-duplicates)."""

from __future__ import annotations

from typing import Any

from app.services.document_processor import DocumentProcessor

SPEC = {
    "name": "find_similar",
    "description": "Find conceptually similar documents using MinHash near-duplicate detection. Returns similarity scores for document pairs.",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_text": {"type": "string", "description": "Text of the source document"},
            "candidate_texts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "text": {"type": "string"},
                    },
                },
                "description": "Array of candidate documents with id and text",
            },
            "threshold": {
                "type": "number",
                "description": "Similarity threshold (default 0.85)",
            },
        },
        "required": ["source_text", "candidate_texts"],
    },
}


async def find_similar(
    source_text: str,
    candidate_texts: list[dict[str, Any]],
    threshold: float = 0.85,
) -> dict[str, Any]:
    """Find similar documents."""
    processor = DocumentProcessor()
    processor.near_dedup_threshold = threshold

    source_mh = processor.compute_minhash(source_text)
    results = []

    for candidate in candidate_texts:
        cand_text = candidate.get("text", "")
        if not cand_text:
            continue
        cand_mh = processor.compute_minhash(cand_text)
        similarity = processor.MinHash.jaccard(source_mh, cand_mh)
        is_near_dup = similarity >= threshold
        results.append({
            "id": candidate.get("id", ""),
            "similarity": round(similarity, 4),
            "is_near_duplicate": is_near_dup,
        })

    results.sort(key=lambda x: x["similarity"], reverse=True)

    near_dup_count = sum(1 for r in results if r["is_near_duplicate"])

    return {
        "total_candidates": len(candidate_texts),
        "near_duplicates_found": near_dup_count,
        "threshold": threshold,
        "results": results,
    }
