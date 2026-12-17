"""Audit logging service for regulatory and operational tracking."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


class AuditService:
    """Records and queries audit log entries for all portfolio operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def log_action(
        self,
        user_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Record a single audit entry."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(entry)
        await self.db.flush()
        return entry

    async def get_logs(
        self,
        user_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AuditLog]:
        """Query audit logs with optional filters."""
        conditions = []
        if user_id:
            conditions.append(AuditLog.user_id == user_id)
        if resource_type:
            conditions.append(AuditLog.resource_type == resource_type)
        if resource_id:
            conditions.append(AuditLog.resource_id == resource_id)
        if action:
            conditions.append(AuditLog.action == action)
        if start_date:
            conditions.append(AuditLog.timestamp >= start_date)
        if end_date:
            conditions.append(AuditLog.timestamp <= end_date)

        query = (
            select(AuditLog)
            .where(and_(*conditions) if conditions else True)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_logs_for_resource(
        self, resource_type: str, resource_id: str, limit: int = 100
    ) -> List[AuditLog]:
        """Get all audit entries for a specific resource."""
        return await self.get_logs(
            resource_type=resource_type, resource_id=resource_id, limit=limit
        )

    async def get_user_activity(
        self, user_id: str, days: int = 30, limit: int = 200
    ) -> List[AuditLog]:
        """Get recent activity for a specific user."""
        start = datetime.utcnow() - timedelta(days=days)
        return await self.get_logs(user_id=user_id, start_date=start, limit=limit)

    async def count_actions(
        self,
        resource_type: Optional[str] = None,
        action: Optional[str] = None,
        start_date: Optional[datetime] = None,
    ) -> int:
        """Count audit entries matching the given filters."""
        from sqlalchemy import func

        conditions = []
        if resource_type:
            conditions.append(AuditLog.resource_type == resource_type)
        if action:
            conditions.append(AuditLog.action == action)
        if start_date:
            conditions.append(AuditLog.timestamp >= start_date)

        query = select(func.count(AuditLog.id)).where(
            and_(*conditions) if conditions else True
        )
        result = await self.db.execute(query)
        return result.scalar_one()

    async def get_compliance_audit_trail(
        self, portfolio_id: str, limit: int = 100
    ) -> List[AuditLog]:
        """Get compliance-related audit entries for a portfolio."""
        return await self.get_logs(
            resource_type="portfolio",
            resource_id=portfolio_id,
            limit=limit,
        )

    async def purge_old_logs(self, retention_days: int = 2555) -> int:
        """Purge audit logs older than the retention period (default 7 years).

        Returns the number of deleted rows.
        """
        from sqlalchemy import delete

        cutoff = datetime.utcnow() - timedelta(days=retention_days)
        stmt = delete(AuditLog).where(AuditLog.timestamp < cutoff)
        result = await self.db.execute(stmt)
        return result.rowcount
