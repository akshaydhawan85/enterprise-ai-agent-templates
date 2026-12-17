"""Audit log routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.database import get_db
from app.models import User, UserRole
from app.schemas import AuditLogResponse
from app.services.audit_service import get_audit_logs, get_audit_summary

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("/logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    resource_type: str | None = None,
    resource_id: str | None = None,
    user_id: str | None = None,
    action: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CPO, UserRole.ADMIN)),
):
    """Retrieve audit logs with optional filters."""
    logs = await get_audit_logs(
        db, resource_type=resource_type, resource_id=resource_id,
        user_id=user_id, action=action, limit=limit, offset=offset,
    )
    return logs


@router.get("/summary")
async def audit_summary(
    hours: int = 24,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CPO, UserRole.ADMIN)),
):
    """Get audit activity summary."""
    return await get_audit_summary(db, hours=hours)
