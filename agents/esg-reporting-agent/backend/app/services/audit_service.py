"""Audit trail service for ESG reporting operations.

Captures all CRUD and generation events with user context for
regulatory compliance and internal governance.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditAction, AuditLog


class AuditService:
    """Service for managing the ESG audit trail."""

    async def log_action(
        self,
        session: AsyncSession,
        action: AuditAction,
        resource_type: str,
        resource_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        details: Optional[dict[str, Any]] = None,
        ip_address: Optional[str] = None,
    ) -> AuditLog:
        """Record an audit log entry.

        Args:
            session: Database session.
            action: Action performed (create, update, delete, generate, approve, publish).
            resource_type: Type of resource affected (metric, report, target, etc.).
            resource_id: UUID of the affected resource.
            user_id: UUID of the user performing the action.
            details: Additional context about the action.
            ip_address: Client IP address.
        """
        entry = AuditLog(
            id=uuid.uuid4(),
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
            timestamp=datetime.now(timezone.utc),
        )
        session.add(entry)
        await session.flush()
        return entry

    async def get_audit_log(
        self,
        session: AsyncSession,
        resource_type: Optional[str] = None,
        resource_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        action: Optional[AuditAction] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditLog]:
        """Query audit log entries with filters.

        Args:
            session: Database session.
            resource_type: Filter by resource type.
            resource_id: Filter by specific resource.
            user_id: Filter by user.
            action: Filter by action type.
            start_date: Filter entries after this date.
            end_date: Filter entries before this date.
            limit: Maximum entries to return.
            offset: Pagination offset.
        """
        conditions = []
        if resource_type:
            conditions.append(AuditLog.resource_type == resource_type)
        if resource_id:
            conditions.append(AuditLog.resource_id == resource_id)
        if user_id:
            conditions.append(AuditLog.user_id == user_id)
        if action:
            conditions.append(AuditLog.action == action)
        if start_date:
            conditions.append(AuditLog.timestamp >= start_date)
        if end_date:
            conditions.append(AuditLog.timestamp <= end_date)

        query = (
            select(AuditLog)
            .where(and_(*conditions) if conditions else True)
            .order_by(desc(AuditLog.timestamp))
            .limit(limit)
            .offset(offset)
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    async def get_resource_history(
        self,
        session: AsyncSession,
        resource_type: str,
        resource_id: uuid.UUID,
    ) -> list[AuditLog]:
        """Get complete audit history for a specific resource."""
        return await self.get_audit_log(
            session, resource_type=resource_type, resource_id=resource_id
        )

    async def get_user_activity(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 50,
    ) -> list[AuditLog]:
        """Get recent activity for a specific user."""
        return await self.get_audit_log(session, user_id=user_id, limit=limit)

    async def get_audit_summary(
        self,
        session: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Get audit activity summary for a time period."""
        entries = await self.get_audit_log(
            session, start_date=start_date, end_date=end_date, limit=10000
        )

        action_counts: dict[str, int] = {}
        resource_counts: dict[str, int] = {}
        user_counts: dict[str, int] = {}

        for entry in entries:
            action_counts[entry.action.value] = action_counts.get(entry.action.value, 0) + 1
            resource_counts[entry.resource_type] = resource_counts.get(entry.resource_type, 0) + 1
            if entry.user_id:
                uid = str(entry.user_id)
                user_counts[uid] = user_counts.get(uid, 0) + 1

        return {
            "total_entries": len(entries),
            "action_breakdown": action_counts,
            "resource_breakdown": resource_counts,
            "active_users": len(user_counts),
            "top_users": sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:10],
        }
