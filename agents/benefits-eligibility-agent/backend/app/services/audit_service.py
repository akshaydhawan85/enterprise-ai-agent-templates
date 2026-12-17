"""Audit logging service for compliance and accountability."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog


class AuditService:
    """Records and queries audit log entries for all system actions."""

    SENSITIVE_FIELDS = {"ssn", "ssn_last_four", "password", "hashed_password", "token"}

    @classmethod
    def _sanitize(cls, details: dict[str, Any]) -> dict[str, Any]:
        """Remove or mask sensitive fields from audit details."""
        sanitized = {}
        for k, v in details.items():
            if k.lower() in cls.SENSITIVE_FIELDS:
                sanitized[k] = "***REDACTED***"
            elif isinstance(v, dict):
                sanitized[k] = cls._sanitize(v)
            else:
                sanitized[k] = v
        return sanitized

    @classmethod
    async def log(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | UUID | None = None,
        details: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """Record an audit log entry."""
        sanitized = cls._sanitize(details) if details else None
        entry = AuditLog(
            user_id=str(user_id) if user_id else None,
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            details=json.dumps(sanitized) if sanitized else None,
            ip_address=ip_address,
        )
        session.add(entry)
        await session.flush()
        return entry

    @classmethod
    async def log_eligibility_determination(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        application_id: str | UUID,
        program: str,
        is_eligible: bool,
        reasoning: str | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """Log an eligibility determination with full context."""
        return await cls.log(
            session,
            user_id=user_id,
            action="eligibility_determination",
            resource_type="application",
            resource_id=application_id,
            details={
                "program": program,
                "is_eligible": is_eligible,
                "reasoning": reasoning,
            },
            ip_address=ip_address,
        )

    @classmethod
    async def log_benefit_calculation(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        application_id: str | UUID,
        program: str,
        amount: float,
        ip_address: str | None = None,
    ) -> AuditLog:
        return await cls.log(
            session,
            user_id=user_id,
            action="benefit_calculation",
            resource_type="application",
            resource_id=application_id,
            details={"program": program, "monthly_amount": amount},
            ip_address=ip_address,
        )

    @classmethod
    async def log_notice_generated(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        application_id: str | UUID,
        notice_type: str,
        program: str,
        ip_address: str | None = None,
    ) -> AuditLog:
        return await cls.log(
            session,
            user_id=user_id,
            action="notice_generated",
            resource_type="notice",
            resource_id=application_id,
            details={"notice_type": notice_type, "program": program},
            ip_address=ip_address,
        )

    @classmethod
    async def log_verification_update(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        verification_id: str | UUID,
        status: str,
        method: str | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        return await cls.log(
            session,
            user_id=user_id,
            action="verification_update",
            resource_type="verification",
            resource_id=verification_id,
            details={"status": status, "method": method},
            ip_address=ip_address,
        )

    @classmethod
    async def log_case_action(
        cls,
        session: AsyncSession,
        *,
        user_id: str | UUID | None,
        case_id: str | UUID,
        action: str,
        details: dict | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        return await cls.log(
            session,
            user_id=user_id,
            action=action,
            resource_type="case",
            resource_id=case_id,
            details=details,
            ip_address=ip_address,
        )

    @classmethod
    async def query(
        cls,
        session: AsyncSession,
        *,
        resource_type: str | None = None,
        resource_id: str | None = None,
        user_id: str | None = None,
        action: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditLog]:
        """Query audit logs with optional filters."""
        stmt = select(AuditLog).order_by(AuditLog.timestamp.desc())

        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        if resource_id:
            stmt = stmt.where(AuditLog.resource_id == resource_id)
        if user_id:
            stmt = stmt.where(AuditLog.user_id == user_id)
        if action:
            stmt = stmt.where(AuditLog.action == action)

        stmt = stmt.offset(offset).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())
