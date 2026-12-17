"""Audit log endpoints -- query audit trail for compliance and traceability."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import require_admin
from ..database import get_db
from ..models import User
from ..schemas import AuditLogListResponse, AuditLogResponse
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    resource_type: str | None = Query(None, description="Filter by resource type (project, crew, report, user)"),
    resource_id: str | None = Query(None, description="Filter by specific resource ID"),
    user_id: str | None = Query(None, description="Filter by user who performed the action"),
    action: str | None = Query(None, description="Filter by action (create_project, kickoff_crew, etc.)"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Query audit logs (admin only).

    Supports filtering by resource type, resource ID, user, and action.
    Results are ordered by timestamp descending (newest first).
    """
    audit = AuditService(db)
    logs, total = await audit.get_logs(
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        action=action,
        limit=limit,
        offset=offset,
    )

    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
    )
