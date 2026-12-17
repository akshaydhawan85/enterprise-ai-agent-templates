"""
Patient consent verification for research use of PHI.

Before every access to patient data, the system must verify that
the patient has a valid, non-withdrawn consent record for the requested
purpose. Consent can be withdrawn at any time, taking immediate effect.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Column, DateTime, String, Text, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from config import get_settings
from models.schemas import ConsentPurpose, ConsentRecord, ConsentStatus

logger = logging.getLogger(__name__)


# ── SQLAlchemy model ────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


class ConsentRow(Base):
    __tablename__ = "patient_consent"

    consent_id = Column(String(36), primary_key=True, nullable=False)
    patient_id = Column(String(256), nullable=False, index=True)
    purpose = Column(String(32), nullable=False, index=True)
    status = Column(String(32), nullable=False, index=True)
    granted_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)
    granted_by = Column(String(256), nullable=True)
    notes = Column(Text, nullable=True)


# ── Consent Manager ────────────────────────────────────────────────────

class ConsentManager:
    """
    Manages patient consent records for research data use.

    Every PHI access path must call ``check_consent`` before proceeding.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._engine = create_async_engine(
            settings.DATABASE_URL,
            pool_size=5,
            max_overflow=2,
            echo=settings.DB_ECHO,
        )
        self._session_factory = async_sessionmaker(
            self._engine, expire_on_commit=False
        )

    async def initialize(self) -> None:
        """Create consent table if it does not exist."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Patient consent table initialized.")

    async def check_consent(
        self, patient_id: str, purpose: ConsentPurpose
    ) -> bool:
        """
        Check whether the patient has a valid, active consent for the
        specified purpose. Returns False if no consent exists, consent
        has been withdrawn, or consent has expired.
        """
        settings = get_settings()
        if not settings.CONSENT_CHECK_ENABLED:
            logger.warning(
                "Consent checking is DISABLED. This is not HIPAA-compliant for production."
            )
            return True

        now = datetime.now(timezone.utc)

        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    "SELECT status, expires_at FROM patient_consent "
                    "WHERE patient_id = :patient_id AND purpose = :purpose "
                    "ORDER BY granted_at DESC LIMIT 1"
                # Typed so expires_at comes back as a datetime on every driver (SQLite returns text)
                ).columns(status=String(), expires_at=DateTime(timezone=True)),
                {"patient_id": patient_id, "purpose": purpose.value},
            )
            row = result.mappings().first()

            if row is None:
                logger.warning(
                    "No consent record found for patient=%s purpose=%s",
                    patient_id,
                    purpose.value,
                )
                return False

            status = ConsentStatus(row["status"])

            if status == ConsentStatus.WITHDRAWN:
                logger.warning(
                    "Consent withdrawn for patient=%s purpose=%s",
                    patient_id,
                    purpose.value,
                )
                return False

            if status == ConsentStatus.DENIED:
                logger.warning(
                    "Consent denied for patient=%s purpose=%s",
                    patient_id,
                    purpose.value,
                )
                return False

            if status == ConsentStatus.EXPIRED:
                return False

            expires_at = row["expires_at"]
            if expires_at and expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)  # stored as UTC; some drivers drop the zone
            if expires_at and expires_at < now:
                logger.warning(
                    "Consent expired for patient=%s purpose=%s",
                    patient_id,
                    purpose.value,
                )
                # Mark as expired for future queries.
                await session.execute(
                    text(
                        "UPDATE patient_consent SET status = :expired "
                        "WHERE patient_id = :patient_id AND purpose = :purpose "
                        "AND status = :granted"
                    ),
                    {
                        "expired": ConsentStatus.EXPIRED.value,
                        "patient_id": patient_id,
                        "purpose": purpose.value,
                        "granted": ConsentStatus.GRANTED.value,
                    },
                )
                await session.commit()
                return False

            return status == ConsentStatus.GRANTED

    async def grant_consent(
        self,
        patient_id: str,
        purpose: ConsentPurpose,
        granted_by: str,
        expires_at: datetime | None = None,
        notes: str | None = None,
    ) -> ConsentRecord:
        """Record that a patient has granted consent for a purpose."""
        record = ConsentRecord(
            patient_id=patient_id,
            purpose=purpose,
            status=ConsentStatus.GRANTED,
            granted_at=datetime.now(timezone.utc),
            expires_at=expires_at,
            granted_by=granted_by,
            notes=notes,
        )
        row = ConsentRow(
            consent_id=record.consent_id,
            patient_id=record.patient_id,
            purpose=record.purpose.value,
            status=record.status.value,
            granted_at=record.granted_at,
            expires_at=record.expires_at,
            granted_by=record.granted_by,
            notes=record.notes,
        )
        async with self._session_factory() as session:
            session.add(row)
            await session.commit()

        logger.info(
            "Consent granted: patient=%s purpose=%s by=%s",
            patient_id,
            purpose.value,
            granted_by,
        )
        return record

    async def withdraw_consent(
        self, patient_id: str, purpose: ConsentPurpose, withdrawn_by: str
    ) -> bool:
        """
        Withdraw consent. Takes effect immediately — all future access checks
        for this patient + purpose will return False.
        """
        now = datetime.now(timezone.utc)
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    "UPDATE patient_consent "
                    "SET status = :withdrawn, withdrawn_at = :now "
                    "WHERE patient_id = :patient_id AND purpose = :purpose "
                    "AND status = :granted"
                ),
                {
                    "withdrawn": ConsentStatus.WITHDRAWN.value,
                    "now": now,
                    "patient_id": patient_id,
                    "purpose": purpose.value,
                    "granted": ConsentStatus.GRANTED.value,
                },
            )
            await session.commit()
            affected = result.rowcount
            if affected > 0:
                logger.info(
                    "Consent withdrawn: patient=%s purpose=%s by=%s",
                    patient_id,
                    purpose.value,
                    withdrawn_by,
                )
            return affected > 0

    async def get_consent_records(
        self, patient_id: str
    ) -> list[ConsentRecord]:
        """Retrieve all consent records for a patient."""
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    "SELECT * FROM patient_consent "
                    "WHERE patient_id = :patient_id ORDER BY granted_at DESC"
                ),
                {"patient_id": patient_id},
            )
            rows = result.mappings().all()
            return [
                ConsentRecord(
                    consent_id=row["consent_id"],
                    patient_id=row["patient_id"],
                    purpose=ConsentPurpose(row["purpose"]),
                    status=ConsentStatus(row["status"]),
                    granted_at=row["granted_at"],
                    expires_at=row["expires_at"],
                    withdrawn_at=row["withdrawn_at"],
                    granted_by=row["granted_by"],
                    notes=row["notes"],
                )
                for row in rows
            ]
