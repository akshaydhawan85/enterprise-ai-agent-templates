"""Audit log API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_quality_manager
from ..database import get_db
from ..models import User
from ..schemas import AuditLogOut
from ..services.audit_service import get_audit_trail, get_entity_history, get_user_activity

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("/", response_model=list[AuditLogOut])
async def list_audit_logs(
    user: Annotated[User, Depends(require_quality_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    since: datetime | None = None,
    limit: int = Query(50, le=500),
    offset: int = 0,
):
    entries = await get_audit_trail(
        db, entity_type=entity_type, entity_id=entity_id, action=action,
        since=since, limit=limit, offset=offset,
    )
    return entries


@router.get("/entity/{entity_type}/{entity_id}")
async def entity_audit_trail(
    entity_type: str,
    entity_id: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await get_entity_history(db, entity_type, entity_id)


@router.get("/user/{user_id}")
async def user_audit_trail(
    user_id: str,
    user: Annotated[User, Depends(require_quality_manager)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(50, le=200),
):
    return await get_user_activity(db, user_id, limit)
