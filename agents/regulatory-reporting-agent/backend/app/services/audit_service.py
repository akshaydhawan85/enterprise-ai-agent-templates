"""Audit trail service for regulatory compliance.

Records all actions on reports, filings, and validations for
SOX compliance and regulatory examination support.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditAction, AuditLog


class AuditService:
    """Record and query audit log entries."""

    async def log(
        self,
        session: AsyncSession,
        action: AuditAction,
        resource_type: str,
        resource_id: Optional[str] = None,
        user_id: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Create an audit log entry."""
        entry = AuditLog(
            id=uuid.uuid4(),
            user_id=uuid.UUID(user_id) if user_id else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        session.add(entry)
        await session.flush()
        return entry

    async def query(
        self,
        session: AsyncSession,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[AuditAction] = None,
        user_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditLog]:
        """Query audit log with filters."""
        stmt = select(AuditLog)

        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        if resource_id:
            stmt = stmt.where(AuditLog.resource_id == resource_id)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if user_id:
            stmt = stmt.where(AuditLog.user_id == uuid.UUID(user_id))
        if start_date:
            stmt = stmt.where(AuditLog.timestamp >= start_date)
        if end_date:
            stmt = stmt.where(AuditLog.timestamp <= end_date)

        stmt = stmt.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_resource_history(
        self,
        session: AsyncSession,
        resource_type: str,
        resource_id: str,
    ) -> list[AuditLog]:
        """Get full audit history for a specific resource."""
        return await self.query(
            session,
            resource_type=resource_type,
            resource_id=resource_id,
            limit=1000,
        )

    async def get_user_activity(
        self,
        session: AsyncSession,
        user_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
    ) -> list[AuditLog]:
        """Get audit entries for a specific user."""
        return await self.query(
            session,
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
        )

    async def count_actions(
        self,
        session: AsyncSession,
        resource_type: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict[str, int]:
        """Count audit entries by action type."""
        entries = await self.query(
            session,
            resource_type=resource_type,
            start_date=start_date,
            end_date=end_date,
            limit=10000,
        )
        counts: dict[str, int] = {}
        for entry in entries:
            action_name = entry.action.value if hasattr(entry.action, "value") else str(entry.action)
            counts[action_name] = counts.get(action_name, 0) + 1
        return counts


def create_audit_detail(
    action_description: str,
    before: Optional[dict[str, Any]] = None,
    after: Optional[dict[str, Any]] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build a structured audit detail dict."""
    detail: dict[str, Any] = {"description": action_description}
    if before is not None:
        detail["before"] = before
    if after is not None:
        detail["after"] = after
    if metadata is not None:
        detail["metadata"] = metadata
    detail["timestamp"] = datetime.now(timezone.utc).isoformat()
    return detail
