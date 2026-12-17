"""Audit logging service for tracking all entity changes."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


class AuditService:
    """Service for recording audit trail entries."""

    @staticmethod
    async def log(
        db: AsyncSession,
        user_id: uuid.UUID,
        entity_type: str,
        entity_id: uuid.UUID,
        action: str,
        changes: Optional[dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Record an audit log entry.

        Args:
            db: Active database session.
            user_id: ID of the user performing the action.
            entity_type: Type of entity (e.g., 'well', 'trajectory', 'casing_design').
            entity_id: UUID of the affected entity.
            action: Action performed (e.g., 'created', 'updated', 'deleted').
            changes: Dict describing what changed (old/new values).
            ip_address: Client IP address if available.
            user_agent: Client user-agent string if available.

        Returns:
            The created AuditLog record.
        """
        entry = AuditLog(
            user_id=user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changes=changes or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.add(entry)
        await db.flush()
        return entry

    @staticmethod
    async def log_bulk(
        db: AsyncSession,
        user_id: uuid.UUID,
        entries: list[dict[str, Any]],
        ip_address: Optional[str] = None,
    ) -> list[AuditLog]:
        """Record multiple audit log entries in a single flush.

        Args:
            db: Active database session.
            user_id: ID of the user performing the actions.
            entries: List of dicts with keys: entity_type, entity_id, action, changes.
            ip_address: Client IP address if available.

        Returns:
            List of created AuditLog records.
        """
        logs = []
        for entry_data in entries:
            entry = AuditLog(
                user_id=user_id,
                entity_type=entry_data["entity_type"],
                entity_id=entry_data["entity_id"],
                action=entry_data["action"],
                changes=entry_data.get("changes", {}),
                ip_address=ip_address,
            )
            db.add(entry)
            logs.append(entry)
        await db.flush()
        return logs
