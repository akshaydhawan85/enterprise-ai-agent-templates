"""Audit logging service — records all merchandising actions for compliance and traceability."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import AuditLog, AuditAction

logger = logging.getLogger(__name__)


async def record_audit(
    session: AsyncSession,
    user_id: uuid.UUID,
    action: AuditAction,
    entity_type: str,
    entity_id: str,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    """Record an audit log entry within an existing session transaction."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session.add(entry)
    await session.flush()
    logger.info(
        "Audit: user=%s action=%s entity=%s/%s",
        user_id,
        action.value,
        entity_type,
        entity_id,
    )
    return entry


async def record_audit_standalone(
    user_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> dict[str, Any]:
    """Record an audit log entry using a standalone session (for use from tools/services)."""
    async with get_session_context() as session:
        entry = AuditLog(
            user_id=uuid.UUID(user_id),
            action=AuditAction(action),
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=ip_address,
        )
        session.add(entry)
        await session.flush()

        return {
            "id": str(entry.id),
            "user_id": user_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "created_at": entry.created_at.isoformat() if entry.created_at else datetime.now(timezone.utc).isoformat(),
        }


async def get_audit_logs(
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Query audit logs with optional filters."""
    async with get_session_context() as session:
        query = select(AuditLog).order_by(desc(AuditLog.created_at))

        if entity_type:
            query = query.where(AuditLog.entity_type == entity_type)
        if entity_id:
            query = query.where(AuditLog.entity_id == entity_id)
        if user_id:
            query = query.where(AuditLog.user_id == uuid.UUID(user_id))
        if action:
            query = query.where(AuditLog.action == AuditAction(action))

        query = query.offset(offset).limit(limit)
        result = await session.execute(query)
        logs = result.scalars().all()

        return {
            "logs": [
                {
                    "id": str(log.id),
                    "user_id": str(log.user_id),
                    "action": log.action.value,
                    "entity_type": log.entity_type,
                    "entity_id": log.entity_id,
                    "details": log.details,
                    "ip_address": log.ip_address,
                    "created_at": log.created_at.isoformat() if log.created_at else None,
                }
                for log in logs
            ],
            "count": len(logs),
            "offset": offset,
            "limit": limit,
        }


async def get_entity_history(
    entity_type: str,
    entity_id: str,
) -> dict[str, Any]:
    """Get complete audit history for a specific entity."""
    async with get_session_context() as session:
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
            .order_by(AuditLog.created_at)
        )
        logs = result.scalars().all()

        timeline = []
        for log in logs:
            timeline.append({
                "id": str(log.id),
                "action": log.action.value,
                "user_id": str(log.user_id),
                "details": log.details,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            })

        return {
            "entity_type": entity_type,
            "entity_id": entity_id,
            "total_events": len(timeline),
            "timeline": timeline,
            "first_event": timeline[0]["created_at"] if timeline else None,
            "last_event": timeline[-1]["created_at"] if timeline else None,
        }
