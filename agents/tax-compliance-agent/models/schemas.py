"""Pydantic schemas and SQLAlchemy ORM models for the Tax Compliance Agent."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ---------------------------------------------------------------------------
# SQLAlchemy Base
# ---------------------------------------------------------------------------
class Base(AsyncAttrs, DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
class WorkpaperStatus(str, enum.Enum):
    DRAFT = "draft"
    PREPARED = "prepared"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    RETURNED = "returned"
    FILED = "filed"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuthorityType(str, enum.Enum):
    STATUTE = "statute"
    REGULATION = "regulation"
    RULING = "ruling"
    CASE_LAW = "case_law"
    TREATY = "treaty"
    GUIDANCE = "guidance"


class TaxType(str, enum.Enum):
    CORPORATE_INCOME = "corporate_income"
    INDIVIDUAL_INCOME = "individual_income"
    VAT_GST = "vat_gst"
    WITHHOLDING = "withholding"
    TRANSFER_PRICING = "transfer_pricing"
    PAYROLL = "payroll"
    EXCISE = "excise"
    PROPERTY = "property"


class DelegationStatus(str, enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class ApprovalTier(str, enum.Enum):
    ASSOCIATE = "associate"
    MANAGER = "manager"
    PARTNER = "partner"


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------
class Jurisdiction(Base):
    __tablename__ = "jurisdictions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    parent_code: Mapped[str | None] = mapped_column(String(10), ForeignKey("jurisdictions.code"), nullable=True)
    tax_types: Mapped[dict] = mapped_column(JSONB, default=dict)
    filing_requirements: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class TaxPosition(Base):
    __tablename__ = "tax_positions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workpaper_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workpapers.id"), nullable=False, index=True)
    jurisdiction_code: Mapped[str] = mapped_column(String(10), ForeignKey("jurisdictions.code"), nullable=False)
    tax_type: Mapped[TaxType] = mapped_column(Enum(TaxType), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    risk_level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel), nullable=False)
    analysis: Mapped[str] = mapped_column(Text, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    calculation_details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    citations = relationship("AuthorityCitation", back_populates="tax_position", cascade="all, delete-orphan")
    evidence_links = relationship("EvidenceLink", back_populates="tax_position", cascade="all, delete-orphan")


class AuthorityCitation(Base):
    __tablename__ = "authority_citations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tax_position_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tax_positions.id"), nullable=False, index=True)
    authority_type: Mapped[AuthorityType] = mapped_column(Enum(AuthorityType), nullable=False)
    citation_ref: Mapped[str] = mapped_column(String(500), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    jurisdiction_code: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tax_position = relationship("TaxPosition", back_populates="citations")


class Workpaper(Base):
    __tablename__ = "workpapers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    engagement_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_name: Mapped[str] = mapped_column(String(300), nullable=False)
    tax_year: Mapped[int] = mapped_column(Integer, nullable=False)
    jurisdiction_code: Mapped[str] = mapped_column(String(10), ForeignKey("jurisdictions.code"), nullable=False)
    status: Mapped[WorkpaperStatus] = mapped_column(Enum(WorkpaperStatus), default=WorkpaperStatus.DRAFT)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    facts: Mapped[str] = mapped_column(Text, default="")
    analysis: Mapped[str] = mapped_column(Text, default="")
    conclusion: Mapped[str] = mapped_column(Text, default="")
    preparer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    materiality_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    approval_tier: Mapped[ApprovalTier | None] = mapped_column(Enum(ApprovalTier), nullable=True)
    content: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    positions = relationship("TaxPosition", backref="workpaper", cascade="all, delete-orphan")
    review_events = relationship("ReviewEvent", back_populates="workpaper", cascade="all, delete-orphan")


class ReviewEvent(Base):
    __tablename__ = "review_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workpaper_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("workpapers.id"), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(100), nullable=False)
    from_status: Mapped[WorkpaperStatus] = mapped_column(Enum(WorkpaperStatus), nullable=False)
    to_status: Mapped[WorkpaperStatus] = mapped_column(Enum(WorkpaperStatus), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workpaper = relationship("Workpaper", back_populates="review_events")


class EvidenceDocument(Base):
    __tablename__ = "evidence_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    engagement_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    s3_key: Mapped[str] = mapped_column(String(1000), nullable=False)
    s3_bucket: Mapped[str] = mapped_column(String(200), nullable=False)
    s3_version_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    file_hash_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    tags: Mapped[dict] = mapped_column(JSONB, default=dict)
    uploaded_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    links = relationship("EvidenceLink", back_populates="document", cascade="all, delete-orphan")


class EvidenceLink(Base):
    __tablename__ = "evidence_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tax_position_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tax_positions.id"), nullable=False, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evidence_documents.id"), nullable=False, index=True)
    link_type: Mapped[str] = mapped_column(String(50), nullable=False)  # "supporting", "calculation", "authority"
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tax_position = relationship("TaxPosition", back_populates="evidence_links")
    document = relationship("EvidenceDocument", back_populates="links")

    __table_args__ = (
        UniqueConstraint("tax_position_id", "document_id", "link_type", name="uq_evidence_link"),
    )


class FilingDeadline(Base):
    __tablename__ = "filing_deadlines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jurisdiction_code: Mapped[str] = mapped_column(String(10), ForeignKey("jurisdictions.code"), nullable=False, index=True)
    entity_name: Mapped[str] = mapped_column(String(300), nullable=False)
    engagement_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    tax_type: Mapped[TaxType] = mapped_column(Enum(TaxType), nullable=False)
    tax_year: Mapped[int] = mapped_column(Integer, nullable=False)
    original_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    extended_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    extension_filed: Mapped[bool] = mapped_column(Boolean, default=False)
    filed: Mapped[bool] = mapped_column(Boolean, default=False)
    filed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_deadline_due_date", "original_due_date"),
        Index("ix_deadline_extended_date", "extended_due_date"),
    )


class Delegation(Base):
    __tablename__ = "delegations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    delegator_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    delegate_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    approval_tier: Mapped[ApprovalTier] = mapped_column(Enum(ApprovalTier), nullable=False)
    engagement_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[DelegationStatus] = mapped_column(Enum(DelegationStatus), default=DelegationStatus.ACTIVE)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
    )


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

# --- Jurisdiction ---
class JurisdictionOut(BaseModel):
    code: str
    name: str
    country_code: str
    parent_code: str | None = None
    tax_types: dict[str, Any] = {}

    model_config = {"from_attributes": True}


class JurisdictionRequirementsOut(BaseModel):
    code: str
    name: str
    filing_requirements: dict[str, Any]
    tax_types: dict[str, Any]

    model_config = {"from_attributes": True}


# --- Tax Research ---
class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=10, max_length=5000)
    jurisdiction_codes: list[str] = Field(default_factory=list)
    tax_types: list[TaxType] = Field(default_factory=list)
    authority_types: list[AuthorityType] = Field(default_factory=list)
    engagement_id: str | None = None

    @field_validator("jurisdiction_codes")
    @classmethod
    def validate_codes(cls, v: list[str]) -> list[str]:
        return [c.upper() for c in v]


class ResearchResponse(BaseModel):
    id: str
    query: str
    analysis: str
    citations: list[dict[str, Any]]
    risk_level: RiskLevel
    disclaimer: str
    jurisdiction_codes: list[str]


# --- Workpaper ---
class WorkpaperCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=500)
    engagement_id: str
    entity_name: str
    tax_year: int = Field(..., ge=2000, le=2100)
    jurisdiction_code: str
    purpose: str = Field(..., min_length=10)
    preparer_id: str
    materiality_amount: Decimal | None = None

    @field_validator("jurisdiction_code")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.upper()


class WorkpaperOut(BaseModel):
    id: uuid.UUID
    title: str
    engagement_id: str
    entity_name: str
    tax_year: int
    jurisdiction_code: str
    status: WorkpaperStatus
    purpose: str
    facts: str
    analysis: str
    conclusion: str
    preparer_id: str
    reviewer_id: str | None
    materiality_amount: Decimal | None
    approval_tier: ApprovalTier | None
    content: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    approved_at: datetime | None

    model_config = {"from_attributes": True}


class ReviewSubmit(BaseModel):
    submitter_id: str
    comment: str | None = None


class ApprovalRequest(BaseModel):
    reviewer_id: str
    decision: str = Field(..., pattern="^(approve|return)$")
    comment: str | None = None


# --- Evidence ---
class EvidenceUpload(BaseModel):
    engagement_id: str
    filename: str
    content_type: str
    tags: dict[str, str] = {}
    uploaded_by: str
    tax_position_id: uuid.UUID | None = None
    link_type: str = "supporting"


class EvidenceOut(BaseModel):
    id: uuid.UUID
    engagement_id: str
    filename: str
    content_type: str
    s3_key: str
    file_hash_sha256: str
    file_size_bytes: int
    tags: dict[str, str]
    uploaded_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Evidence Chain ---
class CitationSummary(BaseModel):
    id: uuid.UUID
    authority_type: AuthorityType
    citation_ref: str
    title: str


class EvidenceChainOut(BaseModel):
    tax_position_id: uuid.UUID
    description: str
    amount: Decimal
    risk_level: RiskLevel
    citations: list[CitationSummary]
    supporting_documents: list[EvidenceOut]
    chain_hash: str
    chain_complete: bool


# --- Filing Calendar ---
class FilingDeadlineOut(BaseModel):
    id: uuid.UUID
    jurisdiction_code: str
    entity_name: str
    engagement_id: str
    tax_type: TaxType
    tax_year: int
    original_due_date: date
    extended_due_date: date | None
    extension_filed: bool
    filed: bool
    filed_date: date | None
    days_until_due: int | None = None
    alert_level: str | None = None

    model_config = {"from_attributes": True}


# --- Delegation ---
class DelegationCreate(BaseModel):
    delegator_id: str
    delegate_id: str
    approval_tier: ApprovalTier
    engagement_id: str | None = None
    starts_at: datetime
    expires_at: datetime
    reason: str


class DelegationOut(BaseModel):
    id: uuid.UUID
    delegator_id: str
    delegate_id: str
    approval_tier: ApprovalTier
    engagement_id: str | None
    starts_at: datetime
    expires_at: datetime
    status: DelegationStatus
    reason: str

    model_config = {"from_attributes": True}


# --- Health ---
class HealthCheck(BaseModel):
    status: str = "ok"
    version: str
    database: str = "unknown"
    redis: str = "unknown"
    bedrock: str = "unknown"


# ---------------------------------------------------------------------------
# Database session factory
# ---------------------------------------------------------------------------
def create_db_engine(database_url: str, pool_size: int = 20, max_overflow: int = 10):
    return create_async_engine(
        database_url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        echo=False,
    )


def create_session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)
