"""Audit logging service for tracking all system actions."""

from __future__ import annotations

import logging
import uuid
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditAction, AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    """Records all significant actions to the audit log."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def log(
        self,
        action: AuditAction,
        entity_type: str,
        detail: str,
        store_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        entity_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Create an audit log entry.

        Args:
            action: The type of action performed.
            entity_type: The type of entity affected (e.g., 'schedule', 'inventory_count').
            detail: Human-readable description of what happened.
            store_id: The store context, if applicable.
            user_id: The employee who performed the action.
            entity_id: The ID of the specific entity affected.
            ip_address: Client IP address.
            user_agent: Client user-agent string.

        Returns:
            The created AuditLog record.
        """
        entry = AuditLog(
            store_id=store_id,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            detail=detail,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(entry)
        await self.db.flush()
        logger.info(
            "Audit: action=%s entity=%s/%s store=%s user=%s detail=%s",
            action.value, entity_type, entity_id, store_id, user_id, detail[:120],
        )
        return entry

    async def log_schedule_generated(
        self, store_id: uuid.UUID, user_id: uuid.UUID, schedules_created: int, week_start: str
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.SCHEDULE_GENERATED,
            entity_type="schedule",
            detail=f"Generated {schedules_created} schedule entries for week starting {week_start}",
            store_id=store_id,
            user_id=user_id,
        )

    async def log_inventory_count(
        self, store_id: uuid.UUID, user_id: uuid.UUID, item_sku: str, variance: int
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.INVENTORY_COUNT,
            entity_type="inventory_count",
            detail=f"Inventory count recorded for SKU {item_sku}, variance: {variance} units",
            store_id=store_id,
            user_id=user_id,
        )

    async def log_shrinkage_event(
        self, store_id: uuid.UUID, user_id: Optional[uuid.UUID], cause: str, amount: float
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.SHRINKAGE_RECORDED,
            entity_type="shrinkage_event",
            detail=f"Shrinkage event recorded: {cause}, amount ${amount:.2f}",
            store_id=store_id,
            user_id=user_id,
        )

    async def log_task_completed(
        self, store_id: uuid.UUID, user_id: uuid.UUID, task_title: str
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.TASK_COMPLETED,
            entity_type="task",
            detail=f"Task completed: {task_title}",
            store_id=store_id,
            user_id=user_id,
        )

    async def log_agent_invocation(
        self, store_id: Optional[uuid.UUID], user_id: uuid.UUID, message_preview: str
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.AGENT_INVOCATION,
            entity_type="agent",
            detail=f"AI agent invoked: {message_preview[:200]}",
            store_id=store_id,
            user_id=user_id,
        )

    async def log_scorecard_calculated(
        self, store_id: uuid.UUID, user_id: uuid.UUID, composite_score: float
    ) -> AuditLog:
        return await self.log(
            action=AuditAction.SCORECARD_CALCULATED,
            entity_type="performance",
            detail=f"Store scorecard calculated, composite score: {composite_score:.1f}",
            store_id=store_id,
            user_id=user_id,
        )
