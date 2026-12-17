"""SQLAlchemy async ORM models for the eDiscovery system."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Declarative base for all models."""

    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class MatterStatus(str, enum.Enum):
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    CLOSED = "closed"
    ARCHIVED = "archived"


class MatterType(str, enum.Enum):
    LITIGATION = "litigation"
    REGULATORY = "regulatory"
    INTERNAL_INVESTIGATION = "internal_investigation"
    SECOND_REQUEST = "second_request"
    ARBITRATION = "arbitration"


class DocumentStatus(str, enum.Enum):
    INGESTED = "ingested"
    PROCESSING = "processing"
    PENDING_REVIEW = "pending_review"
    REVIEWED = "reviewed"
    PRODUCED = "produced"
    WITHHELD = "withheld"
    CLAWED_BACK = "clawed_back"


class RelevanceCode(str, enum.Enum):
    RELEVANT = "relevant"
    NOT_RELEVANT = "not_relevant"
    FURTHER_REVIEW = "further_review"
    HOT = "hot"


class PrivilegeCode(str, enum.Enum):
    NOT_PRIVILEGED = "not_privileged"
    ATTORNEY_CLIENT = "attorney_client"
    WORK_PRODUCT = "work_product"
    JOINT_DEFENSE = "joint_defense"
    COMMON_INTEREST = "common_interest"
    WAIVED = "waived"


class ConfidentialityCode(str, enum.Enum):
    PUBLIC = "public"
    CONFIDENTIAL = "confidential"
    HIGHLY_CONFIDENTIAL = "highly_confidential"
    ATTORNEYS_EYES_ONLY = "attorneys_eyes_only"


class ProductionStatus(str, enum.Enum):
    DRAFT = "draft"
    PREPARING = "preparing"
    QC_REVIEW = "qc_review"
    FINALIZED = "finalized"
    DELIVERED = "delivered"


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    PARTNER = "partner"
    ASSOCIATE = "associate"
    PARALEGAL = "paralegal"
    REVIEWER = "reviewer"


class AuditAction(str, enum.Enum):
    DOCUMENT_INGESTED = "document_ingested"
    DOCUMENT_REVIEWED = "document_reviewed"
    DOCUMENT_CODED = "document_coded"
    PRIVILEGE_ASSERTED = "privilege_asserted"
    PRIVILEGE_WAIVED = "privilege_waived"
    PRODUCTION_CREATED = "production_created"
    PRODUCTION_DELIVERED = "production_delivered"
    TAR_MODEL_TRAINED = "tar_model_trained"
    TAR_VALIDATED = "tar_validated"
    SEARCH_EXECUTED = "search_executed"
    CLAWBACK_INITIATED = "clawback_initiated"
    REDACTION_APPLIED = "redaction_applied"
    QC_COMPLETED = "qc_completed"
    MATTER_CREATED = "matter_created"
    CUSTODIAN_ADDED = "custodian_added"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Matter(Base):
    __tablename__ = "matters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(500), nullable=False)
    matter_number = Column(String(100), unique=True, nullable=False)
    matter_type = Column(Enum(MatterType), nullable=False)
    status = Column(Enum(MatterStatus), default=MatterStatus.ACTIVE, nullable=False)
    description = Column(Text)
    client_name = Column(String(300))
    opposing_party = Column(String(300))
    court = Column(String(300))
    case_number = Column(String(100))
    issues = Column(ARRAY(String), default=list)
    key_date_ranges = Column(JSONB, default=dict)
    created_by = Column(UUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    custodians = relationship("Custodian", back_populates="matter", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="matter", cascade="all, delete-orphan")
    productions = relationship("Production", back_populates="matter", cascade="all, delete-orphan")


class Custodian(Base):
    __tablename__ = "custodians"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    matter_id = Column(UUID(as_uuid=True), ForeignKey("matters.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(300), nullable=False)
    email = Column(String(300))
    title = Column(String(300))
    department = Column(String(300))
    company = Column(String(300))
    is_key_custodian = Column(Boolean, default=False)
    collection_status = Column(String(50), default="pending")
    data_sources = Column(ARRAY(String), default=list)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    matter = relationship("Matter", back_populates="custodians")
    documents = relationship("Document", back_populates="custodian")

    __table_args__ = (
        UniqueConstraint("matter_id", "email", name="uq_custodian_matter_email"),
    )


class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    matter_id = Column(UUID(as_uuid=True), ForeignKey("matters.id", ondelete="CASCADE"), nullable=False)
    custodian_id = Column(UUID(as_uuid=True), ForeignKey("custodians.id", ondelete="SET NULL"), nullable=True)
    family_id = Column(UUID(as_uuid=True), nullable=True)
    parent_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)

    # Content
    file_name = Column(String(500), nullable=False)
    file_path = Column(String(1000))
    file_extension = Column(String(20))
    file_size_bytes = Column(Integer)
    extracted_text = Column(Text)
    text_length = Column(Integer, default=0)
    page_count = Column(Integer)

    # Hashing / Dedup
    md5_hash = Column(String(32))
    sha256_hash = Column(String(64))
    is_duplicate = Column(Boolean, default=False)
    duplicate_of_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=True)
    near_duplicate_cluster = Column(Integer, nullable=True)
    near_duplicate_score = Column(Float, nullable=True)

    # Email metadata
    email_subject = Column(String(1000))
    email_from = Column(String(500))
    email_to = Column(ARRAY(String))
    email_cc = Column(ARRAY(String))
    email_bcc = Column(ARRAY(String))
    email_date = Column(DateTime(timezone=True))
    email_message_id = Column(String(500))
    email_in_reply_to = Column(String(500))
    email_references = Column(ARRAY(String))
    is_inclusive_email = Column(Boolean, nullable=True)

    # Document metadata
    author = Column(String(300))
    doc_date = Column(DateTime(timezone=True))
    title = Column(String(1000))
    metadata_json = Column(JSONB, default=dict)

    # Review status
    status = Column(Enum(DocumentStatus), default=DocumentStatus.INGESTED, nullable=False)
    relevance_code = Column(Enum(RelevanceCode), nullable=True)
    relevance_confidence = Column(Float, nullable=True)
    relevance_issues = Column(ARRAY(String), default=list)
    privilege_code = Column(Enum(PrivilegeCode), nullable=True)
    privilege_confidence = Column(Float, nullable=True)
    confidentiality_code = Column(Enum(ConfidentialityCode), nullable=True)
    is_hot_document = Column(Boolean, default=False)

    # Entities
    entities = Column(JSONB, default=dict)
    key_passages = Column(JSONB, default=list)

    # TAR
    tar_score = Column(Float, nullable=True)
    tar_rank = Column(Integer, nullable=True)
    is_control_set = Column(Boolean, default=False)
    is_seed_set = Column(Boolean, default=False)

    # Production
    bates_begin = Column(String(50), nullable=True)
    bates_end = Column(String(50), nullable=True)
    production_id = Column(UUID(as_uuid=True), ForeignKey("productions.id"), nullable=True)
    redactions = Column(JSONB, default=list)

    # Timestamps
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    produced_at = Column(DateTime(timezone=True), nullable=True)

    matter = relationship("Matter", back_populates="documents")
    custodian = relationship("Custodian", back_populates="documents")
    review_decisions = relationship("ReviewDecision", back_populates="document", cascade="all, delete-orphan")
    privilege_log_entry = relationship("PrivilegeLogEntry", back_populates="document", uselist=False)
    production = relationship("Production", back_populates="documents")

    __table_args__ = (
        Index("ix_documents_matter_status", "matter_id", "status"),
        Index("ix_documents_md5", "md5_hash"),
        Index("ix_documents_sha256", "sha256_hash"),
        Index("ix_documents_tar_score", "tar_score"),
        Index("ix_documents_family_id", "family_id"),
    )


class ReviewDecision(Base):
    __tablename__ = "review_decisions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    reviewer_id = Column(UUID(as_uuid=True), nullable=False)
    decision_type = Column(String(50), nullable=False)  # relevance, privilege, confidentiality, qc
    code = Column(String(100), nullable=False)
    previous_code = Column(String(100), nullable=True)
    confidence = Column(Float, nullable=True)
    issues = Column(ARRAY(String), default=list)
    notes = Column(Text)
    is_ai_assisted = Column(Boolean, default=False)
    ai_confidence = Column(Float, nullable=True)
    ai_explanation = Column(Text, nullable=True)
    is_overturned = Column(Boolean, default=False)
    overturned_by = Column(UUID(as_uuid=True), nullable=True)
    overturned_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="review_decisions")


class Production(Base):
    __tablename__ = "productions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    matter_id = Column(UUID(as_uuid=True), ForeignKey("matters.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(300), nullable=False)
    status = Column(Enum(ProductionStatus), default=ProductionStatus.DRAFT, nullable=False)
    bates_prefix = Column(String(20), nullable=False)
    bates_start = Column(Integer, default=1)
    bates_end = Column(Integer, nullable=True)
    total_documents = Column(Integer, default=0)
    total_pages = Column(Integer, default=0)
    production_format = Column(String(50), default="TIFF")  # TIFF, PDF, Native
    load_file_format = Column(String(50), default="concordance_dat")  # concordance_dat, relativity, edrm_xml
    inclusion_criteria = Column(JSONB, default=dict)
    exclusion_criteria = Column(JSONB, default=dict)
    delivered_to = Column(String(300))
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text)
    created_by = Column(UUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    matter = relationship("Matter", back_populates="productions")
    documents = relationship("Document", back_populates="production")


class PrivilegeLogEntry(Base):
    __tablename__ = "privilege_log_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), unique=True, nullable=False)
    matter_id = Column(UUID(as_uuid=True), ForeignKey("matters.id", ondelete="CASCADE"), nullable=False)
    bates_begin = Column(String(50))
    bates_end = Column(String(50))
    doc_date = Column(DateTime(timezone=True))
    doc_from = Column(String(500))
    doc_to = Column(String(500))
    doc_cc = Column(String(500))
    subject = Column(String(1000))
    doc_type = Column(String(100))
    privilege_basis = Column(ARRAY(String), nullable=False)
    description = Column(Text, nullable=False)
    created_by = Column(UUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="privilege_log_entry")


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    matter_id = Column(UUID(as_uuid=True), ForeignKey("matters.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), nullable=False)
    action = Column(Enum(AuditAction), nullable=False)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=False)
    details = Column(JSONB, default=dict)
    previous_state = Column(JSONB, nullable=True)
    new_state = Column(JSONB, nullable=True)
    ip_address = Column(String(45))
    user_agent = Column(String(500))
    chain_hash = Column(String(64), nullable=False)
    previous_hash = Column(String(64), nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_audit_matter_timestamp", "matter_id", "timestamp"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_action", "action"),
    )
