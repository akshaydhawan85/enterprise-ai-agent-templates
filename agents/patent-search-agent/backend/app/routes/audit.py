"""Audit log routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import require_admin, require_any_role
from ..database import get_session
from ..models import User
from ..schemas import AuditListOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditListOut)
async def list_audit_entries(
    resource_type: Optional[str] = Query(None),
    resource_id: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """List audit log entries (admin only)."""
    audit = AuditService(session)
    entries, total = await audit.get_entries(
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        start_date=start_date,
        end_date=end_date,
        offset=offset,
        limit=limit,
    )
    return AuditListOut(entries=entries, total=total)


@router.get("/my", response_model=AuditListOut)
async def list_my_audit_entries(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """List current user's audit entries."""
    audit = AuditService(session)
    entries, total = await audit.get_entries(user_id=user.id, offset=offset, limit=limit)
    return AuditListOut(entries=entries, total=total)


@router.get("/resource/{resource_type}/{resource_id}", response_model=AuditListOut)
async def get_resource_audit(
    resource_type: str,
    resource_id: str,
    user: User = Depends(require_any_role),
    session: AsyncSession = Depends(get_session),
):
    """Get audit history for a specific resource."""
    audit = AuditService(session)
    entries = await audit.get_resource_history(resource_type, resource_id)
    return AuditListOut(entries=entries, total=len(entries))
