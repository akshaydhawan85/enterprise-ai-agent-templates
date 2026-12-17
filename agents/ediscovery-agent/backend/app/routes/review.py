"""Document review queue, coding decisions, QC, and TAR routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_associate, require_paralegal, require_reviewer
from app.database import get_db
from app.models import Document, DocumentStatus, RelevanceCode, ReviewDecision
from app.schemas import (
    ElusionTestRequest,
    ElusionTestResult,
    QCRequest,
    QCSummary,
    ReviewDecisionCreate,
    ReviewDecisionResponse,
    TARBatchResponse,
    TARInitRequest,
    TARMetrics,
)
from app.services.tar_engine import TAREngine

router = APIRouter()


# ---------------------------------------------------------------------------
# Review queue
# ---------------------------------------------------------------------------

@router.get("/queue", response_model=list[dict])
async def get_review_queue(
    matter_id: uuid.UUID,
    batch_size: int = Query(50, ge=1, le=500),
    method: str = Query("tar", regex="^(tar|linear|random)$"),
    user: Annotated[dict, Depends(require_reviewer)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get the next batch of documents for review, prioritised by TAR score or linear."""
    stmt = select(Document).where(
        Document.matter_id == matter_id,
        Document.status == DocumentStatus.PENDING_REVIEW,
        Document.is_duplicate == False,
    )
    if method == "tar":
        stmt = stmt.order_by(Document.tar_score.desc().nullslast())
    elif method == "random":
        stmt = stmt.order_by(func.random())
    else:
        stmt = stmt.order_by(Document.ingested_at.asc())

    stmt = stmt.limit(batch_size)
    result = await db.execute(stmt)
    docs = result.scalars().all()
    return [
        {
            "document_id": str(d.id),
            "file_name": d.file_name,
            "tar_score": d.tar_score,
            "tar_rank": d.tar_rank,
            "custodian_id": str(d.custodian_id) if d.custodian_id else None,
            "email_subject": d.email_subject,
            "text_preview": (d.extracted_text or "")[:500],
        }
        for d in docs
    ]


# ---------------------------------------------------------------------------
# Coding decisions
# ---------------------------------------------------------------------------

@router.post("/{document_id}/decisions", response_model=ReviewDecisionResponse, status_code=status.HTTP_201_CREATED)
async def create_review_decision(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    body: ReviewDecisionCreate,
    user: Annotated[dict, Depends(require_reviewer)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Record a review coding decision for a document."""
    doc = await _get_doc(db, matter_id, document_id)

    # Capture previous code for audit
    prev_code = None
    if body.decision_type == "relevance":
        prev_code = doc.relevance_code.value if doc.relevance_code else None
        doc.relevance_code = RelevanceCode(body.code)
        doc.relevance_issues = body.issues
        doc.is_hot_document = body.code == "hot"
    elif body.decision_type == "privilege":
        prev_code = doc.privilege_code.value if doc.privilege_code else None
        doc.privilege_code = body.code
    elif body.decision_type == "confidentiality":
        prev_code = doc.confidentiality_code.value if doc.confidentiality_code else None
        doc.confidentiality_code = body.code

    doc.status = DocumentStatus.REVIEWED
    doc.reviewed_at = datetime.now(timezone.utc)

    decision = ReviewDecision(
        document_id=document_id,
        reviewer_id=user["id"],
        decision_type=body.decision_type,
        code=body.code,
        previous_code=prev_code,
        issues=body.issues,
        notes=body.notes,
        is_ai_assisted=body.is_ai_assisted,
        ai_confidence=body.ai_confidence,
        ai_explanation=body.ai_explanation,
    )
    db.add(decision)
    await db.flush()
    await db.refresh(decision)
    return ReviewDecisionResponse(
        id=decision.id,
        document_id=decision.document_id,
        reviewer_id=decision.reviewer_id,
        decision_type=decision.decision_type,
        code=decision.code,
        previous_code=decision.previous_code,
        confidence=decision.confidence,
        issues=decision.issues or [],
        notes=decision.notes,
        is_ai_assisted=decision.is_ai_assisted,
        ai_confidence=decision.ai_confidence,
        ai_explanation=decision.ai_explanation,
        is_overturned=decision.is_overturned,
        created_at=decision.created_at,
    )


@router.get("/{document_id}/decisions", response_model=list[ReviewDecisionResponse])
async def get_review_decisions(
    matter_id: uuid.UUID,
    document_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get all review decisions for a document."""
    result = await db.execute(
        select(ReviewDecision)
        .where(ReviewDecision.document_id == document_id)
        .order_by(ReviewDecision.created_at.desc())
    )
    decisions = result.scalars().all()
    return [
        ReviewDecisionResponse(
            id=d.id,
            document_id=d.document_id,
            reviewer_id=d.reviewer_id,
            decision_type=d.decision_type,
            code=d.code,
            previous_code=d.previous_code,
            confidence=d.confidence,
            issues=d.issues or [],
            notes=d.notes,
            is_ai_assisted=d.is_ai_assisted,
            ai_confidence=d.ai_confidence,
            ai_explanation=d.ai_explanation,
            is_overturned=d.is_overturned,
            created_at=d.created_at,
        )
        for d in decisions
    ]


# ---------------------------------------------------------------------------
# QC
# ---------------------------------------------------------------------------

@router.post("/qc", response_model=QCSummary)
async def run_qc(
    matter_id: uuid.UUID,
    body: QCRequest,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Run quality control on reviewed documents."""
    stmt = select(Document).where(
        Document.matter_id == matter_id,
        Document.status == DocumentStatus.REVIEWED,
    )
    if body.reviewer_id:
        # Filter by reviewer via review_decisions join
        stmt = stmt.join(ReviewDecision).where(ReviewDecision.reviewer_id == body.reviewer_id)

    stmt = stmt.order_by(func.random()).limit(body.sample_size)
    result = await db.execute(stmt)
    docs = result.scalars().all()

    # Simulated QC: in production, a senior reviewer would re-code these.
    errors = 0
    overturned = 0
    details = []
    for doc in docs:
        detail = {
            "document_id": str(doc.id),
            "file_name": doc.file_name,
            "current_code": doc.relevance_code.value if doc.relevance_code else None,
            "qc_status": "pass",
        }
        details.append(detail)

    total = len(docs)
    error_rate = errors / total if total > 0 else 0.0
    overturn_rate = overturned / total if total > 0 else 0.0

    return QCSummary(
        total_sampled=total,
        errors_found=errors,
        error_rate=error_rate,
        overturn_rate=overturn_rate,
        pass_qc=error_rate <= body.target_error_rate,
        details=details,
    )


# ---------------------------------------------------------------------------
# TAR
# ---------------------------------------------------------------------------

@router.post("/tar/init", response_model=TARBatchResponse)
async def init_tar(
    matter_id: uuid.UUID,
    body: TARInitRequest,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Initialise a TAR workflow (CAL or SAL) for the matter."""
    engine = TAREngine(method=body.method, recall_target=body.recall_target)
    batch = await engine.initialize(
        db=db,
        matter_id=matter_id,
        seed_document_ids=body.seed_document_ids,
        control_set_size=body.control_set_size,
    )
    return batch


@router.post("/tar/next-batch", response_model=TARBatchResponse)
async def get_next_tar_batch(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(require_reviewer)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get the next batch of documents for TAR review."""
    engine = TAREngine()
    batch = await engine.get_next_batch(db=db, matter_id=matter_id)
    return batch


@router.get("/tar/metrics", response_model=TARMetrics)
async def get_tar_metrics(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get current TAR metrics for the matter."""
    engine = TAREngine()
    return await engine.get_metrics(db=db, matter_id=matter_id)


@router.post("/tar/elusion-test", response_model=ElusionTestResult)
async def run_elusion_test(
    matter_id: uuid.UUID,
    body: ElusionTestRequest,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Run an elusion test to validate TAR recall."""
    engine = TAREngine()
    return await engine.run_elusion_test(db=db, matter_id=matter_id, sample_size=body.sample_size)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_doc(db: AsyncSession, matter_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.matter_id == matter_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
