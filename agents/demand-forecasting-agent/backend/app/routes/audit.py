"""Audit log query routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_roles
from ..database import get_session
from ..models import UserRole
from ..schemas import AuditLogOut, AuditQuery, UserInfo
from ..services.audit_service import count_audit_log, query_audit_log

router = APIRouter(prefix="/audit", tags=["audit"])


@router.post("/query", response_model=list[AuditLogOut])
async def query_logs(
    body: AuditQuery,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.ADMIN, UserRole.DEMAND_PLANNER)),
):
    """Query the audit log with filters."""
    logs = await query_audit_log(
        session,
        user=body.user,
        action=body.action,
        resource_type=body.resource_type,
        from_date=body.from_date,
        to_date=body.to_date,
        limit=body.limit,
        offset=body.offset,
    )
    return logs


@router.get("/count")
async def count_logs(
    user_filter: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: UserInfo = Depends(require_roles(UserRole.ADMIN)),
):
    """Get count of audit log entries matching filters."""
    count = await count_audit_log(
        session,
        user=user_filter,
        action=action,
        resource_type=resource_type,
    )
    return {"count": count}
