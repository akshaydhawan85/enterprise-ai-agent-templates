"""Audit logging service for grant review operations.

Records all significant actions including creates, updates, status changes,
score submissions, eligibility checks, compliance checks, and exports.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditAction, AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    """Service for recording and querying audit trail entries."""

    @staticmethod
    async def log(
        session: AsyncSession,
        action: AuditAction,
        resource_type: str,
        resource_id: str,
        user_id: Optional[uuid.UUID] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
    ) -> AuditLog:
        """Record an audit log entry."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id),
            details=details,
            ip_address=ip_address,
        )
        session.add(entry)
        await session.flush()
        logger.info(
            "AUDIT: %s %s/%s by user=%s",
            action.value,
            resource_type,
            resource_id,
            user_id,
        )
        return entry

    @staticmethod
    async def get_logs(
        session: AsyncSession,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        action: Optional[AuditAction] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuditLog]:
        """Query audit log entries with optional filters."""
        query = select(AuditLog)
        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
        if resource_id:
            query = query.where(AuditLog.resource_id == str(resource_id))
        if user_id:
            query = query.where(AuditLog.user_id == user_id)
        if action:
            query = query.where(AuditLog.action == action)
        query = query.order_by(desc(AuditLog.timestamp)).offset(offset).limit(limit)

        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_resource_history(
        session: AsyncSession,
        resource_type: str,
        resource_id: str,
    ) -> List[AuditLog]:
        """Get complete audit history for a specific resource."""
        query = (
            select(AuditLog)
            .where(AuditLog.resource_type == resource_type)
            .where(AuditLog.resource_id == str(resource_id))
            .order_by(AuditLog.timestamp)
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_user_activity(
        session: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 50,
    ) -> List[AuditLog]:
        """Get recent activity for a specific user."""
        query = (
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(desc(AuditLog.timestamp))
            .limit(limit)
        )
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def count_actions(
        session: AsyncSession,
        resource_type: Optional[str] = None,
        action: Optional[AuditAction] = None,
    ) -> int:
        """Count audit entries matching optional filters."""
        from sqlalchemy import func as sa_func

        query = select(sa_func.count(AuditLog.id))
        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
        if action:
            query = query.where(AuditLog.action == action)
        result = await session.execute(query)
        return result.scalar() or 0
