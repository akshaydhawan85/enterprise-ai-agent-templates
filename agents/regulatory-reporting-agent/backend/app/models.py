"""SQLAlchemy async ORM models for regulatory reporting."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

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
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ReportType(str, enum.Enum):
    CALL_REPORT_031 = "FFIEC_031"
    CALL_REPORT_041 = "FFIEC_041"
    CALL_REPORT_051 = "FFIEC_051"
    FR_Y9C = "FR_Y9C"
    FR_2052A = "FR_2052A"
    CCAR = "CCAR"
    DFAST = "DFAST"
    FR_Y14A = "FR_Y14A"
    FR_Y14Q = "FR_Y14Q"
    SOX_302 = "SOX_302"
    SOX_404 = "SOX_404"


class ReportStatus(str, enum.Enum):
    DRAFT = "draft"
    DATA_COLLECTION = "data_collection"
    VALIDATION = "validation"
    REVIEW = "review"
    APPROVED = "approved"
    FILED = "filed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    AMENDED = "amended"


class FilingStatus(str, enum.Enum):
    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    FILED = "filed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    AMENDED = "amended"


class ValidationSeverity(str, enum.Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ValidationCategory(str, enum.Enum):
    INTRA_REPORT = "intra_report"
    INTER_REPORT = "inter_report"
    TREND_ANALYSIS = "trend_analysis"
    REASONABLENESS = "reasonableness"
    XBRL = "xbrl"
    CALCULATION = "calculation"


class ScheduleFrequency(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    SEMI_ANNUAL = "semi_annual"
    ANNUAL = "annual"


class UserRole(str, enum.Enum):
    CHIEF_COMPLIANCE = "chief_compliance"
    REGULATORY_ANALYST = "regulatory_analyst"
    DATA_STEWARD = "data_steward"
    REVIEWER = "reviewer"
    ADMIN = "admin"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    SUBMIT = "submit"
    APPROVE = "approve"
    REJECT = "reject"
    VALIDATE = "validate"
    GENERATE = "generate"
    AMEND = "amend"
    EXPORT = "export"
    STRESS_TEST = "stress_test"


class StressScenario(str, enum.Enum):
    BASELINE = "baseline"
    ADVERSE = "adverse"
    SEVERELY_ADVERSE = "severely_adverse"
    CUSTOM = "custom"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.REGULATORY_ANALYST)
    institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    institution = relationship("Institution", back_populates="users")
    audit_entries = relationship("AuditLog", back_populates="user")


class Institution(Base):
    __tablename__ = "institutions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(500), nullable=False)
    rssd_id = Column(String(20), unique=True, nullable=True, index=True)
    lei = Column(String(20), unique=True, nullable=True)
    charter_type = Column(String(50), nullable=True)
    total_assets = Column(Float, nullable=True)
    is_gsib = Column(Boolean, default=False)
    primary_regulator = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    users = relationship("User", back_populates="institution")
    reports = relationship("Report", back_populates="institution")
    filings = relationship("Filing", back_populates="institution")


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False)
    report_type = Column(Enum(ReportType), nullable=False)
    reporting_period_start = Column(DateTime(timezone=True), nullable=False)
    reporting_period_end = Column(DateTime(timezone=True), nullable=False)
    status = Column(Enum(ReportStatus), nullable=False, default=ReportStatus.DRAFT)
    version = Column(Integer, default=1)
    data = Column(JSON, nullable=True)
    schedules = Column(JSON, nullable=True)
    derived_fields = Column(JSON, nullable=True)
    quality_score = Column(Float, nullable=True)
    narrative = Column(Text, nullable=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    institution = relationship("Institution", back_populates="reports")
    filings = relationship("Filing", back_populates="report")
    validations = relationship("ValidationResult", back_populates="report")
    data_submissions = relationship("DataSubmission", back_populates="report")
    stress_test_results = relationship("StressTestResult", back_populates="report")

    __table_args__ = (
        Index("ix_reports_institution_period", "institution_id", "report_type", "reporting_period_end"),
        UniqueConstraint("institution_id", "report_type", "reporting_period_end", "version",
                         name="uq_report_version"),
    )


class Filing(Base):
    __tablename__ = "filings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id = Column(UUID(as_uuid=True), ForeignKey("reports.id"), nullable=False)
    institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id"), nullable=False)
    filing_type = Column(String(50), nullable=False)
    status = Column(Enum(FilingStatus), nullable=False, default=FilingStatus.DRAFT)
    xbrl_instance = Column(Text, nullable=True)
    xbrl_taxonomy = Column(String(50), nullable=True)
    submission_id = Column(String(100), nullable=True, unique=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    rejected_reason = Column(Text, nullable=True)
    amendment_number = Column(Integer, default=0)
    amendment_reason = Column(Text, nullable=True)
    filing_metadata = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    report = relationship("Report", back_populates="filings")
    institution = relationship("Institution", back_populates="filings")

    __table_args__ = (
        Index("ix_filings_institution_status", "institution_id", "status"),
    )


class DataSubmission(Base):
    __tablename__ = "data_submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id = Column(UUID(as_uuid=True), ForeignKey("reports.id"), nullable=False)
    schedule_name = Column(String(50), nullable=False)
    line_items = Column(JSON, nullable=False)
    source_system = Column(String(100), nullable=True)
    submitted_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    submitted_at = Column(DateTime(timezone=True), server_default=func.now())
    is_validated = Column(Boolean, default=False)

    report = relationship("Report", back_populates="data_submissions")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id = Column(UUID(as_uuid=True), ForeignKey("reports.id"), nullable=False)
    rule_id = Column(String(100), nullable=False)
    rule_name = Column(String(500), nullable=False)
    category = Column(Enum(ValidationCategory), nullable=False)
    severity = Column(Enum(ValidationSeverity), nullable=False)
    passed = Column(Boolean, nullable=False)
    expected_value = Column(String(500), nullable=True)
    actual_value = Column(String(500), nullable=True)
    message = Column(Text, nullable=True)
    schedule_name = Column(String(50), nullable=True)
    field_path = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    report = relationship("Report", back_populates="validations")

    __table_args__ = (
        Index("ix_validation_report_category", "report_id", "category"),
    )


class RegulatorySchedule(Base):
    __tablename__ = "regulatory_schedules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_type = Column(Enum(ReportType), nullable=False)
    regulator = Column(String(100), nullable=False)
    frequency = Column(Enum(ScheduleFrequency), nullable=False)
    filing_deadline_rule = Column(String(200), nullable=False)
    next_deadline = Column(DateTime(timezone=True), nullable=True)
    grace_period_days = Column(Integer, default=0)
    penalty_description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("report_type", "regulator", name="uq_schedule_report_regulator"),
    )


class StressTestResult(Base):
    __tablename__ = "stress_test_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id = Column(UUID(as_uuid=True), ForeignKey("reports.id"), nullable=False)
    scenario = Column(Enum(StressScenario), nullable=False)
    scenario_parameters = Column(JSON, nullable=True)
    quarter_results = Column(JSON, nullable=True)
    starting_capital = Column(JSON, nullable=True)
    ending_capital = Column(JSON, nullable=True)
    total_losses = Column(Float, nullable=True)
    total_ppnr = Column(Float, nullable=True)
    min_cet1_ratio = Column(Float, nullable=True)
    min_tier1_ratio = Column(Float, nullable=True)
    min_total_capital_ratio = Column(Float, nullable=True)
    passes_minimum = Column(Boolean, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    report = relationship("Report", back_populates="stress_test_results")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action = Column(Enum(AuditAction), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(100), nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    user = relationship("User", back_populates="audit_entries")

    __table_args__ = (
        Index("ix_audit_resource", "resource_type", "resource_id"),
    )
