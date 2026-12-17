"""Audit trail and defensibility report routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_associate
from app.database import get_db
from app.models import (
    AuditAction,
    AuditEntry,
    Document,
    DocumentStatus,
    Matter,
    PrivilegeLogEntry,
    Production,
)
from app.schemas import AuditEntryResponse, DefensibilityReport, TARMetrics
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("", response_model=list[AuditEntryResponse])
async def get_audit_trail(
    matter_id: uuid.UUID,
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Get the audit trail for a matter."""
    stmt = (
        select(AuditEntry)
        .where(AuditEntry.matter_id == matter_id)
        .order_by(AuditEntry.timestamp.desc())
    )
    if action:
        stmt = stmt.where(AuditEntry.action == AuditAction(action))
    if entity_type:
        stmt = stmt.where(AuditEntry.entity_type == entity_type)
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    entries = result.scalars().all()
    return [
        AuditEntryResponse(
            id=e.id,
            matter_id=e.matter_id,
            user_id=e.user_id,
            action=e.action.value,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            details=e.details or {},
            chain_hash=e.chain_hash,
            previous_hash=e.previous_hash,
            timestamp=e.timestamp,
        )
        for e in entries
    ]


@router.get("/verify-chain")
async def verify_audit_chain(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Verify the integrity of the audit hash chain."""
    service = AuditService()
    is_valid, details = await service.verify_chain(db=db, matter_id=matter_id)
    return {
        "matter_id": str(matter_id),
        "chain_valid": is_valid,
        "entries_checked": details.get("entries_checked", 0),
        "errors": details.get("errors", []),
    }


@router.get("/defensibility-report", response_model=DefensibilityReport)
async def generate_defensibility_report(
    matter_id: uuid.UUID,
    user: Annotated[dict, Depends(require_associate)] = None,
    db: AsyncSession = Depends(get_db),
):
    """Generate a comprehensive defensibility report for the matter."""
    # Fetch matter
    matter_result = await db.execute(select(Matter).where(Matter.id == matter_id))
    matter = matter_result.scalar_one_or_none()
    if not matter:
        raise HTTPException(status_code=404, detail="Matter not found")

    # Document counts
    total_docs = (
        await db.execute(select(func.count()).where(Document.matter_id == matter_id))
    ).scalar() or 0

    reviewed_docs = (
        await db.execute(
            select(func.count()).where(
                Document.matter_id == matter_id,
                Document.status.in_([DocumentStatus.REVIEWED, DocumentStatus.PRODUCED, DocumentStatus.WITHHELD]),
            )
        )
    ).scalar() or 0

    # Privilege log count
    priv_count = (
        await db.execute(
            select(func.count()).where(PrivilegeLogEntry.matter_id == matter_id)
        )
    ).scalar() or 0

    # Productions
    prod_result = await db.execute(
        select(Production).where(Production.matter_id == matter_id)
    )
    productions = prod_result.scalars().all()

    # Audit chain verification
    audit_service = AuditService()
    chain_valid, chain_details = await audit_service.verify_chain(db=db, matter_id=matter_id)
    audit_count = chain_details.get("entries_checked", 0)

    # TAR metrics stub
    tar_metrics = None

    return DefensibilityReport(
        matter_id=matter.id,
        matter_name=matter.name,
        generated_at=datetime.now(timezone.utc),
        total_documents=total_docs,
        total_reviewed=reviewed_docs,
        review_methodology="Technology Assisted Review (CAL) with manual QC",
        tar_metrics=tar_metrics,
        privilege_log_count=priv_count,
        productions=[
            {
                "id": p.id,
                "matter_id": p.matter_id,
                "name": p.name,
                "status": p.status.value,
                "bates_prefix": p.bates_prefix,
                "bates_start": p.bates_start,
                "bates_end": p.bates_end,
                "total_documents": p.total_documents,
                "total_pages": p.total_pages,
                "production_format": p.production_format,
                "load_file_format": p.load_file_format,
                "delivered_to": p.delivered_to,
                "delivered_at": p.delivered_at,
                "created_at": p.created_at,
            }
            for p in productions
        ],
        audit_chain_valid=chain_valid,
        audit_entry_count=audit_count,
        key_dates=matter.key_date_ranges or {},
        methodology_summary=(
            f"Review of {total_docs} documents from {matter.name} using "
            f"Technology Assisted Review with continuous active learning. "
            f"{reviewed_docs} documents reviewed, {priv_count} privileged documents logged. "
            f"Audit trail contains {audit_count} hash-chained entries; chain integrity: {'valid' if chain_valid else 'INVALID'}."
        ),
    )
