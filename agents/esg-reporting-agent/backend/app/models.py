"""SQLAlchemy async ORM models for ESG Reporting."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum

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
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class ESGCategory(str, PyEnum):
    ENVIRONMENTAL = "environmental"
    SOCIAL = "social"
    GOVERNANCE = "governance"


class EmissionScope(str, PyEnum):
    SCOPE_1 = "scope_1"
    SCOPE_2 = "scope_2"
    SCOPE_3 = "scope_3"


class FrameworkName(str, PyEnum):
    GRI = "gri"
    SASB = "sasb"
    TCFD = "tcfd"
    CDP = "cdp"
    CSRD = "csrd"


class ReportStatus(str, PyEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PUBLISHED = "published"


class TargetStatus(str, PyEnum):
    ON_TRACK = "on_track"
    AT_RISK = "at_risk"
    OFF_TRACK = "off_track"
    ACHIEVED = "achieved"


class UserRole(str, PyEnum):
    SUSTAINABILITY_OFFICER = "sustainability_officer"
    ANALYST = "analyst"
    DATA_STEWARD = "data_steward"
    EXECUTIVE = "executive"
    ADMIN = "admin"


class AuditAction(str, PyEnum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    GENERATE = "generate"
    APPROVE = "approve"
    PUBLISH = "publish"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.ANALYST)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    organization = relationship("Organization", back_populates="users")
    audit_entries = relationship("AuditLog", back_populates="user")


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    industry = Column(String(100), nullable=True)
    sector = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    employee_count = Column(Integer, nullable=True)
    revenue_usd = Column(Float, nullable=True)
    fiscal_year_end = Column(String(10), default="12-31")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    users = relationship("User", back_populates="organization")
    metrics = relationship("ESGMetric", back_populates="organization")
    data_points = relationship("DataPoint", back_populates="organization")
    reports = relationship("Report", back_populates="organization")
    targets = relationship("Target", back_populates="organization")
    materiality_topics = relationship("MaterialityTopic", back_populates="organization")


class ESGMetric(Base):
    __tablename__ = "esg_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(Enum(ESGCategory), nullable=False)
    subcategory = Column(String(100), nullable=True)
    unit = Column(String(50), nullable=False)
    emission_scope = Column(Enum(EmissionScope), nullable=True)
    framework_references = Column(JSON, default=list)
    is_quantitative = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    organization = relationship("Organization", back_populates="metrics")
    data_points = relationship("DataPoint", back_populates="metric")

    __table_args__ = (
        Index("idx_metric_org_category", "organization_id", "category"),
    )


class DataPoint(Base):
    __tablename__ = "data_points"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    metric_id = Column(UUID(as_uuid=True), ForeignKey("esg_metrics.id"), nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String(50), nullable=False)
    reporting_year = Column(Integer, nullable=False)
    reporting_period = Column(String(20), default="annual")
    source = Column(String(255), nullable=True)
    verified = Column(Boolean, default=False)
    verifier = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    organization = relationship("Organization", back_populates="data_points")
    metric = relationship("ESGMetric", back_populates="data_points")

    __table_args__ = (
        Index("idx_dp_org_year", "organization_id", "reporting_year"),
        Index("idx_dp_metric_year", "metric_id", "reporting_year"),
    )


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    title = Column(String(255), nullable=False)
    framework = Column(Enum(FrameworkName), nullable=False)
    reporting_year = Column(Integer, nullable=False)
    status = Column(Enum(ReportStatus), default=ReportStatus.DRAFT)
    content = Column(JSON, default=dict)
    narrative_sections = Column(JSON, default=dict)
    gap_analysis = Column(JSON, default=dict)
    coverage_score = Column(Float, nullable=True)
    generated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    published_at = Column(DateTime(timezone=True), nullable=True)

    organization = relationship("Organization", back_populates="reports")

    __table_args__ = (
        Index("idx_report_org_framework", "organization_id", "framework"),
    )


class FrameworkMapping(Base):
    __tablename__ = "framework_mappings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    framework = Column(Enum(FrameworkName), nullable=False)
    disclosure_id = Column(String(50), nullable=False)
    disclosure_name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(Enum(ESGCategory), nullable=False)
    pillar = Column(String(100), nullable=True)
    required = Column(Boolean, default=False)
    industry_specific = Column(Boolean, default=False)
    industries = Column(JSON, default=list)
    metric_mapping = Column(JSON, default=dict)

    __table_args__ = (
        Index("idx_fw_mapping", "framework", "disclosure_id"),
    )


class MaterialityTopic(Base):
    __tablename__ = "materiality_topics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    topic_name = Column(String(255), nullable=False)
    category = Column(Enum(ESGCategory), nullable=False)
    impact_score = Column(Float, nullable=False)
    financial_score = Column(Float, nullable=False)
    combined_score = Column(Float, nullable=False)
    is_material = Column(Boolean, default=False)
    stakeholder_ratings = Column(JSON, default=dict)
    risk_assessment = Column(JSON, default=dict)
    reporting_year = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    organization = relationship("Organization", back_populates="materiality_topics")

    __table_args__ = (
        Index("idx_mat_org_year", "organization_id", "reporting_year"),
    )


class Target(Base):
    __tablename__ = "targets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    category = Column(Enum(ESGCategory), nullable=False)
    metric_name = Column(String(255), nullable=False)
    base_year = Column(Integer, nullable=False)
    base_value = Column(Float, nullable=False)
    target_year = Column(Integer, nullable=False)
    target_value = Column(Float, nullable=False)
    current_value = Column(Float, nullable=True)
    unit = Column(String(50), nullable=False)
    target_type = Column(String(50), default="absolute")
    sbti_aligned = Column(Boolean, default=False)
    pathway = Column(String(50), nullable=True)
    status = Column(Enum(TargetStatus), default=TargetStatus.ON_TRACK)
    progress_pct = Column(Float, default=0.0)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    organization = relationship("Organization", back_populates="targets")

    __table_args__ = (
        Index("idx_target_org_cat", "organization_id", "category"),
    )


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action = Column(Enum(AuditAction), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(UUID(as_uuid=True), nullable=True)
    details = Column(JSON, default=dict)
    ip_address = Column(String(45), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="audit_entries")

    __table_args__ = (
        Index("idx_audit_user", "user_id"),
        Index("idx_audit_resource", "resource_type", "resource_id"),
        Index("idx_audit_timestamp", "timestamp"),
    )
