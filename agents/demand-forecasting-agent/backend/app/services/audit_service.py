"""Audit logging service for all agent actions."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog


async def log_action(
    session: AsyncSession,
    *,
    user: str,
    role: str | None = None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    detail: str = "",
    ip_address: str = "",
    tool_name: str | None = None,
    input_summary: str = "",
    output_summary: str = "",
) -> AuditLog:
    """Persist an audit record."""
    entry = AuditLog(
        user=user,
        role=role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        detail=detail,
        ip_address=ip_address,
        tool_name=tool_name,
        input_summary=input_summary,
        output_summary=output_summary,
    )
    session.add(entry)
    await session.commit()
    await session.refresh(entry)
    return entry


async def query_audit_log(
    session: AsyncSession,
    *,
    user: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditLog]:
    """Query audit log with optional filters."""
    stmt = select(AuditLog).order_by(AuditLog.timestamp.desc())

    if user:
        stmt = stmt.where(AuditLog.user == user)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if from_date:
        stmt = stmt.where(AuditLog.timestamp >= from_date)
    if to_date:
        stmt = stmt.where(AuditLog.timestamp <= to_date)

    stmt = stmt.offset(offset).limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def count_audit_log(
    session: AsyncSession,
    *,
    user: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> int:
    """Return total count matching the filters."""
    from sqlalchemy import func

    stmt = select(func.count(AuditLog.id))
    if user:
        stmt = stmt.where(AuditLog.user == user)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if from_date:
        stmt = stmt.where(AuditLog.timestamp >= from_date)
    if to_date:
        stmt = stmt.where(AuditLog.timestamp <= to_date)

    result = await session.execute(stmt)
    return result.scalar() or 0
