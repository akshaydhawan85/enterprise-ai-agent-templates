"""Audit log query endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, require_admin, require_analyst
from ..database import get_session
from ..schemas import AuditLogOut
from ..services.audit_service import count_audit_logs, get_audit_logs

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=list[AuditLogOut])
async def list_audit_logs(
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_analyst)],
    resource_type: str | None = None,
    resource_id: str | None = None,
    user_id: str | None = None,
    action: str | None = None,
    since: datetime | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
):
    """Query audit logs with filters."""
    logs = await get_audit_logs(
        session,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        action=action,
        since=since,
        limit=limit,
        offset=offset,
    )
    return logs


@router.get("/count")
async def audit_log_count(
    session: Annotated[AsyncSession, Depends(get_session)],
    _user: Annotated[CurrentUser, Depends(require_analyst)],
    resource_type: str | None = None,
    user_id: str | None = None,
    since: datetime | None = None,
):
    """Get count of audit log entries."""
    total = await count_audit_logs(session, resource_type=resource_type, user_id=user_id, since=since)
    return {"count": total}
