"""
HIPAA-compliant immutable audit log.

Every access to PHI is recorded with:
- Who accessed (user ID, role)
- What was accessed (resource type, resource ID, patient ID)
- When (UTC timestamp)
- Why (business justification)
- From where (IP address, session ID)

Logs are:
- Append-only (no UPDATE or DELETE operations)
- Timestamped in UTC
- Retained for 6 years minimum (configurable)
- Written to PostgreSQL *and* optionally replicated to S3 for durability
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import Column, DateTime, String, Text, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from config import get_settings
from models.schemas import AuditAction, AuditEntry, AuditLogResponse, Role

logger = logging.getLogger(__name__)


# ── SQLAlchemy model ────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


class AuditRecord(Base):
    """Immutable audit log row. No UPDATE/DELETE should ever be issued."""

    __tablename__ = "hipaa_audit_log"

    audit_id = Column(String(36), primary_key=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    user_id = Column(String(128), nullable=False, index=True)
    user_role = Column(String(32), nullable=False)
    action = Column(String(32), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False, index=True)
    resource_id = Column(String(256), nullable=False)
    patient_id = Column(String(256), nullable=True, index=True)
    justification = Column(Text, nullable=False)
    ip_address = Column(String(45), nullable=True)  # IPv6 max length
    session_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)  # JSON blob


# ── Audit Logger ────────────────────────────────────────────────────────

class AuditLogger:
    """
    Append-only HIPAA audit logger backed by PostgreSQL.

    Usage::

        audit = AuditLogger()
        await audit.initialize()
        await audit.log(
            user_id="dr.smith",
            user_role=Role.PI,
            action=AuditAction.VIEW,
            resource_type="Patient",
            resource_id="PT-abc123",
            patient_id="PT-abc123",
            justification="Reviewing patient eligibility for NCT00001234",
            ip_address="10.0.1.42",
            session_id="sess-xyz",
        )
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._engine = create_async_engine(
            settings.DATABASE_URL,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            echo=settings.DB_ECHO,
        )
        self._session_factory = async_sessionmaker(
            self._engine, expire_on_commit=False
        )

    async def initialize(self) -> None:
        """Create audit table if it does not exist."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("HIPAA audit log table initialized.")

    async def log(
        self,
        *,
        user_id: str,
        user_role: Role,
        action: AuditAction,
        resource_type: str,
        resource_id: str,
        justification: str,
        patient_id: str | None = None,
        ip_address: str | None = None,
        session_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditEntry:
        """Write an immutable audit entry. Returns the created entry."""
        entry = AuditEntry(
            user_id=user_id,
            user_role=user_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            patient_id=patient_id,
            justification=justification,
            ip_address=ip_address,
            session_id=session_id,
            details=details,
            timestamp=datetime.now(timezone.utc),
        )
        record = AuditRecord(
            audit_id=entry.audit_id,
            timestamp=entry.timestamp,
            user_id=entry.user_id,
            user_role=entry.user_role.value,
            action=entry.action.value,
            resource_type=entry.resource_type,
            resource_id=entry.resource_id,
            patient_id=entry.patient_id,
            justification=entry.justification,
            ip_address=entry.ip_address,
            session_id=entry.session_id,
            details=json.dumps(entry.details) if entry.details else None,
        )
        async with self._session_factory() as session:
            session.add(record)
            await session.commit()

        logger.info(
            "Audit entry %s: user=%s action=%s resource=%s/%s",
            entry.audit_id,
            entry.user_id,
            entry.action.value,
            entry.resource_type,
            entry.resource_id,
        )
        return entry

    async def query(
        self,
        *,
        user_id: str | None = None,
        patient_id: str | None = None,
        resource_type: str | None = None,
        action: AuditAction | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> AuditLogResponse:
        """Query audit entries with optional filters. Read-only."""
        async with self._session_factory() as session:
            conditions: list[str] = []
            params: dict[str, Any] = {}

            if user_id:
                conditions.append("user_id = :user_id")
                params["user_id"] = user_id
            if patient_id:
                conditions.append("patient_id = :patient_id")
                params["patient_id"] = patient_id
            if resource_type:
                conditions.append("resource_type = :resource_type")
                params["resource_type"] = resource_type
            if action:
                conditions.append("action = :action")
                params["action"] = action.value
            if start_date:
                conditions.append("timestamp >= :start_date")
                params["start_date"] = start_date
            if end_date:
                conditions.append("timestamp <= :end_date")
                params["end_date"] = end_date

            where_clause = " AND ".join(conditions) if conditions else "1=1"
            offset = (page - 1) * page_size

            # Count query
            count_sql = text(
                f"SELECT COUNT(*) FROM hipaa_audit_log WHERE {where_clause}"
            )
            count_result = await session.execute(count_sql, params)
            total_count = count_result.scalar_one()

            # Data query
            data_sql = text(
                f"SELECT * FROM hipaa_audit_log WHERE {where_clause} "
                f"ORDER BY timestamp DESC LIMIT :limit OFFSET :offset"
            )
            params["limit"] = page_size
            params["offset"] = offset
            result = await session.execute(data_sql, params)
            rows = result.mappings().all()

            entries = [
                AuditEntry(
                    audit_id=row["audit_id"],
                    timestamp=row["timestamp"],
                    user_id=row["user_id"],
                    user_role=Role(row["user_role"]),
                    action=AuditAction(row["action"]),
                    resource_type=row["resource_type"],
                    resource_id=row["resource_id"],
                    patient_id=row["patient_id"],
                    justification=row["justification"],
                    ip_address=row["ip_address"],
                    session_id=row["session_id"],
                    details=json.loads(row["details"]) if row["details"] else None,
                )
                for row in rows
            ]

            return AuditLogResponse(
                entries=entries,
                total_count=total_count,
                page=page,
                page_size=page_size,
            )

    async def retention_check(self) -> int:
        """
        Return count of records older than retention period.
        Records must NOT be deleted — this is informational only.
        In production, archival to S3 Glacier is handled by a separate process.
        """
        settings = get_settings()
        cutoff = datetime.now(timezone.utc) - timedelta(
            days=settings.AUDIT_RETENTION_YEARS * 365
        )
        async with self._session_factory() as session:
            result = await session.execute(
                text("SELECT COUNT(*) FROM hipaa_audit_log WHERE timestamp < :cutoff"),
                {"cutoff": cutoff},
            )
            return result.scalar_one()
