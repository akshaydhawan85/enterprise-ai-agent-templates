"""SQLAlchemy async ORM models for the pharmacovigilance system."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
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
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Declarative base for all models."""

    pass


# ── Enums ──────────────────────────────────────────────────────────────────


class CaseStatus(str, enum.Enum):
    INTAKE = "intake"
    TRIAGE = "triage"
    PROCESSING = "processing"
    MEDICAL_REVIEW = "medical_review"
    QUALITY_REVIEW = "quality_review"
    SUBMITTED = "submitted"
    CLOSED = "closed"
    FOLLOW_UP = "follow_up"


class Seriousness(str, enum.Enum):
    DEATH = "death"
    LIFE_THREATENING = "life_threatening"
    HOSPITALIZATION = "hospitalization"
    DISABILITY = "disability"
    CONGENITAL_ANOMALY = "congenital_anomaly"
    MEDICALLY_IMPORTANT = "medically_important"
    NON_SERIOUS = "non_serious"


class CausalityWHO(str, enum.Enum):
    CERTAIN = "certain"
    PROBABLE = "probable_likely"
    POSSIBLE = "possible"
    UNLIKELY = "unlikely"
    CONDITIONAL = "conditional_unclassified"
    UNASSESSABLE = "unassessable"


class NaranjoCategory(str, enum.Enum):
    DEFINITE = "definite"
    PROBABLE = "probable"
    POSSIBLE = "possible"
    DOUBTFUL = "doubtful"


class Outcome(str, enum.Enum):
    RECOVERED = "recovered"
    RECOVERING = "recovering"
    NOT_RECOVERED = "not_recovered"
    FATAL = "fatal"
    UNKNOWN = "unknown"


class DrugAction(str, enum.Enum):
    WITHDRAWN = "withdrawn"
    DOSE_REDUCED = "dose_reduced"
    DOSE_INCREASED = "dose_increased"
    UNCHANGED = "unchanged"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class ReportType(str, enum.Enum):
    SPONTANEOUS = "spontaneous"
    STUDY = "study"
    LITERATURE = "literature"
    OTHER = "other"


class RegulatoryAuthority(str, enum.Enum):
    FDA = "fda"
    EMA = "ema"
    PMDA = "pmda"
    MHRA = "mhra"
    TGA = "tga"
    HEALTH_CANADA = "health_canada"


class ReportFormat(str, enum.Enum):
    E2B_R3 = "e2b_r3"
    CIOMS_I = "cioms_i"
    MEDWATCH = "medwatch"


class ReportStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    REJECTED = "rejected"
    NULLIFIED = "nullified"
    AMENDED = "amended"


class SignalStatus(str, enum.Enum):
    DETECTED = "detected"
    UNDER_EVALUATION = "under_evaluation"
    CONFIRMED = "confirmed"
    REFUTED = "refuted"
    CLOSED = "closed"


class UserRole(str, enum.Enum):
    SAFETY_OFFICER = "safety_officer"
    MEDICAL_REVIEWER = "medical_reviewer"
    REGULATORY_AFFAIRS = "regulatory_affairs"
    ADMIN = "admin"


# ── Models ─────────────────────────────────────────────────────────────────


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Case(Base):
    __tablename__ = "cases"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_number = Column(String(50), unique=True, nullable=False, index=True)
    status = Column(Enum(CaseStatus), default=CaseStatus.INTAKE, nullable=False)
    report_type = Column(Enum(ReportType), default=ReportType.SPONTANEOUS)
    version = Column(Integer, default=1)
    parent_case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    is_serious = Column(Boolean, default=False)
    seriousness_criteria = Column(JSON, default=list)
    listedness = Column(String(20), default="unknown")
    expectedness = Column(String(20), default="unknown")
    narrative = Column(Text, nullable=True)
    reporter_qualification = Column(String(100), nullable=True)
    reporter_name = Column(String(255), nullable=True)
    reporter_email = Column(String(255), nullable=True)
    reporter_country = Column(String(3), nullable=True)
    receipt_date = Column(DateTime, default=datetime.utcnow)
    report_date = Column(DateTime, nullable=True)
    submission_deadline = Column(DateTime, nullable=True)
    quality_score = Column(Float, nullable=True)
    completeness_score = Column(Float, nullable=True)
    assigned_to = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    patient = relationship("Patient", uselist=False, back_populates="case", cascade="all, delete-orphan")
    drugs = relationship("CaseDrug", back_populates="case", cascade="all, delete-orphan")
    events = relationship("AdverseEvent", back_populates="case", cascade="all, delete-orphan")
    causality_assessments = relationship("CausalityAssessment", back_populates="case", cascade="all, delete-orphan")
    reports = relationship("RegulatoryReport", back_populates="case", cascade="all, delete-orphan")
    follow_ups = relationship("Case", backref="parent_case", remote_side=[id])

    __table_args__ = (
        Index("ix_cases_status_serious", "status", "is_serious"),
        Index("ix_cases_receipt_date", "receipt_date"),
    )


class Patient(Base):
    __tablename__ = "patients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), unique=True, nullable=False)
    initials = Column(String(10), nullable=True)
    age = Column(Integer, nullable=True)
    age_unit = Column(String(10), default="years")
    sex = Column(String(10), nullable=True)
    weight = Column(Float, nullable=True)
    weight_unit = Column(String(5), default="kg")
    height = Column(Float, nullable=True)
    height_unit = Column(String(5), default="cm")
    medical_history = Column(JSON, default=list)
    allergies = Column(JSON, default=list)
    concomitant_medications = Column(JSON, default=list)
    lab_results = Column(JSON, default=list)

    case = relationship("Case", back_populates="patient")


class CaseDrug(Base):
    __tablename__ = "case_drugs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=False)
    drug_name = Column(String(255), nullable=False)
    generic_name = Column(String(255), nullable=True)
    brand_name = Column(String(255), nullable=True)
    manufacturer = Column(String(255), nullable=True)
    indication = Column(String(500), nullable=True)
    dose = Column(String(100), nullable=True)
    dose_unit = Column(String(50), nullable=True)
    route = Column(String(100), nullable=True)
    frequency = Column(String(100), nullable=True)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    action_taken = Column(Enum(DrugAction), default=DrugAction.UNKNOWN)
    lot_number = Column(String(100), nullable=True)
    is_suspect = Column(Boolean, default=True)
    dechallenge_result = Column(String(50), nullable=True)
    rechallenge_result = Column(String(50), nullable=True)

    case = relationship("Case", back_populates="drugs")

    __table_args__ = (
        Index("ix_case_drugs_drug_name", "drug_name"),
    )


class AdverseEvent(Base):
    __tablename__ = "adverse_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=False)
    description = Column(Text, nullable=False)
    meddra_pt = Column(String(255), nullable=True)
    meddra_pt_code = Column(String(20), nullable=True)
    meddra_llt = Column(String(255), nullable=True)
    meddra_llt_code = Column(String(20), nullable=True)
    meddra_hlt = Column(String(255), nullable=True)
    meddra_hlgt = Column(String(255), nullable=True)
    meddra_soc = Column(String(255), nullable=True)
    onset_date = Column(DateTime, nullable=True)
    resolution_date = Column(DateTime, nullable=True)
    duration_days = Column(Integer, nullable=True)
    outcome = Column(Enum(Outcome), default=Outcome.UNKNOWN)
    seriousness = Column(Enum(Seriousness), default=Seriousness.NON_SERIOUS)
    is_serious = Column(Boolean, default=False)
    is_expected = Column(Boolean, nullable=True)
    severity_grade = Column(Integer, nullable=True)
    treatment = Column(Text, nullable=True)

    case = relationship("Case", back_populates="events")

    __table_args__ = (
        Index("ix_adverse_events_meddra_pt", "meddra_pt"),
        Index("ix_adverse_events_soc", "meddra_soc"),
    )


class CausalityAssessment(Base):
    __tablename__ = "causality_assessments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=False)
    drug_id = Column(UUID(as_uuid=True), ForeignKey("case_drugs.id"), nullable=False)
    event_id = Column(UUID(as_uuid=True), ForeignKey("adverse_events.id"), nullable=False)
    who_umc_category = Column(Enum(CausalityWHO), nullable=True)
    who_umc_rationale = Column(Text, nullable=True)
    naranjo_score = Column(Integer, nullable=True)
    naranjo_category = Column(Enum(NaranjoCategory), nullable=True)
    naranjo_answers = Column(JSON, default=dict)
    combined_assessment = Column(String(50), nullable=True)
    confidence_score = Column(Float, nullable=True)
    assessor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    assessed_at = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text, nullable=True)

    case = relationship("Case", back_populates="causality_assessments")

    __table_args__ = (
        UniqueConstraint("case_id", "drug_id", "event_id", name="uq_causality_case_drug_event"),
    )


class Signal(Base):
    __tablename__ = "signals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    signal_number = Column(String(50), unique=True, nullable=False)
    drug_name = Column(String(255), nullable=False)
    event_pt = Column(String(255), nullable=False)
    event_soc = Column(String(255), nullable=True)
    status = Column(Enum(SignalStatus), default=SignalStatus.DETECTED)
    detection_date = Column(DateTime, default=datetime.utcnow)
    case_count = Column(Integer, default=0)
    prr = Column(Float, nullable=True)
    prr_ci_lower = Column(Float, nullable=True)
    prr_ci_upper = Column(Float, nullable=True)
    prr_chi_squared = Column(Float, nullable=True)
    ror = Column(Float, nullable=True)
    ror_ci_lower = Column(Float, nullable=True)
    ror_ci_upper = Column(Float, nullable=True)
    ic = Column(Float, nullable=True)
    ic025 = Column(Float, nullable=True)
    ic975 = Column(Float, nullable=True)
    ebgm = Column(Float, nullable=True)
    eb05 = Column(Float, nullable=True)
    eb95 = Column(Float, nullable=True)
    is_signal = Column(Boolean, default=False)
    priority_score = Column(Float, nullable=True)
    clinical_plausibility = Column(Text, nullable=True)
    evaluation_notes = Column(Text, nullable=True)
    evaluated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_signals_drug_event", "drug_name", "event_pt"),
        Index("ix_signals_status", "status"),
    )


class RegulatoryReport(Base):
    __tablename__ = "regulatory_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_number = Column(String(50), unique=True, nullable=False)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=False)
    format = Column(Enum(ReportFormat), nullable=False)
    authority = Column(Enum(RegulatoryAuthority), nullable=False)
    status = Column(Enum(ReportStatus), default=ReportStatus.DRAFT)
    is_expedited = Column(Boolean, default=False)
    submission_deadline = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledgment_id = Column(String(100), nullable=True)
    xml_content = Column(Text, nullable=True)
    report_content = Column(JSON, nullable=True)
    version = Column(Integer, default=1)
    parent_report_id = Column(UUID(as_uuid=True), ForeignKey("regulatory_reports.id"), nullable=True)
    generated_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    case = relationship("Case", back_populates="reports")

    __table_args__ = (
        Index("ix_reports_status_authority", "status", "authority"),
    )


class LiteratureHit(Base):
    __tablename__ = "literature_hits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pmid = Column(String(20), nullable=True)
    doi = Column(String(200), nullable=True)
    title = Column(Text, nullable=False)
    authors = Column(JSON, default=list)
    journal = Column(String(500), nullable=True)
    publication_date = Column(DateTime, nullable=True)
    abstract = Column(Text, nullable=True)
    drug_names = Column(JSON, default=list)
    event_terms = Column(JSON, default=list)
    study_type = Column(String(100), nullable=True)
    relevance_score = Column(Float, default=0.0)
    classification = Column(String(50), default="unclassified")
    evidence_grade = Column(String(50), nullable=True)
    screened_at = Column(DateTime, default=datetime.utcnow)
    signal_id = Column(UUID(as_uuid=True), ForeignKey("signals.id"), nullable=True)

    __table_args__ = (
        Index("ix_literature_pmid", "pmid"),
        Index("ix_literature_relevance", "relevance_score"),
    )


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    username = Column(String(100), nullable=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(String(100), nullable=True)
    old_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    reason = Column(Text, nullable=True)
    previous_hash = Column(String(64), nullable=True)
    record_hash = Column(String(64), nullable=False)

    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_user_action", "user_id", "action"),
    )
