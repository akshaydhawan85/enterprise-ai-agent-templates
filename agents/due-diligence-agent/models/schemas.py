"""
Full data models for the M&A Due Diligence Agent.
SQLAlchemy ORM models + Pydantic schemas for API serialization.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from pydantic import BaseModel, Field
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, relationship

# JSONB on PostgreSQL (what production uses); plain JSON elsewhere so the tests can run on SQLite.
JSONType = JSON().with_variant(JSONB(), "postgresql")


# ---------------------------------------------------------------------------
# SQLAlchemy Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class DealStatus(str, enum.Enum):
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    CLOSED = "closed"
    TERMINATED = "terminated"


class DocumentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class FindingSeverity(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFORMATIONAL = "informational"


class FindingStatus(str, enum.Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"
    FINAL = "final"
    REJECTED = "rejected"


class RedFlagCategory(str, enum.Enum):
    CHANGE_OF_CONTROL = "change_of_control"
    MAC_CLAUSE = "mac_clause"
    IP_ASSIGNMENT_GAP = "ip_assignment_gap"
    CONSENT_REQUIREMENT = "consent_requirement"
    LITIGATION_CONTINGENCY = "litigation_contingency"
    ENVIRONMENTAL_LIABILITY = "environmental_liability"
    TAX_EXPOSURE = "tax_exposure"
    EMPLOYMENT_OBLIGATION = "employment_obligation"
    DATA_PRIVACY = "data_privacy"
    ANTI_CORRUPTION = "anti_corruption"
    INSURANCE_GAP = "insurance_gap"
    GUARANTEE_INDEMNITY = "guarantee_indemnity"


class ReviewAction(str, enum.Enum):
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"
    FINALIZED = "finalized"


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------

class DealRoom(Base):
    __tablename__ = "deal_rooms"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: str = Column(String(500), nullable=False)
    deal_type: str = Column(String(100), nullable=False)  # asset_purchase, stock_purchase, merger
    target_company: str = Column(String(500), nullable=False)
    acquirer_company: str = Column(String(500), nullable=True)
    status: DealStatus = Column(Enum(DealStatus), default=DealStatus.ACTIVE, nullable=False)
    kms_key_arn: str = Column(String(500), nullable=True)
    s3_prefix: str = Column(String(500), nullable=False)
    vector_namespace: str = Column(String(200), nullable=False)
    opensearch_index: str = Column(String(200), nullable=False)
    data_room_provider: str = Column(String(100), nullable=True)  # datasite, intralinks
    data_room_project_id: str = Column(String(200), nullable=True)
    access_expires_at: datetime = Column(DateTime(timezone=True), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    updated_at: datetime = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    documents = relationship("Document", back_populates="deal_room", cascade="all, delete-orphan")
    findings = relationship("Finding", back_populates="deal_room", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_deal_rooms_status", "status"),
    )


class Document(Base):
    __tablename__ = "documents"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    deal_room_id: str = Column(Uuid(as_uuid=False), ForeignKey("deal_rooms.id"), nullable=False)
    filename: str = Column(String(1000), nullable=False)
    original_path: str = Column(String(2000), nullable=False)  # path in data room
    s3_key: str = Column(String(2000), nullable=False)
    content_type: str = Column(String(200), nullable=False)
    file_size_bytes: int = Column(Integer, nullable=False)
    page_count: int = Column(Integer, nullable=True)
    status: DocumentStatus = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False)
    doc_type: str = Column(String(200), nullable=True)  # contract, financial, regulatory, etc.
    doc_subtype: str = Column(String(200), nullable=True)  # lease, nda, purchase_agreement, etc.
    metadata_extracted: dict = Column(JSONType, default=dict)
    data_room_doc_id: str = Column(String(500), nullable=True)
    error_message: str = Column(Text, nullable=True)
    processed_at: datetime = Column(DateTime(timezone=True), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    deal_room = relationship("DealRoom", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_documents_deal_room_status", "deal_room_id", "status"),
        Index("ix_documents_deal_room_type", "deal_room_id", "doc_type"),
    )


class Chunk(Base):
    __tablename__ = "chunks"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: str = Column(Uuid(as_uuid=False), ForeignKey("documents.id"), nullable=False)
    deal_room_id: str = Column(Uuid(as_uuid=False), ForeignKey("deal_rooms.id"), nullable=False)
    chunk_index: int = Column(Integer, nullable=False)
    content: str = Column(Text, nullable=False)
    page_start: int = Column(Integer, nullable=False)
    page_end: int = Column(Integer, nullable=False)
    paragraph_start: int = Column(Integer, nullable=True)
    paragraph_end: int = Column(Integer, nullable=True)
    char_offset_start: int = Column(Integer, nullable=False)
    char_offset_end: int = Column(Integer, nullable=False)
    section_title: str = Column(String(500), nullable=True)
    chunk_type: str = Column(String(50), nullable=False)  # semantic, fixed, table, header
    token_count: int = Column(Integer, nullable=False)
    embedding: list = Column(Vector(1024), nullable=True)  # Titan v2 = 1024 dims
    chunk_metadata: dict = Column("metadata", JSONType, default=dict)  # `metadata` is reserved by SQLAlchemy
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="chunks")

    __table_args__ = (
        Index("ix_chunks_deal_room", "deal_room_id"),
        Index("ix_chunks_document", "document_id"),
    )


class Finding(Base):
    __tablename__ = "findings"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    deal_room_id: str = Column(Uuid(as_uuid=False), ForeignKey("deal_rooms.id"), nullable=False)
    title: str = Column(String(1000), nullable=False)
    description: str = Column(Text, nullable=False)
    category: RedFlagCategory = Column(Enum(RedFlagCategory), nullable=False)
    severity: FindingSeverity = Column(Enum(FindingSeverity), nullable=False)
    status: FindingStatus = Column(Enum(FindingStatus), default=FindingStatus.DRAFT, nullable=False)
    current_version: int = Column(Integer, default=1, nullable=False)
    citations: list = Column(JSONType, nullable=False, default=list)
    # citations format: [{"document_id": "...", "filename": "...", "page": 5,
    #   "paragraph": 2, "exact_quote": "...", "chunk_id": "..."}]
    cross_references: list = Column(JSONType, default=list)
    # cross_references format: [{"related_finding_id": "...", "relationship": "contradicts",
    #   "explanation": "..."}]
    financial_impact_low: float = Column(Float, nullable=True)
    financial_impact_high: float = Column(Float, nullable=True)
    recommended_action: str = Column(Text, nullable=True)
    attorney_notes: str = Column(Text, nullable=True)
    created_by: str = Column(String(200), nullable=False, default="agent")
    approved_by: str = Column(String(200), nullable=True)
    approved_at: datetime = Column(DateTime(timezone=True), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    updated_at: datetime = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    deal_room = relationship("DealRoom", back_populates="findings")
    versions = relationship("FindingVersion", back_populates="finding", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="finding", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_findings_deal_room_category", "deal_room_id", "category"),
        Index("ix_findings_deal_room_severity", "deal_room_id", "severity"),
        Index("ix_findings_deal_room_status", "deal_room_id", "status"),
    )


class FindingVersion(Base):
    __tablename__ = "finding_versions"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id: str = Column(Uuid(as_uuid=False), ForeignKey("findings.id"), nullable=False)
    version_number: int = Column(Integer, nullable=False)
    title: str = Column(String(1000), nullable=False)
    description: str = Column(Text, nullable=False)
    severity: FindingSeverity = Column(Enum(FindingSeverity), nullable=False)
    status: FindingStatus = Column(Enum(FindingStatus), nullable=False)
    citations: list = Column(JSONType, nullable=False)
    cross_references: list = Column(JSONType, default=list)
    change_reason: str = Column(Text, nullable=False)
    changed_by: str = Column(String(200), nullable=False)
    snapshot: dict = Column(JSONType, nullable=False)  # full finding state at this version
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    finding = relationship("Finding", back_populates="versions")

    __table_args__ = (
        UniqueConstraint("finding_id", "version_number", name="uq_finding_version"),
        Index("ix_finding_versions_finding", "finding_id"),
    )


class Review(Base):
    __tablename__ = "reviews"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id: str = Column(Uuid(as_uuid=False), ForeignKey("findings.id"), nullable=False)
    reviewer_id: str = Column(String(200), nullable=False)
    reviewer_name: str = Column(String(500), nullable=False)
    action: ReviewAction = Column(Enum(ReviewAction), nullable=False)
    comments: str = Column(Text, nullable=True)
    revision_instructions: str = Column(Text, nullable=True)
    version_reviewed: int = Column(Integer, nullable=False)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    finding = relationship("Finding", back_populates="reviews")

    __table_args__ = (
        Index("ix_reviews_finding", "finding_id"),
    )


class DealAccess(Base):
    """Tracks which users have access to which deal rooms."""
    __tablename__ = "deal_access"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    deal_room_id: str = Column(Uuid(as_uuid=False), ForeignKey("deal_rooms.id"), nullable=False)
    user_id: str = Column(String(200), nullable=False)
    role: str = Column(String(50), nullable=False)  # admin, attorney, associate, viewer
    granted_by: str = Column(String(200), nullable=False)
    expires_at: datetime = Column(DateTime(timezone=True), nullable=True)
    is_active: bool = Column(Boolean, default=True, nullable=False)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("deal_room_id", "user_id", name="uq_deal_access"),
        Index("ix_deal_access_user", "user_id"),
        Index("ix_deal_access_deal", "deal_room_id"),
    )


class AuditLog(Base):
    """Immutable audit trail for compliance."""
    __tablename__ = "audit_logs"

    id: str = Column(Uuid(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    deal_room_id: str = Column(Uuid(as_uuid=False), nullable=False)
    user_id: str = Column(String(200), nullable=False)
    action: str = Column(String(200), nullable=False)
    resource_type: str = Column(String(100), nullable=False)
    resource_id: str = Column(String(200), nullable=False)
    details: dict = Column(JSONType, default=dict)
    ip_address: str = Column(String(50), nullable=True)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_audit_logs_deal_room", "deal_room_id"),
        Index("ix_audit_logs_created_at", "created_at"),
    )


# ---------------------------------------------------------------------------
# Pydantic Schemas (API Layer)
# ---------------------------------------------------------------------------

class CitationSchema(BaseModel):
    document_id: str
    filename: str
    page: int
    paragraph: Optional[int] = None
    exact_quote: str
    chunk_id: Optional[str] = None


class FindingCreate(BaseModel):
    title: str = Field(..., max_length=1000)
    description: str
    category: RedFlagCategory
    severity: FindingSeverity
    citations: list[CitationSchema]
    financial_impact_low: Optional[float] = None
    financial_impact_high: Optional[float] = None
    recommended_action: Optional[str] = None


class FindingUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=1000)
    description: Optional[str] = None
    severity: Optional[FindingSeverity] = None
    citations: Optional[list[CitationSchema]] = None
    financial_impact_low: Optional[float] = None
    financial_impact_high: Optional[float] = None
    recommended_action: Optional[str] = None
    change_reason: str = Field(..., min_length=1)


class FindingResponse(BaseModel):
    id: str
    deal_room_id: str
    title: str
    description: str
    category: RedFlagCategory
    severity: FindingSeverity
    status: FindingStatus
    current_version: int
    citations: list[CitationSchema]
    cross_references: list[dict]
    financial_impact_low: Optional[float]
    financial_impact_high: Optional[float]
    recommended_action: Optional[str]
    attorney_notes: Optional[str]
    created_by: str
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReviewCreate(BaseModel):
    action: ReviewAction
    comments: Optional[str] = None
    revision_instructions: Optional[str] = None


class DealRoomCreate(BaseModel):
    name: str = Field(..., max_length=500)
    deal_type: str = Field(..., max_length=100)
    target_company: str = Field(..., max_length=500)
    acquirer_company: Optional[str] = Field(None, max_length=500)
    data_room_provider: Optional[str] = None
    data_room_project_id: Optional[str] = None
    access_expires_at: Optional[datetime] = None


class DealRoomResponse(BaseModel):
    id: str
    name: str
    deal_type: str
    target_company: str
    acquirer_company: Optional[str]
    status: DealStatus
    data_room_provider: Optional[str]
    document_count: Optional[int] = None
    finding_count: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentResponse(BaseModel):
    id: str
    deal_room_id: str
    filename: str
    original_path: str
    content_type: str
    file_size_bytes: int
    page_count: Optional[int]
    status: DocumentStatus
    doc_type: Optional[str]
    doc_subtype: Optional[str]
    processed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    content: str
    page_start: int
    page_end: int
    section_title: Optional[str]
    score: float
    search_type: str  # vector, keyword, hybrid


class AnalysisRequest(BaseModel):
    deal_room_id: str
    document_ids: Optional[list[str]] = None  # None = all documents
    categories: Optional[list[RedFlagCategory]] = None  # None = all categories
    force_reprocess: bool = False
