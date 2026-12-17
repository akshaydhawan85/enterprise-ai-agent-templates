"""Audit log endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_roles
from app.database import get_db
from app.models import User, UserRole
from app.schemas import AuditLogQuery, AuditLogResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs", response_model=List[AuditLogResponse])
async def query_audit_logs(
    user_id: str = None,
    resource_type: str = None,
    resource_id: str = None,
    action: str = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN])
    ),
):
    """Query audit logs with optional filters."""
    service = AuditService(db)
    logs = await service.get_logs(
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        limit=limit,
        offset=offset,
    )
    return logs


@router.get("/logs/resource/{resource_type}/{resource_id}", response_model=List[AuditLogResponse])
async def get_resource_audit(
    resource_type: str,
    resource_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN])
    ),
):
    """Get audit trail for a specific resource."""
    service = AuditService(db)
    return await service.get_logs_for_resource(resource_type, resource_id)


@router.get("/logs/user/{user_id}", response_model=List[AuditLogResponse])
async def get_user_audit(
    user_id: str,
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.COMPLIANCE_OFFICER, UserRole.ADMIN])
    ),
):
    """Get recent activity for a user."""
    service = AuditService(db)
    return await service.get_user_activity(user_id, days=days)
