"""Audit log endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_permission
from app.database import get_db
from app.schemas import AuditEntryResponse, AuditListResponse
from app.services.audit_service import get_audit_entries, get_audit_summary, format_audit_for_export

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("", response_model=AuditListResponse)
async def list_audit_entries(
    case_id: Optional[uuid.UUID] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("audit:read")),
):
    """List audit entries with filters."""
    entries, total = await get_audit_entries(
        db=db, case_id=case_id, user_id=user_id,
        action=action, resource_type=resource_type,
        start_date=start_date, end_date=end_date,
        page=page, page_size=page_size,
    )
    return AuditListResponse(
        entries=[AuditEntryResponse.model_validate(e) for e in entries],
        total=total, page=page, page_size=page_size,
    )


@router.get("/summary")
async def audit_summary(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("audit:read")),
):
    """Get audit activity summary."""
    return await get_audit_summary(db=db, days=days)


@router.get("/export")
async def export_audit(
    case_id: Optional[uuid.UUID] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_permission("audit:export")),
):
    """Export audit entries as JSON."""
    entries, _ = await get_audit_entries(
        db=db, case_id=case_id, start_date=start_date,
        end_date=end_date, page=1, page_size=10000,
    )
    return format_audit_for_export(entries)
