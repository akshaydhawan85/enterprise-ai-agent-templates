"""SQLAlchemy async ORM models for medical coding domain."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

import enum


class EncounterType(str, enum.Enum):
    INPATIENT = "inpatient"
    OUTPATIENT = "outpatient"
    EMERGENCY = "emergency"
    OBSERVATION = "observation"
    AMBULATORY_SURGERY = "ambulatory_surgery"


class EncounterStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    CODED = "coded"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPEALED = "appealed"


class CodeType(str, enum.Enum):
    ICD10_CM = "ICD-10-CM"
    ICD10_PCS = "ICD-10-PCS"
    CPT = "CPT"
    HCPCS = "HCPCS"


class CodeRole(str, enum.Enum):
    PRINCIPAL_DX = "principal_diagnosis"
    SECONDARY_DX = "secondary_diagnosis"
    ADMITTING_DX = "admitting_diagnosis"
    PRINCIPAL_PROC = "principal_procedure"
    SECONDARY_PROC = "secondary_procedure"
    EXTERNAL_CAUSE = "external_cause"


class ReviewDecision(str, enum.Enum):
    APPROVED = "approved"
    MODIFIED = "modified"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class UserRole(str, enum.Enum):
    CODER = "coder"
    REVIEWER = "reviewer"
    AUDITOR = "auditor"
    ADMIN = "admin"


class AuditAction(str, enum.Enum):
    ENCOUNTER_CREATED = "encounter_created"
    CODING_STARTED = "coding_started"
    CODING_COMPLETED = "coding_completed"
    CODE_ADDED = "code_added"
    CODE_REMOVED = "code_removed"
    CODE_MODIFIED = "code_modified"
    REVIEW_SUBMITTED = "review_submitted"
    REVIEW_APPROVED = "review_approved"
    REVIEW_REJECTED = "review_rejected"
    DRG_ASSIGNED = "drg_assigned"
    CDI_QUERY_SENT = "cdi_query_sent"
    COMPLIANCE_CHECK = "compliance_check"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), nullable=False, default=UserRole.CODER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    encounters: Mapped[list["Encounter"]] = relationship(back_populates="assigned_coder", foreign_keys="Encounter.assigned_coder_id")
    reviews: Mapped[list["Review"]] = relationship(back_populates="reviewer")


class Encounter(Base):
    __tablename__ = "encounters"
    __table_args__ = (
        Index("ix_encounters_status", "status"),
        Index("ix_encounters_patient_mrn", "patient_mrn"),
        Index("ix_encounters_service_date", "service_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_mrn: Mapped[str] = mapped_column(String(50), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    encounter_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    encounter_type: Mapped[EncounterType] = mapped_column(SAEnum(EncounterType), nullable=False)
    service_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    discharge_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attending_physician: Mapped[str] = mapped_column(String(255), nullable=False)
    facility_npi: Mapped[str] = mapped_column(String(10), nullable=False)
    clinical_text: Mapped[str] = mapped_column(Text, nullable=False)
    document_type: Mapped[str] = mapped_column(String(100), nullable=False, default="progress_note")
    status: Mapped[EncounterStatus] = mapped_column(SAEnum(EncounterStatus), nullable=False, default=EncounterStatus.UPLOADED)
    assigned_coder_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extracted_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    drg_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    drg_weight: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    drg_description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    estimated_reimbursement: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    assigned_coder: Mapped[Optional["User"]] = relationship(back_populates="encounters", foreign_keys=[assigned_coder_id])
    codes: Mapped[list["AssignedCode"]] = relationship(back_populates="encounter", cascade="all, delete-orphan")
    reviews: Mapped[list["Review"]] = relationship(back_populates="encounter", cascade="all, delete-orphan")
    cdi_queries: Mapped[list["CDIQuery"]] = relationship(back_populates="encounter", cascade="all, delete-orphan")
    compliance_results: Mapped[list["ComplianceResult"]] = relationship(back_populates="encounter", cascade="all, delete-orphan")
    audit_entries: Mapped[list["AuditEntry"]] = relationship(back_populates="encounter", cascade="all, delete-orphan")


class AssignedCode(Base):
    __tablename__ = "assigned_codes"
    __table_args__ = (
        UniqueConstraint("encounter_id", "code", "code_type", "role", name="uq_encounter_code_type_role"),
        Index("ix_assigned_codes_code", "code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("encounters.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    code_type: Mapped[CodeType] = mapped_column(SAEnum(CodeType), nullable=False)
    role: Mapped[CodeRole] = mapped_column(SAEnum(CodeRole), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    modifiers: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    units: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ai_suggested: Mapped[bool] = mapped_column(Boolean, default=True)
    human_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    poa_indicator: Mapped[Optional[str]] = mapped_column(String(1), nullable=True)  # Y, N, U, W
    supporting_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    encounter: Mapped["Encounter"] = relationship(back_populates="codes")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (Index("ix_reviews_decision", "decision"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("encounters.id"), nullable=False)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    decision: Mapped[ReviewDecision] = mapped_column(SAEnum(ReviewDecision), nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    original_codes: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    modified_codes: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    review_time_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    encounter: Mapped["Encounter"] = relationship(back_populates="reviews")
    reviewer: Mapped["User"] = relationship(back_populates="reviews")


class CDIQuery(Base):
    __tablename__ = "cdi_queries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("encounters.id"), nullable=False)
    query_type: Mapped[str] = mapped_column(String(100), nullable=False)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    clinical_indicator: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    physician_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    impact_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    encounter: Mapped["Encounter"] = relationship(back_populates="cdi_queries")


class ComplianceResult(Base):
    __tablename__ = "compliance_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("encounters.id"), nullable=False)
    check_type: Mapped[str] = mapped_column(String(50), nullable=False)
    code1: Mapped[str] = mapped_column(String(20), nullable=False)
    code2: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    result: Mapped[str] = mapped_column(String(20), nullable=False)  # pass, fail, warning
    description: Mapped[str] = mapped_column(Text, nullable=False)
    modifier_override: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    encounter: Mapped["Encounter"] = relationship(back_populates="compliance_results")


class AuditEntry(Base):
    __tablename__ = "audit_entries"
    __table_args__ = (
        Index("ix_audit_entries_action", "action"),
        Index("ix_audit_entries_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("encounters.id"), nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    action: Mapped[AuditAction] = mapped_column(SAEnum(AuditAction), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    previous_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    encounter: Mapped[Optional["Encounter"]] = relationship(back_populates="audit_entries")
