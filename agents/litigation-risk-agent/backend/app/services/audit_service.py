"""Audit logging service for tracking all system actions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditEntry


async def create_audit_entry(
    db: AsyncSession,
    user_id: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    case_id: Optional[uuid.UUID] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditEntry:
    """Create a new audit log entry.

    Args:
        db: Async database session.
        user_id: ID of the user performing the action.
        action: Action being performed (create, read, update, delete, assess, analyze).
        resource_type: Type of resource (case, risk_assessment, damages_analysis, etc.).
        resource_id: ID of the specific resource.
        case_id: Optional associated case ID.
        details: Additional details about the action.
        ip_address: Client IP address.
        user_agent: Client user agent string.

    Returns:
        Created AuditEntry.
    """
    entry = AuditEntry(
        id=uuid.uuid4(),
        case_id=case_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        details=details or {},
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_audit_entries(
    db: AsyncSession,
    case_id: Optional[uuid.UUID] = None,
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[AuditEntry], int]:
    """Query audit entries with filters and pagination.

    Returns:
        Tuple of (list of entries, total count).
    """
    query = select(AuditEntry)
    count_query = select(func.count(AuditEntry.id))

    if case_id:
        query = query.where(AuditEntry.case_id == case_id)
        count_query = count_query.where(AuditEntry.case_id == case_id)
    if user_id:
        query = query.where(AuditEntry.user_id == user_id)
        count_query = count_query.where(AuditEntry.user_id == user_id)
    if action:
        query = query.where(AuditEntry.action == action)
        count_query = count_query.where(AuditEntry.action == action)
    if resource_type:
        query = query.where(AuditEntry.resource_type == resource_type)
        count_query = count_query.where(AuditEntry.resource_type == resource_type)
    if start_date:
        query = query.where(AuditEntry.created_at >= start_date)
        count_query = count_query.where(AuditEntry.created_at >= start_date)
    if end_date:
        query = query.where(AuditEntry.created_at <= end_date)
        count_query = count_query.where(AuditEntry.created_at <= end_date)

    # Get total count
    result = await db.execute(count_query)
    total = result.scalar_one()

    # Get paginated results
    offset = (page - 1) * page_size
    query = query.order_by(desc(AuditEntry.created_at)).offset(offset).limit(page_size)
    result = await db.execute(query)
    entries = list(result.scalars().all())

    return entries, total


async def get_audit_summary(
    db: AsyncSession,
    days: int = 30,
) -> dict[str, Any]:
    """Get audit activity summary for the last N days.

    Returns:
        Summary with action counts, top users, and activity timeline.
    """
    cutoff = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    from datetime import timedelta
    cutoff = cutoff - timedelta(days=days)

    # Action counts
    action_query = (
        select(AuditEntry.action, func.count(AuditEntry.id).label("count"))
        .where(AuditEntry.created_at >= cutoff)
        .group_by(AuditEntry.action)
    )
    result = await db.execute(action_query)
    action_counts = {row[0]: row[1] for row in result.all()}

    # Top users
    user_query = (
        select(AuditEntry.user_id, func.count(AuditEntry.id).label("count"))
        .where(AuditEntry.created_at >= cutoff)
        .group_by(AuditEntry.user_id)
        .order_by(desc("count"))
        .limit(10)
    )
    result = await db.execute(user_query)
    top_users = [{"user_id": row[0], "action_count": row[1]} for row in result.all()]

    # Resource type breakdown
    resource_query = (
        select(AuditEntry.resource_type, func.count(AuditEntry.id).label("count"))
        .where(AuditEntry.created_at >= cutoff)
        .group_by(AuditEntry.resource_type)
    )
    result = await db.execute(resource_query)
    resource_counts = {row[0]: row[1] for row in result.all()}

    # Total entries in period
    total_query = (
        select(func.count(AuditEntry.id))
        .where(AuditEntry.created_at >= cutoff)
    )
    result = await db.execute(total_query)
    total = result.scalar_one()

    return {
        "period_days": days,
        "total_entries": total,
        "action_counts": action_counts,
        "top_users": top_users,
        "resource_counts": resource_counts,
    }


def format_audit_for_export(entries: list[AuditEntry]) -> list[dict[str, Any]]:
    """Format audit entries for CSV/JSON export.

    Returns:
        List of dictionaries suitable for export.
    """
    return [
        {
            "id": str(entry.id),
            "timestamp": entry.created_at.isoformat() if entry.created_at else "",
            "user_id": entry.user_id,
            "action": entry.action,
            "resource_type": entry.resource_type,
            "resource_id": entry.resource_id or "",
            "case_id": str(entry.case_id) if entry.case_id else "",
            "details": entry.details or {},
            "ip_address": entry.ip_address or "",
        }
        for entry in entries
    ]
