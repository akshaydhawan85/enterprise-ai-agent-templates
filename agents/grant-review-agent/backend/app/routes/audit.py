"""Audit log routes."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_admin
from ..database import get_session
from ..models import AuditAction
from ..schemas import AuditLogOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/", response_model=List[AuditLogOut])
async def list_audit_logs(
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    user_id: Optional[uuid.UUID] = None,
    action: Optional[str] = None,
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    current_user: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """Query audit log entries (admin only)."""
    action_enum = AuditAction(action) if action else None
    logs = await AuditService.get_logs(
        session,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        action=action_enum,
        limit=limit,
        offset=offset,
    )
    return logs


@router.get("/resource/{resource_type}/{resource_id}", response_model=List[AuditLogOut])
async def get_resource_history(
    resource_type: str,
    resource_id: str,
    current_user: dict = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get complete audit history for a specific resource."""
    return await AuditService.get_resource_history(session, resource_type, resource_id)


@router.get("/user/{user_id}", response_model=List[AuditLogOut])
async def get_user_activity(
    user_id: uuid.UUID,
    limit: int = Query(50, le=200),
    current_user: dict = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    """Get recent audit activity for a specific user (admin only)."""
    return await AuditService.get_user_activity(session, user_id, limit)
