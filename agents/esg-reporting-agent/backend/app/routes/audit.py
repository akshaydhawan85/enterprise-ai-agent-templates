"""Audit trail routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, require_admin, require_officer_or_admin
from ..database import get_session
from ..models import AuditAction
from ..schemas import AuditLogResponse
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])
audit_svc = AuditService()


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_entries(
    resource_type: Optional[str] = None,
    resource_id: Optional[uuid.UUID] = None,
    action: Optional[AuditAction] = None,
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """List audit log entries with optional filters."""
    entries = await audit_svc.get_audit_log(
        session,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        limit=limit,
        offset=offset,
    )
    return entries


@router.get("/resource/{resource_type}/{resource_id}", response_model=list[AuditLogResponse])
async def get_resource_audit_history(
    resource_type: str,
    resource_id: uuid.UUID,
    user: CurrentUser = Depends(require_officer_or_admin),
    session: AsyncSession = Depends(get_session),
):
    """Get complete audit history for a specific resource."""
    return await audit_svc.get_resource_history(session, resource_type, resource_id)


@router.get("/user/{user_id}", response_model=list[AuditLogResponse])
async def get_user_audit_activity(
    user_id: uuid.UUID,
    limit: int = Query(50, le=500),
    user: CurrentUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """Get audit trail for a specific user."""
    return await audit_svc.get_user_activity(session, user_id, limit)


@router.get("/summary")
async def get_audit_summary(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    user: CurrentUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """Get audit activity summary."""
    return await audit_svc.get_audit_summary(session, start_date, end_date)
