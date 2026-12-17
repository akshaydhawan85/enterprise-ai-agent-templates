"""Audit logging service for procurement operations."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def log_action(
    db: AsyncSession,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    user_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    """Record an audit log entry."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=json.dumps(details) if details else None,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_audit_logs(
    db: AsyncSession,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    """Retrieve audit logs with optional filters."""
    query = select(AuditLog)

    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
    if resource_id:
        query = query.where(AuditLog.resource_id == resource_id)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
    if action:
        query = query.where(AuditLog.action == action)

    query = query.order_by(desc(AuditLog.created_at)).limit(limit).offset(offset)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_audit_summary(
    db: AsyncSession,
    hours: int = 24,
) -> dict[str, Any]:
    """Get audit activity summary for the specified time window."""
    cutoff = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0
    )
    query = select(AuditLog).where(AuditLog.created_at >= cutoff)
    result = await db.execute(query)
    logs = list(result.scalars().all())

    action_counts: dict[str, int] = {}
    resource_counts: dict[str, int] = {}
    user_counts: dict[str, int] = {}

    for log in logs:
        action_counts[log.action] = action_counts.get(log.action, 0) + 1
        resource_counts[log.resource_type] = resource_counts.get(log.resource_type, 0) + 1
        if log.user_id:
            user_counts[log.user_id] = user_counts.get(log.user_id, 0) + 1

    return {
        "total_events": len(logs),
        "time_window_hours": hours,
        "by_action": action_counts,
        "by_resource": resource_counts,
        "by_user": user_counts,
    }
