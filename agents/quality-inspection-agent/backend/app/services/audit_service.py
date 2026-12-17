"""Audit logging service for tracking all quality system actions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog


async def log_action(
    db: AsyncSession,
    action: str,
    entity_type: str,
    entity_id: str,
    user_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Record an action in the audit log.

    Args:
        db: Database session.
        action: Action performed (e.g., "create", "update", "delete", "approve").
        entity_type: Type of entity affected (e.g., "inspection", "capa", "supplier").
        entity_id: ID of the entity affected.
        user_id: ID of the user who performed the action.
        details: Additional details about the action.
        ip_address: IP address of the request.

    Returns:
        Created AuditLog record.
    """
    entry = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=user_id,
        details=details,
        ip_address=ip_address,
        timestamp=datetime.utcnow(),
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_audit_trail(
    db: AsyncSession,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    since: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    """Query the audit log with optional filters.

    Args:
        db: Database session.
        entity_type: Filter by entity type.
        entity_id: Filter by entity ID.
        user_id: Filter by user ID.
        action: Filter by action type.
        since: Only entries after this timestamp.
        limit: Maximum results to return.
        offset: Pagination offset.

    Returns:
        List of matching AuditLog records.
    """
    query = select(AuditLog).order_by(desc(AuditLog.timestamp))

    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
    if entity_id:
        query = query.where(AuditLog.entity_id == entity_id)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
    if action:
        query = query.where(AuditLog.action == action)
    if since:
        query = query.where(AuditLog.timestamp >= since)

    query = query.offset(offset).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_entity_history(
    db: AsyncSession,
    entity_type: str,
    entity_id: str,
) -> list[dict[str, Any]]:
    """Get complete action history for a specific entity.

    Args:
        db: Database session.
        entity_type: Entity type.
        entity_id: Entity ID.

    Returns:
        List of audit entries as dictionaries.
    """
    entries = await get_audit_trail(db, entity_type=entity_type, entity_id=entity_id, limit=500)
    return [
        {
            "id": e.id,
            "action": e.action,
            "user_id": e.user_id,
            "details": e.details,
            "ip_address": e.ip_address,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        }
        for e in entries
    ]


async def get_user_activity(
    db: AsyncSession,
    user_id: str,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Get recent activity for a specific user."""
    entries = await get_audit_trail(db, user_id=user_id, limit=limit)
    return [
        {
            "id": e.id,
            "action": e.action,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "details": e.details,
            "timestamp": e.timestamp.isoformat() if e.timestamp else None,
        }
        for e in entries
    ]


def format_audit_entry(entry: AuditLog) -> str:
    """Format an audit log entry as a human-readable string."""
    ts = entry.timestamp.strftime("%Y-%m-%d %H:%M:%S") if entry.timestamp else "unknown"
    user = entry.user_id or "system"
    return f"[{ts}] {user} {entry.action} {entry.entity_type} {entry.entity_id}"
