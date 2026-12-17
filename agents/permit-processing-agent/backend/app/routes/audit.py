"""Audit log query endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import require_staff
from ..database import get_db
from ..models import AuditAction, User
from ..schemas import AuditLogListResponse, AuditLogResponse
from ..services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    action: Optional[AuditAction] = None,
    user_id: Optional[uuid.UUID] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Search audit logs."""
    service = AuditService(db)
    items, total = await service.search(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        user_id=user_id,
        page=page,
        page_size=page_size,
    )
    return AuditLogListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/entity/{entity_type}/{entity_id}", response_model=AuditLogListResponse)
async def get_entity_audit(
    entity_type: str,
    entity_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Get audit history for a specific entity."""
    service = AuditService(db)
    items, total = await service.get_by_entity(entity_type, entity_id, page, page_size)
    return AuditLogListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/recent", response_model=list[AuditLogResponse])
async def get_recent_audit(
    limit: int = Query(100, ge=1, le=500),
    action: Optional[AuditAction] = None,
    user: User = Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    """Get recent audit log entries."""
    service = AuditService(db)
    return await service.get_recent(limit=limit, action_filter=action)
