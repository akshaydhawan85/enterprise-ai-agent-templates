"""Audit logging service for tracking all system actions."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditAction, AuditLog


class AuditService:
    """Record and query audit log entries."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def log(
        self,
        action: AuditAction,
        resource_type: str,
        resource_id: Optional[str] = None,
        user_id: Optional[str] = None,
        details: Optional[dict] = None,
        ip_address: Optional[str] = None,
    ) -> AuditLog:
        """Create an audit log entry."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
        )
        self.db.add(entry)
        await self.db.flush()
        return entry

    async def get_logs(
        self,
        user_id: Optional[str] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """Query audit logs with filtering and pagination."""
        stmt = select(AuditLog).order_by(AuditLog.occurred_at.desc())

        if user_id:
            stmt = stmt.where(AuditLog.user_id == user_id)
        if action:
            stmt = stmt.where(AuditLog.action == AuditAction(action))
        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        if start_date:
            stmt = stmt.where(AuditLog.occurred_at >= start_date)
        if end_date:
            stmt = stmt.where(AuditLog.occurred_at <= end_date)

        # Count total
        count_stmt = select(func.count()).select_from(stmt.subquery())
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar() or 0

        # Paginate
        offset = (page - 1) * page_size
        stmt = stmt.offset(offset).limit(page_size)

        result = await self.db.execute(stmt)
        logs = result.scalars().all()

        return {
            "items": [
                {
                    "id": str(log.id),
                    "user_id": log.user_id,
                    "action": log.action.value,
                    "resource_type": log.resource_type,
                    "resource_id": log.resource_id,
                    "details": log.details,
                    "ip_address": log.ip_address,
                    "occurred_at": log.occurred_at.isoformat() if log.occurred_at else None,
                }
                for log in logs
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }

    async def get_activity_summary(
        self, lookback_days: int = 30
    ) -> dict[str, Any]:
        """Summary of recent system activity."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

        stmt = (
            select(
                AuditLog.action,
                func.count(AuditLog.id).label("count"),
            )
            .where(AuditLog.occurred_at >= cutoff)
            .group_by(AuditLog.action)
        )
        result = await self.db.execute(stmt)
        action_counts = {row.action.value: row.count for row in result.all()}

        user_stmt = (
            select(
                AuditLog.user_id,
                func.count(AuditLog.id).label("count"),
            )
            .where(AuditLog.occurred_at >= cutoff, AuditLog.user_id.isnot(None))
            .group_by(AuditLog.user_id)
            .order_by(func.count(AuditLog.id).desc())
            .limit(10)
        )
        user_result = await self.db.execute(user_stmt)
        top_users = [
            {"user_id": row.user_id, "action_count": row.count}
            for row in user_result.all()
        ]

        total_stmt = (
            select(func.count(AuditLog.id))
            .where(AuditLog.occurred_at >= cutoff)
        )
        total_result = await self.db.execute(total_stmt)
        total = total_result.scalar() or 0

        return {
            "lookback_days": lookback_days,
            "total_actions": total,
            "action_breakdown": action_counts,
            "top_users": top_users,
        }
