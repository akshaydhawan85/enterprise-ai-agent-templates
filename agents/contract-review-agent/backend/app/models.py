"""SQLAlchemy async ORM models."""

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
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# JSONB on PostgreSQL (indexable, what production uses); plain JSON elsewhere so the tests can run on SQLite.
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Declarative base with common columns."""
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
import enum


class ContractType(str, enum.Enum):
    NDA = "nda"
    MSA = "msa"
    SAAS = "saas"
    EMPLOYMENT = "employment"
    PROCUREMENT = "procurement"
    SOW = "sow"
    AMENDMENT = "amendment"
    OTHER = "other"


class ContractStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PARSING = "parsing"
    ANALYZING = "analyzing"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    REJECTED = "rejected"


class RiskLevel(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    ACCEPTABLE = "acceptable"


class ClauseCategory(str, enum.Enum):
    COMMERCIAL = "commercial"
    IP = "ip"
    LIABILITY = "liability"
    TERM = "term"
    CONFIDENTIALITY = "confidentiality"
    DATA = "data"
    GOVERNANCE = "governance"
    EMPLOYMENT = "employment"
    GENERAL = "general"


class PlaybookAction(str, enum.Enum):
    ACCEPT = "accept"
    NEGOTIATE = "negotiate"
    ESCALATE = "escalate"
    REJECT = "reject"


class ObligationType(str, enum.Enum):
    PAYMENT = "payment"
    DELIVERY = "delivery"
    PERFORMANCE = "performance"
    NOTICE = "notice"
    RENEWAL = "renewal"
    TERMINATION = "termination"
    REPORTING = "reporting"
    COMPLIANCE = "compliance"


class DeadlineType(str, enum.Enum):
    FIXED = "fixed"
    RELATIVE = "relative"
    RECURRING = "recurring"


class UserRole(str, enum.Enum):
    ATTORNEY = "attorney"
    PARALEGAL = "paralegal"
    BUSINESS_USER = "business_user"
    ADMIN = "admin"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)
    full_name: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), nullable=False, default=UserRole.BUSINESS_USER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contracts: Mapped[list["Contract"]] = relationship(back_populates="uploaded_by_user")
    reviews: Mapped[list["Review"]] = relationship(back_populates="reviewer")


class Contract(Base):
    __tablename__ = "contracts"
    __table_args__ = (
        Index("ix_contracts_type_status", "contract_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    contract_type: Mapped[ContractType] = mapped_column(SAEnum(ContractType), nullable=False, default=ContractType.OTHER)
    status: Mapped[ContractStatus] = mapped_column(SAEnum(ContractStatus), nullable=False, default=ContractStatus.UPLOADED)
    company_position: Mapped[str] = mapped_column(String(50), nullable=True, default="buyer")
    counterparty: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    effective_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    uploaded_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    uploaded_by_user: Mapped["User"] = relationship(back_populates="contracts")

    aggregate_risk: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    aggregate_risk_level: Mapped[Optional[RiskLevel]] = mapped_column(SAEnum(RiskLevel), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    clauses: Mapped[list["Clause"]] = relationship(back_populates="contract", cascade="all, delete-orphan")
    risks: Mapped[list["Risk"]] = relationship(back_populates="contract", cascade="all, delete-orphan")
    obligations: Mapped[list["Obligation"]] = relationship(back_populates="contract", cascade="all, delete-orphan")
    redlines: Mapped[list["Redline"]] = relationship(back_populates="contract", cascade="all, delete-orphan")
    reviews: Mapped[list["Review"]] = relationship(back_populates="contract", cascade="all, delete-orphan")
    audit_entries: Mapped[list["AuditEntry"]] = relationship(back_populates="contract", cascade="all, delete-orphan")


class Clause(Base):
    __tablename__ = "clauses"
    __table_args__ = (
        Index("ix_clauses_category_type", "category", "clause_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False)
    clause_type: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[ClauseCategory] = mapped_column(SAEnum(ClauseCategory), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    section_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parent_clause_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clauses.id"), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.9)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contract: Mapped["Contract"] = relationship(back_populates="clauses")
    children: Mapped[list["Clause"]] = relationship("Clause", back_populates="parent_clause")
    parent_clause: Mapped[Optional["Clause"]] = relationship("Clause", back_populates="children", remote_side=[id])
    risks: Mapped[list["Risk"]] = relationship(back_populates="clause")
    redlines: Mapped[list["Redline"]] = relationship(back_populates="clause")


class Risk(Base):
    __tablename__ = "risks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False)
    clause_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clauses.id"), nullable=True)
    risk_level: Mapped[RiskLevel] = mapped_column(SAEnum(RiskLevel), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    factor: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    playbook_action: Mapped[Optional[PlaybookAction]] = mapped_column(SAEnum(PlaybookAction), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contract: Mapped["Contract"] = relationship(back_populates="risks")
    clause: Mapped[Optional["Clause"]] = relationship(back_populates="risks")


class Obligation(Base):
    __tablename__ = "obligations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False)
    obligation_type: Mapped[ObligationType] = mapped_column(SAEnum(ObligationType), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    responsible_party: Mapped[str] = mapped_column(String(256), nullable=False)
    deadline_type: Mapped[DeadlineType] = mapped_column(SAEnum(DeadlineType), nullable=False)
    deadline_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deadline_description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    recurrence_rule: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    advance_notice_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(10), nullable=True, default="USD")
    sla_threshold: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    sla_remedy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contract: Mapped["Contract"] = relationship(back_populates="obligations")


class PlaybookRule(Base):
    __tablename__ = "playbook_rules"
    __table_args__ = (
        Index("ix_playbook_rules_clause_contract", "clause_type", "contract_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    clause_type: Mapped[str] = mapped_column(String(128), nullable=False)
    contract_type: Mapped[Optional[ContractType]] = mapped_column(SAEnum(ContractType), nullable=True)
    category: Mapped[ClauseCategory] = mapped_column(SAEnum(ClauseCategory), nullable=False)
    preferred_position: Mapped[str] = mapped_column(Text, nullable=False)
    fallback_position: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reject_position: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    acceptable_range_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    acceptable_range_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    template_language: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fallback_language: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Redline(Base):
    __tablename__ = "redlines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False)
    clause_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clauses.id"), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_text: Mapped[str] = mapped_column(Text, nullable=False)
    option_level: Mapped[str] = mapped_column(String(50), nullable=False, default="preferred")
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    talking_points: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    insertions: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    deletions: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    is_accepted: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    accepted_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contract: Mapped["Contract"] = relationship(back_populates="redlines")
    clause: Mapped["Clause"] = relationship(back_populates="redlines")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=False)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="in_progress")
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    overall_risk_level: Mapped[Optional[RiskLevel]] = mapped_column(SAEnum(RiskLevel), nullable=True)
    overall_risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    clause_count: Mapped[int] = mapped_column(Integer, default=0)
    risk_count: Mapped[int] = mapped_column(Integer, default=0)
    obligation_count: Mapped[int] = mapped_column(Integer, default=0)
    redline_count: Mapped[int] = mapped_column(Integer, default=0)
    missing_clauses: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    agent_conversation: Mapped[Optional[list]] = mapped_column(JSONType, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    contract: Mapped["Contract"] = relationship(back_populates="reviews")
    reviewer: Mapped["User"] = relationship(back_populates="reviews")


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contract_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id"), nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    previous_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    entry_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contract: Mapped[Optional["Contract"]] = relationship(back_populates="audit_entries")
