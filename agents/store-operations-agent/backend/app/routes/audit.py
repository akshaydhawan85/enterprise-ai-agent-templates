"""Audit log routes."""

from __future__ import annotations

import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, get_current_user, require_roles, require_same_store_or_admin
from app.database import get_db
from app.models import AuditAction, AuditLog, Role
from app.schemas import AuditLogResponse, PaginatedResponse

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/{store_id}/logs", response_model=List[AuditLogResponse])
async def list_audit_logs(
    store_id: uuid.UUID,
    action: Optional[AuditAction] = Query(None),
    entity_type: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN, Role.DISTRICT_MANAGER, Role.STORE_MANAGER])),
):
    """List audit logs for a store with filtering and pagination."""
    require_same_store_or_admin(user, store_id)

    stmt = select(AuditLog).where(AuditLog.store_id == store_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)

    stmt = stmt.order_by(AuditLog.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/global", response_model=List[AuditLogResponse])
async def list_global_audit_logs(
    action: Optional[AuditAction] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(require_roles([Role.ADMIN])),
):
    """List all audit logs across stores (admin only)."""
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at <= date_to)
    stmt = stmt.order_by(AuditLog.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    return result.scalars().all()
