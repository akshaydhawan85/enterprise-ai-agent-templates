"""SQLAlchemy async models for the Grant Review system."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, date
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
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
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class UserRole(str, enum.Enum):
    PROGRAM_OFFICER = "program_officer"
    REVIEWER = "reviewer"
    GRANTS_MANAGER = "grants_manager"
    FINANCE = "finance"
    ADMIN = "admin"


class ProgramStatus(str, enum.Enum):
    DRAFT = "draft"
    OPEN = "open"
    CLOSED = "closed"
    IN_REVIEW = "in_review"
    AWARDED = "awarded"
    ARCHIVED = "archived"


class ApplicationStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    ELIGIBILITY_CHECK = "eligibility_check"
    IN_REVIEW = "in_review"
    PANEL_REVIEW = "panel_review"
    RECOMMENDED = "recommended"
    NOT_RECOMMENDED = "not_recommended"
    AWARDED = "awarded"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"


class EligibilityResult(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    NOT_APPLICABLE = "n/a"


class EntityType(str, enum.Enum):
    NONPROFIT = "nonprofit_501c3"
    STATE_GOVERNMENT = "state_government"
    LOCAL_GOVERNMENT = "local_government"
    TRIBAL = "tribal"
    EDUCATIONAL = "educational_institution"
    SMALL_BUSINESS = "small_business"
    INDIVIDUAL = "individual"
    OTHER = "other"


class CostCategory(str, enum.Enum):
    PERSONNEL = "personnel"
    FRINGE = "fringe_benefits"
    TRAVEL = "travel"
    EQUIPMENT = "equipment"
    SUPPLIES = "supplies"
    CONTRACTUAL = "contractual"
    CONSTRUCTION = "construction"
    OTHER_DIRECT = "other_direct"
    INDIRECT = "indirect"


class ComplianceArea(str, enum.Enum):
    ADMINISTRATIVE = "administrative"
    COST_PRINCIPLES = "cost_principles"
    AUDIT = "audit"
    PROCUREMENT = "procurement"
    REPORTING = "reporting"
    CLOSEOUT = "closeout"
    SUBAWARD = "subaward"


class ComplianceStatus(str, enum.Enum):
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    NEEDS_REVIEW = "needs_review"
    NOT_APPLICABLE = "n/a"


class ConflictType(str, enum.Enum):
    FINANCIAL = "financial"
    PERSONAL = "personal"
    ORGANIZATIONAL = "organizational"
    BIAS = "bias"


class ConflictMitigation(str, enum.Enum):
    RECUSAL = "recusal"
    LIMITED_PARTICIPATION = "limited_participation"
    DISCLOSURE = "disclosure"
    NONE_REQUIRED = "none_required"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    STATUS_CHANGE = "status_change"
    SCORE_SUBMIT = "score_submit"
    ELIGIBILITY_CHECK = "eligibility_check"
    COMPLIANCE_CHECK = "compliance_check"
    COI_DECLARATION = "coi_declaration"
    BUDGET_ANALYSIS = "budget_analysis"
    NARRATIVE_ASSESSMENT = "narrative_assessment"
    RANKING = "ranking"
    EXPORT = "export"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False)
    organization: Mapped[Optional[str]] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    reviews: Mapped[List["Review"]] = relationship(back_populates="reviewer")
    conflict_declarations: Mapped[List["ConflictDeclaration"]] = relationship(back_populates="reviewer", foreign_keys="ConflictDeclaration.reviewer_id")


class GrantProgram(Base):
    __tablename__ = "grant_programs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    nofo_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    funding_agency: Mapped[str] = mapped_column(String(255), nullable=False)
    total_funding: Mapped[float] = mapped_column(Float, nullable=False)
    min_award: Mapped[float] = mapped_column(Float, nullable=False)
    max_award: Mapped[float] = mapped_column(Float, nullable=False)
    cost_sharing_required: Mapped[bool] = mapped_column(Boolean, default=False)
    cost_sharing_ratio: Mapped[Optional[float]] = mapped_column(Float)
    eligible_entity_types: Mapped[dict] = mapped_column(JSON, default=list)
    evaluation_criteria: Mapped[dict] = mapped_column(JSON, default=dict)
    program_specific_requirements: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[ProgramStatus] = mapped_column(Enum(ProgramStatus), default=ProgramStatus.DRAFT)
    open_date: Mapped[date] = mapped_column(Date, nullable=False)
    close_date: Mapped[date] = mapped_column(Date, nullable=False)
    award_date: Mapped[Optional[date]] = mapped_column(Date)
    project_start_date: Mapped[Optional[date]] = mapped_column(Date)
    project_end_date: Mapped[Optional[date]] = mapped_column(Date)
    cfda_number: Mapped[Optional[str]] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    applications: Mapped[List["Application"]] = relationship(back_populates="program")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    program_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("grant_programs.id"), index=True)
    application_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    applicant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    applicant_uei: Mapped[Optional[str]] = mapped_column(String(12))
    applicant_ein: Mapped[Optional[str]] = mapped_column(String(20))
    entity_type: Mapped[EntityType] = mapped_column(Enum(EntityType), nullable=False)
    sam_registered: Mapped[bool] = mapped_column(Boolean, default=False)
    sam_expiration: Mapped[Optional[date]] = mapped_column(Date)
    requested_amount: Mapped[float] = mapped_column(Float, nullable=False)
    cost_share_amount: Mapped[Optional[float]] = mapped_column(Float)
    project_title: Mapped[str] = mapped_column(String(500), nullable=False)
    project_abstract: Mapped[str] = mapped_column(Text, nullable=False)
    project_narrative: Mapped[str] = mapped_column(Text, nullable=False)
    logic_model: Mapped[Optional[dict]] = mapped_column(JSON)
    evaluation_plan: Mapped[Optional[dict]] = mapped_column(JSON)
    sustainability_plan: Mapped[Optional[str]] = mapped_column(Text)
    key_personnel: Mapped[dict] = mapped_column(JSON, default=list)
    organizational_capacity: Mapped[Optional[str]] = mapped_column(Text)
    past_performance: Mapped[Optional[dict]] = mapped_column(JSON)
    certifications: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[ApplicationStatus] = mapped_column(Enum(ApplicationStatus), default=ApplicationStatus.SUBMITTED)
    composite_score: Mapped[Optional[float]] = mapped_column(Float)
    rank: Mapped[Optional[int]] = mapped_column(Integer)
    risk_level: Mapped[Optional[RiskLevel]] = mapped_column(Enum(RiskLevel))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    program: Mapped["GrantProgram"] = relationship(back_populates="applications")
    budget_items: Mapped[List["BudgetItem"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    eligibility_checks: Mapped[List["EligibilityCheck"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    reviews: Mapped[List["Review"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    compliance_checks: Mapped[List["ComplianceCheck"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    conflict_declarations: Mapped[List["ConflictDeclaration"]] = relationship(back_populates="application", cascade="all, delete-orphan")
    narrative_assessments: Mapped[List["NarrativeAssessment"]] = relationship(back_populates="application", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_applications_program_status", "program_id", "status"),
    )


class BudgetItem(Base):
    __tablename__ = "budget_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    category: Mapped[CostCategory] = mapped_column(Enum(CostCategory), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    federal_amount: Mapped[float] = mapped_column(Float, nullable=False)
    non_federal_amount: Mapped[float] = mapped_column(Float, default=0.0)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    unit_cost: Mapped[Optional[float]] = mapped_column(Float)
    quantity: Mapped[Optional[float]] = mapped_column(Float)
    is_allowable: Mapped[Optional[bool]] = mapped_column(Boolean)
    allowability_notes: Mapped[Optional[str]] = mapped_column(Text)
    requires_prior_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    indirect_cost_rate: Mapped[Optional[float]] = mapped_column(Float)
    justification: Mapped[Optional[str]] = mapped_column(Text)

    application: Mapped["Application"] = relationship(back_populates="budget_items")


class EligibilityCheck(Base):
    __tablename__ = "eligibility_checks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    check_name: Mapped[str] = mapped_column(String(100), nullable=False)
    check_category: Mapped[str] = mapped_column(String(100), nullable=False)
    result: Mapped[EligibilityResult] = mapped_column(Enum(EligibilityResult), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[Optional[dict]] = mapped_column(JSON)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    checked_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    application: Mapped["Application"] = relationship(back_populates="eligibility_checks")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    overall_score: Mapped[Optional[float]] = mapped_column(Float)
    overall_comments: Mapped[Optional[str]] = mapped_column(Text)
    recommendation: Mapped[Optional[str]] = mapped_column(String(50))
    strengths: Mapped[Optional[str]] = mapped_column(Text)
    weaknesses: Mapped[Optional[str]] = mapped_column(Text)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    application: Mapped["Application"] = relationship(back_populates="reviews")
    reviewer: Mapped["User"] = relationship(back_populates="reviews")
    scores: Mapped[List["ReviewScore"]] = relationship(back_populates="review", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("application_id", "reviewer_id", name="uq_review_application_reviewer"),
    )


class ReviewScore(Base):
    __tablename__ = "review_scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reviews.id"), index=True)
    criterion: Mapped[str] = mapped_column(String(100), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    raw_score: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    weighted_score: Mapped[float] = mapped_column(Float, nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text)

    review: Mapped["Review"] = relationship(back_populates="scores")


class ComplianceCheck(Base):
    __tablename__ = "compliance_checks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    area: Mapped[ComplianceArea] = mapped_column(Enum(ComplianceArea), nullable=False)
    requirement: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ComplianceStatus] = mapped_column(Enum(ComplianceStatus), nullable=False)
    cfr_reference: Mapped[Optional[str]] = mapped_column(String(50))
    details: Mapped[str] = mapped_column(Text, nullable=False)
    findings: Mapped[Optional[dict]] = mapped_column(JSON)
    corrective_action: Mapped[Optional[str]] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    checked_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))

    application: Mapped["Application"] = relationship(back_populates="compliance_checks")


class ConflictDeclaration(Base):
    __tablename__ = "conflict_declarations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), index=True)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    conflict_type: Mapped[ConflictType] = mapped_column(Enum(ConflictType), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low, medium, high
    mitigation: Mapped[ConflictMitigation] = mapped_column(Enum(ConflictMitigation), nullable=False)
    is_cleared: Mapped[bool] = mapped_column(Boolean, default=False)
    declared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cleared_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    cleared_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    reviewer: Mapped["User"] = relationship(back_populates="conflict_declarations", foreign_keys=[reviewer_id])
    application: Mapped["Application"] = relationship(back_populates="conflict_declarations")


class NarrativeAssessment(Base):
    __tablename__ = "narrative_assessments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("applications.id"), index=True)
    logic_model_score: Mapped[Optional[float]] = mapped_column(Float)
    logic_model_feedback: Mapped[Optional[str]] = mapped_column(Text)
    smart_objectives_score: Mapped[Optional[float]] = mapped_column(Float)
    smart_objectives_feedback: Mapped[Optional[str]] = mapped_column(Text)
    evaluation_plan_score: Mapped[Optional[float]] = mapped_column(Float)
    evaluation_plan_feedback: Mapped[Optional[str]] = mapped_column(Text)
    sustainability_score: Mapped[Optional[float]] = mapped_column(Float)
    sustainability_feedback: Mapped[Optional[str]] = mapped_column(Text)
    innovation_score: Mapped[Optional[float]] = mapped_column(Float)
    innovation_feedback: Mapped[Optional[str]] = mapped_column(Text)
    overall_narrative_score: Mapped[Optional[float]] = mapped_column(Float)
    overall_feedback: Mapped[Optional[str]] = mapped_column(Text)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped["Application"] = relationship(back_populates="narrative_assessments")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    __table_args__ = (
        Index("ix_audit_resource", "resource_type", "resource_id"),
        Index("ix_audit_user_action", "user_id", "action"),
    )
