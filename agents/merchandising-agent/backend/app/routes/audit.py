"""Audit log API routes."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.auth import require_permission
from app.models import User
from app.services.audit_service import get_audit_logs, get_entity_history

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs")
async def list_audit_logs(
    entity_type: Optional[str] = Query(None, description="Filter by entity type"),
    entity_id: Optional[str] = Query(None, description="Filter by entity ID"),
    user_id: Optional[uuid.UUID] = Query(None, description="Filter by user ID"),
    action: Optional[str] = Query(None, description="Filter by action"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(require_permission("audit:read")),
):
    """Query audit logs with optional filters. Requires merch_director or admin role."""
    return await get_audit_logs(
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=str(user_id) if user_id else None,
        action=action,
        limit=limit,
        offset=offset,
    )


@router.get("/entity/{entity_type}/{entity_id}")
async def entity_audit_history(
    entity_type: str,
    entity_id: str,
    current_user: User = Depends(require_permission("audit:read")),
):
    """Get complete audit history for a specific entity."""
    return await get_entity_history(entity_type=entity_type, entity_id=entity_id)
