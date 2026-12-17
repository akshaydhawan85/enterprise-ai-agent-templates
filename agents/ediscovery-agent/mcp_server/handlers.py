"""MCP tool handlers — delegates to backend services."""

from __future__ import annotations

import sys
import os
import uuid
from typing import Any

# Add backend to path for service imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.relevance_classifier import ClassificationConfig, RelevanceClassifier
from app.services.privilege_detector import PrivilegeConfig, PrivilegeDetector, PrivilegeResult
from app.services.entity_extractor import EntityExtractor
from app.services.thread_analyzer import ThreadAnalyzer
from app.services.document_processor import DocumentProcessor


async def handle_classify_relevance(
    document_id: str, text: str, issues: list[str], **kwargs: Any
) -> dict[str, Any]:
    """Handle relevance classification."""
    config = ClassificationConfig(issues=issues)
    classifier = RelevanceClassifier(config=config)
    result = await classifier.classify_document(
        document_id=uuid.UUID(document_id),
        text=text,
        issues=issues,
        metadata=kwargs.get("metadata"),
    )
    return {
        "document_id": str(result.document_id),
        "relevance": result.relevance,
        "confidence": result.confidence,
        "issues": result.issues,
        "is_hot": result.is_hot,
        "explanation": result.explanation,
    }


async def handle_detect_privilege(
    document_id: str, text: str, **kwargs: Any
) -> dict[str, Any]:
    """Handle privilege detection."""
    config = PrivilegeConfig(
        attorney_domains=kwargs.get("attorney_domains", []),
        attorney_names=kwargs.get("attorney_names", []),
    )
    detector = PrivilegeDetector(config=config)
    result = await detector.analyze_document(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=kwargs.get("metadata"),
    )
    return {
        "document_id": str(result.document_id),
        "privilege_code": result.privilege_code,
        "confidence": result.confidence,
        "explanation": result.explanation,
    }


async def handle_extract_entities(
    document_id: str, text: str, **kwargs: Any
) -> dict[str, Any]:
    """Handle entity extraction."""
    extractor = EntityExtractor()
    result = await extractor.extract_entities(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=kwargs.get("metadata"),
    )
    return {
        "document_id": str(result.document_id),
        "entities": [
            {"text": e.text, "type": e.entity_type, "confidence": e.confidence}
            for e in result.entities
        ],
        "relationships": [
            {"source": r.source, "target": r.target, "type": r.relationship_type}
            for r in result.relationships
        ],
        "key_terms": result.key_terms,
    }


async def handle_analyze_thread(documents: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
    """Handle thread analysis."""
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
        "completeness_rate": result.completeness_rate,
        "threads": [
            {
                "subject": t.subject,
                "document_count": t.total_messages,
                "participants": list(t.participants),
            }
            for t in result.threads
        ],
    }


async def handle_find_similar(
    source_text: str, candidate_texts: list[dict[str, Any]], **kwargs: Any
) -> dict[str, Any]:
    """Handle near-duplicate detection."""
    threshold = kwargs.get("threshold", 0.85)
    processor = DocumentProcessor()
    source_mh = processor.compute_minhash(source_text)
    results = []
    for cand in candidate_texts:
        cand_mh = processor.compute_minhash(cand.get("text", ""))
        sim = DocumentProcessor.MinHash.jaccard(source_mh, cand_mh)
        results.append({"id": cand.get("id"), "similarity": round(sim, 4)})
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return {"results": results}


async def handle_generate_privilege_log(
    document_id: str, text: str, metadata: dict[str, Any], privilege_code: str, **kwargs: Any
) -> dict[str, Any]:
    """Handle privilege log generation."""
    detector = PrivilegeDetector()
    priv_result = PrivilegeResult(
        document_id=uuid.UUID(document_id),
        privilege_code=privilege_code,
        confidence=kwargs.get("confidence", 0.8),
    )
    return detector.generate_privilege_log_entry(
        document_id=uuid.UUID(document_id),
        text=text,
        metadata=metadata,
        privilege_result=priv_result,
    )


async def handle_assess_confidentiality(
    document_id: str, text: str, **kwargs: Any
) -> dict[str, Any]:
    """Handle confidentiality assessment."""
    from app.tools.assess_confidentiality import assess_confidentiality

    return await assess_confidentiality(document_id=document_id, text=text, metadata=kwargs.get("metadata"))


async def handle_calculate_tar_metrics(
    total_documents: int,
    total_reviewed: int,
    total_relevant_found: int,
    **kwargs: Any,
) -> dict[str, Any]:
    """Handle TAR metrics calculation."""
    from app.tools.calculate_tar_metrics import calculate_tar_metrics

    return await calculate_tar_metrics(
        total_documents=total_documents,
        total_reviewed=total_reviewed,
        total_relevant_found=total_relevant_found,
        control_set_size=kwargs.get("control_set_size", 0),
        control_set_relevant=kwargs.get("control_set_relevant", 0),
    )


async def handle_search_documents(matter_id: str, **kwargs: Any) -> dict[str, Any]:
    """Handle document search (delegates to backend API)."""
    import httpx

    base_url = os.environ.get("BACKEND_URL", "http://localhost:8000")
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{base_url}/api/matters/{matter_id}/documents/search",
            json={"query": kwargs.get("query"), **(kwargs.get("filters") or {})},
            headers={"Authorization": f"Bearer {os.environ.get('API_TOKEN', '')}"},
        )
        return resp.json()


async def handle_get_matter_summary(matter_id: str, **kwargs: Any) -> dict[str, Any]:
    """Handle matter summary request."""
    import httpx

    base_url = os.environ.get("BACKEND_URL", "http://localhost:8000")
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{base_url}/api/matters/{matter_id}",
            headers={"Authorization": f"Bearer {os.environ.get('API_TOKEN', '')}"},
        )
        return resp.json()


async def handle_get_review_queue(matter_id: str, **kwargs: Any) -> dict[str, Any]:
    """Handle review queue request."""
    import httpx

    base_url = os.environ.get("BACKEND_URL", "http://localhost:8000")
    batch_size = kwargs.get("batch_size", 50)
    method = kwargs.get("method", "tar")
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{base_url}/api/matters/{matter_id}/review/queue",
            params={"batch_size": batch_size, "method": method},
            headers={"Authorization": f"Bearer {os.environ.get('API_TOKEN', '')}"},
        )
        return resp.json()
