"""Audit log endpoints."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, get_current_user, require_reviewer
from ..database import get_session
from ..schemas import AuditLogOut
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Query audit logs with optional filters."""
    logs = await AuditService.query(
        session,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        action=action,
        limit=limit,
        offset=offset,
    )
    return logs


@router.get("/logs/application/{application_id}", response_model=list[AuditLogOut])
async def get_application_audit_trail(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Get complete audit trail for an application."""
    logs = await AuditService.query(
        session,
        resource_type="application",
        resource_id=str(application_id),
    )
    return logs


@router.get("/logs/case/{case_id}", response_model=list[AuditLogOut])
async def get_case_audit_trail(
    case_id: UUID,
    session: AsyncSession = Depends(get_session),
    current_user: CurrentUser = Depends(get_current_user),
):
    """Get complete audit trail for a case."""
    logs = await AuditService.query(
        session,
        resource_type="case",
        resource_id=str(case_id),
    )
    return logs
