"""Audit log routes."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_any_role
from app.database import get_db
from app.models import User
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs")
async def list_audit_logs(
    user_id: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Query audit logs with filtering and pagination."""
    service = AuditService(db)
    return await service.get_logs(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )


@router.get("/summary")
async def get_activity_summary(
    lookback_days: int = Query(30),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get activity summary for the specified period."""
    service = AuditService(db)
    return await service.get_activity_summary(lookback_days=lookback_days)
