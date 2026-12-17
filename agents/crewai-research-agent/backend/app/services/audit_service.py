"""Audit service -- record all significant actions for compliance and traceability."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog


class AuditService:
    """Create and query audit log entries."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def log(
        self,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        user_id: str | None = None,
        details: str | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """Write an audit log entry.

        Args:
            action: The action performed (e.g. 'create_project', 'kickoff_crew',
                    'view_report', 'login', 'export_report').
            resource_type: The type of resource acted upon (e.g. 'project', 'crew',
                          'report', 'user').
            resource_id: Optional identifier for the specific resource.
            user_id: The user who performed the action.
            details: Optional JSON or text with additional context.
            ip_address: The client IP address.

        Returns:
            The created AuditLog record.
        """
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
        )
        self.db.add(entry)
        await self.db.flush()
        await self.db.refresh(entry)
        return entry

    async def get_logs(
        self,
        resource_type: str | None = None,
        resource_id: str | None = None,
        user_id: str | None = None,
        action: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[AuditLog], int]:
        """Query audit logs with optional filters.

        Returns:
            Tuple of (log entries, total count matching filters).
        """
        query = select(AuditLog)
        count_query = select(func.count(AuditLog.id))

        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
            count_query = count_query.where(AuditLog.resource_type == resource_type)
        if resource_id:
            query = query.where(AuditLog.resource_id == resource_id)
            count_query = count_query.where(AuditLog.resource_id == resource_id)
        if user_id:
            query = query.where(AuditLog.user_id == user_id)
            count_query = count_query.where(AuditLog.user_id == user_id)
        if action:
            query = query.where(AuditLog.action == action)
            count_query = count_query.where(AuditLog.action == action)

        query = query.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit)  # type: ignore[attr-defined]

        result = await self.db.execute(query)
        logs = list(result.scalars().all())

        count_result = await self.db.execute(count_query)
        total = count_result.scalar() or 0

        return logs, total
