"""Audit trail and compliance report endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, require_roles
from app.database import get_db
from app.schemas import AuditEntryOut, AuditReportRequest, AuditReportResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/entries", response_model=list[AuditEntryOut])
async def list_audit_entries(
    encounter_id: Optional[uuid.UUID] = Query(None),
    action: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("auditor", "admin")),
):
    """List audit trail entries with optional filters."""
    audit_svc = AuditService(db)
    action_filter = [action] if action else None
    entries, total = await audit_svc.get_entries(
        encounter_id=encounter_id,
        action_filter=action_filter,
        limit=limit,
        offset=offset,
    )
    return entries


@router.post("/report", response_model=AuditReportResponse)
async def generate_audit_report(
    body: AuditReportRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("auditor", "admin")),
):
    """Generate a compliance audit report for a date range."""
    audit_svc = AuditService(db)
    entries, total = await audit_svc.get_entries(
        encounter_id=body.encounter_id,
        action_filter=body.action_filter,
        start_date=body.start_date,
        end_date=body.end_date,
        limit=10000,
    )
    chain_result = await audit_svc.verify_chain(
        start_date=body.start_date,
        end_date=body.end_date,
        encounter_id=body.encounter_id,
    )
    return AuditReportResponse(
        entries=entries,
        total_count=total,
        chain_valid=chain_result["valid"],
        period_start=body.start_date,
        period_end=body.end_date,
    )


@router.get("/verify-chain", response_model=dict)
async def verify_audit_chain(
    encounter_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("auditor", "admin")),
):
    """Verify the integrity of the hash-chained audit trail."""
    audit_svc = AuditService(db)
    result = await audit_svc.verify_chain(encounter_id=encounter_id)
    return result


@router.get("/compliance-report", response_model=dict)
async def get_compliance_report(
    start_date: str = Query(..., description="ISO datetime"),
    end_date: str = Query(..., description="ISO datetime"),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles("auditor", "admin")),
):
    """Generate a comprehensive compliance report."""
    from datetime import datetime
    start = datetime.fromisoformat(start_date)
    end = datetime.fromisoformat(end_date)
    audit_svc = AuditService(db)
    return await audit_svc.generate_compliance_report(start, end)
