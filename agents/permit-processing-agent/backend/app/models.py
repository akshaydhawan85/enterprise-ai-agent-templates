"""SQLAlchemy async ORM models for permit processing."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import Optional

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
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


# ── Enums ──────────────────────────────────────────────────────────────

class PermitType(str, enum.Enum):
    BUILDING = "building"
    ELECTRICAL = "electrical"
    PLUMBING = "plumbing"
    MECHANICAL = "mechanical"
    GRADING = "grading"
    SIGN = "sign"
    FENCE = "fence"
    POOL = "pool"


class BuildingSubtype(str, enum.Enum):
    NEW_CONSTRUCTION = "new_construction"
    ADDITION = "addition"
    REMODEL = "remodel"
    DEMOLITION = "demolition"
    TENANT_IMPROVEMENT = "tenant_improvement"
    ACCESSORY_DWELLING_UNIT = "adu"


class ApplicationStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    INTAKE_REVIEW = "intake_review"
    INCOMPLETE = "incomplete"
    IN_PLAN_REVIEW = "in_plan_review"
    CORRECTIONS_REQUIRED = "corrections_required"
    APPROVED = "approved"
    ISSUED = "issued"
    EXPIRED = "expired"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"


class ReviewDiscipline(str, enum.Enum):
    STRUCTURAL = "structural"
    FIRE = "fire"
    ELECTRICAL = "electrical"
    PLUMBING = "plumbing"
    MECHANICAL = "mechanical"
    ZONING = "zoning"
    ENVIRONMENTAL = "environmental"
    ACCESSIBILITY = "accessibility"
    ENERGY = "energy"


class ReviewStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    APPROVED = "approved"
    CORRECTIONS_REQUIRED = "corrections_required"
    DENIED = "denied"


class InspectionType(str, enum.Enum):
    FOUNDATION = "foundation"
    FRAMING = "framing"
    INSULATION = "insulation"
    DRYWALL = "drywall"
    ELECTRICAL_UNDERGROUND = "electrical_underground"
    ELECTRICAL_ROUGH = "electrical_rough"
    ELECTRICAL_SERVICE = "electrical_service"
    PLUMBING_UNDERGROUND = "plumbing_underground"
    PLUMBING_ROUGH = "plumbing_rough"
    PLUMBING_WATER_TEST = "plumbing_water_test"
    MECHANICAL_ROUGH = "mechanical_rough"
    FINAL = "final"
    ELECTRICAL_FINAL = "electrical_final"
    PLUMBING_FINAL = "plumbing_final"
    MECHANICAL_FINAL = "mechanical_final"


class InspectionResult(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    NOT_READY = "not_ready"


class ZoningDistrict(str, enum.Enum):
    R1 = "R-1"
    R2 = "R-2"
    R3 = "R-3"
    R4 = "R-4"
    C1 = "C-1"
    C2 = "C-2"
    C3 = "C-3"
    M1 = "M-1"
    M2 = "M-2"
    PD = "PD"
    OS = "OS"
    MU = "MU"


class OccupancyGroup(str, enum.Enum):
    A = "A"
    B = "B"
    E = "E"
    F = "F"
    H = "H"
    I = "I"
    M = "M"
    R = "R"
    S = "S"
    U = "U"


class ConstructionType(str, enum.Enum):
    IA = "I-A"
    IB = "I-B"
    IIA = "II-A"
    IIB = "II-B"
    IIIA = "III-A"
    IIIB = "III-B"
    IV = "IV"
    VA = "V-A"
    VB = "V-B"


class FeeStatus(str, enum.Enum):
    ESTIMATED = "estimated"
    INVOICED = "invoiced"
    PAID = "paid"
    REFUND_REQUESTED = "refund_requested"
    REFUNDED = "refunded"
    WAIVED = "waived"


class UserRole(str, enum.Enum):
    BUILDING_OFFICIAL = "building_official"
    PLAN_REVIEWER = "plan_reviewer"
    INSPECTOR = "inspector"
    APPLICANT = "applicant"
    ADMIN = "admin"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    STATUS_CHANGE = "status_change"
    REVIEW_DECISION = "review_decision"
    INSPECTION_RESULT = "inspection_result"
    FEE_CALCULATION = "fee_calculation"
    PAYMENT = "payment"
    AI_ANALYSIS = "ai_analysis"


class EnvironmentalCategory(str, enum.Enum):
    CATEGORICAL_EXCLUSION = "categorical_exclusion"
    ENVIRONMENTAL_ASSESSMENT = "environmental_assessment"
    ENVIRONMENTAL_IMPACT_STATEMENT = "environmental_impact_statement"
    MITIGATED_NEGATIVE_DECLARATION = "mitigated_negative_declaration"
    EXEMPT = "exempt"


# ── Models ─────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False)
    department: Mapped[Optional[str]] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    applications = relationship("PermitApplication", back_populates="applicant", foreign_keys="PermitApplication.applicant_id")
    reviews = relationship("PlanReview", back_populates="reviewer", foreign_keys="PlanReview.reviewer_id")
    inspections = relationship("Inspection", back_populates="inspector", foreign_keys="Inspection.inspector_id")


class PermitApplication(Base):
    __tablename__ = "permit_applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    permit_type: Mapped[PermitType] = mapped_column(Enum(PermitType), nullable=False)
    building_subtype: Mapped[Optional[BuildingSubtype]] = mapped_column(Enum(BuildingSubtype))
    status: Mapped[ApplicationStatus] = mapped_column(Enum(ApplicationStatus), default=ApplicationStatus.DRAFT)
    is_otc: Mapped[bool] = mapped_column(Boolean, default=False)

    # Applicant
    applicant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    applicant = relationship("User", back_populates="applications", foreign_keys=[applicant_id])

    # Property
    property_address: Mapped[str] = mapped_column(String(500), nullable=False)
    parcel_number: Mapped[Optional[str]] = mapped_column(String(30), index=True)
    zoning_district: Mapped[Optional[ZoningDistrict]] = mapped_column(Enum(ZoningDistrict))
    lot_area_sqft: Mapped[Optional[float]] = mapped_column(Float)

    # Project details
    project_description: Mapped[str] = mapped_column(Text, nullable=False)
    project_valuation: Mapped[float] = mapped_column(Float, default=0.0)
    building_area_sqft: Mapped[Optional[float]] = mapped_column(Float)
    number_of_stories: Mapped[Optional[int]] = mapped_column(Integer)
    occupancy_group: Mapped[Optional[OccupancyGroup]] = mapped_column(Enum(OccupancyGroup))
    construction_type: Mapped[Optional[ConstructionType]] = mapped_column(Enum(ConstructionType))
    number_of_units: Mapped[Optional[int]] = mapped_column(Integer)
    proposed_use: Mapped[Optional[str]] = mapped_column(String(255))

    # Dimensional
    building_height_ft: Mapped[Optional[float]] = mapped_column(Float)
    front_setback_ft: Mapped[Optional[float]] = mapped_column(Float)
    side_setback_ft: Mapped[Optional[float]] = mapped_column(Float)
    rear_setback_ft: Mapped[Optional[float]] = mapped_column(Float)
    lot_coverage_pct: Mapped[Optional[float]] = mapped_column(Float)
    far: Mapped[Optional[float]] = mapped_column(Float)
    parking_spaces: Mapped[Optional[int]] = mapped_column(Integer)

    # Documents
    submitted_documents: Mapped[Optional[dict]] = mapped_column(JSONB, default=dict)
    missing_documents: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    # AI Analysis
    ai_analysis: Mapped[Optional[dict]] = mapped_column(JSONB)
    completeness_score: Mapped[Optional[float]] = mapped_column(Float)
    complexity_score: Mapped[Optional[float]] = mapped_column(Float)
    estimated_review_days: Mapped[Optional[int]] = mapped_column(Integer)

    # Timestamps
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    reviews = relationship("PlanReview", back_populates="application", cascade="all, delete-orphan")
    inspections = relationship("Inspection", back_populates="application", cascade="all, delete-orphan")
    zoning_checks = relationship("ZoningCheck", back_populates="application", cascade="all, delete-orphan")
    fee_calculations = relationship("FeeCalculation", back_populates="application", cascade="all, delete-orphan")
    environmental_reviews = relationship("EnvironmentalReview", back_populates="application", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_permit_app_status", "status"),
        Index("ix_permit_app_type_status", "permit_type", "status"),
    )


class PlanReview(Base):
    __tablename__ = "plan_reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permit_applications.id"), nullable=False)
    discipline: Mapped[ReviewDiscipline] = mapped_column(Enum(ReviewDiscipline), nullable=False)
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    status: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus), default=ReviewStatus.PENDING)
    cycle_number: Mapped[int] = mapped_column(Integer, default=1)

    # Review details
    comments: Mapped[Optional[str]] = mapped_column(Text)
    correction_items: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    code_references: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    ai_analysis: Mapped[Optional[dict]] = mapped_column(JSONB)

    # Timestamps
    assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application = relationship("PermitApplication", back_populates="reviews")
    reviewer = relationship("User", back_populates="reviews", foreign_keys=[reviewer_id])

    __table_args__ = (
        Index("ix_review_app_discipline", "application_id", "discipline"),
    )


class ZoningCheck(Base):
    __tablename__ = "zoning_checks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permit_applications.id"), nullable=False)
    zoning_district: Mapped[ZoningDistrict] = mapped_column(Enum(ZoningDistrict), nullable=False)
    is_compliant: Mapped[bool] = mapped_column(Boolean, default=False)

    # Check results
    use_permitted: Mapped[Optional[bool]] = mapped_column(Boolean)
    use_type: Mapped[Optional[str]] = mapped_column(String(50))
    setback_compliant: Mapped[Optional[bool]] = mapped_column(Boolean)
    height_compliant: Mapped[Optional[bool]] = mapped_column(Boolean)
    far_compliant: Mapped[Optional[bool]] = mapped_column(Boolean)
    lot_coverage_compliant: Mapped[Optional[bool]] = mapped_column(Boolean)
    parking_compliant: Mapped[Optional[bool]] = mapped_column(Boolean)
    variance_required: Mapped[bool] = mapped_column(Boolean, default=False)
    variance_items: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    details: Mapped[Optional[dict]] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application = relationship("PermitApplication", back_populates="zoning_checks")


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permit_applications.id"), nullable=False)
    inspection_type: Mapped[InspectionType] = mapped_column(Enum(InspectionType), nullable=False)
    inspector_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    scheduled_date: Mapped[Optional[date]] = mapped_column(Date)
    scheduled_time_slot: Mapped[Optional[str]] = mapped_column(String(20))
    result: Mapped[Optional[InspectionResult]] = mapped_column(Enum(InspectionResult))
    is_reinspection: Mapped[bool] = mapped_column(Boolean, default=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1)

    # Details
    notes: Mapped[Optional[str]] = mapped_column(Text)
    correction_items: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    photos: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application = relationship("PermitApplication", back_populates="inspections")
    inspector = relationship("User", back_populates="inspections", foreign_keys=[inspector_id])

    __table_args__ = (
        Index("ix_inspection_date", "scheduled_date"),
        Index("ix_inspection_inspector_date", "inspector_id", "scheduled_date"),
    )


class FeeCalculation(Base):
    __tablename__ = "fee_calculations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permit_applications.id"), nullable=False)
    status: Mapped[FeeStatus] = mapped_column(Enum(FeeStatus), default=FeeStatus.ESTIMATED)

    # Fee breakdown
    building_permit_fee: Mapped[float] = mapped_column(Float, default=0.0)
    plan_check_fee: Mapped[float] = mapped_column(Float, default=0.0)
    electrical_fee: Mapped[float] = mapped_column(Float, default=0.0)
    plumbing_fee: Mapped[float] = mapped_column(Float, default=0.0)
    mechanical_fee: Mapped[float] = mapped_column(Float, default=0.0)
    grading_fee: Mapped[float] = mapped_column(Float, default=0.0)
    technology_surcharge: Mapped[float] = mapped_column(Float, default=0.0)
    other_fees: Mapped[float] = mapped_column(Float, default=0.0)
    total_fees: Mapped[float] = mapped_column(Float, default=0.0)

    # Waiver / discount
    is_waived: Mapped[bool] = mapped_column(Boolean, default=False)
    waiver_reason: Mapped[Optional[str]] = mapped_column(String(255))
    discount_pct: Mapped[float] = mapped_column(Float, default=0.0)

    # Payment
    paid_amount: Mapped[float] = mapped_column(Float, default=0.0)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    refund_amount: Mapped[float] = mapped_column(Float, default=0.0)

    fee_details: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application = relationship("PermitApplication", back_populates="fee_calculations")


class EnvironmentalReview(Base):
    __tablename__ = "environmental_reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permit_applications.id"), nullable=False)
    category: Mapped[EnvironmentalCategory] = mapped_column(Enum(EnvironmentalCategory), nullable=False)
    is_compliant: Mapped[bool] = mapped_column(Boolean, default=False)

    # Review areas
    wetlands_present: Mapped[bool] = mapped_column(Boolean, default=False)
    endangered_species: Mapped[bool] = mapped_column(Boolean, default=False)
    historical_site: Mapped[bool] = mapped_column(Boolean, default=False)
    stormwater_required: Mapped[bool] = mapped_column(Boolean, default=False)
    flood_zone: Mapped[Optional[str]] = mapped_column(String(10))

    # Details
    findings: Mapped[Optional[dict]] = mapped_column(JSONB)
    mitigation_measures: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    required_permits: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application = relationship("PermitApplication", back_populates="environmental_reviews")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    user_email: Mapped[Optional[str]] = mapped_column(String(255))
    details: Mapped[Optional[dict]] = mapped_column(JSONB)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_created", "created_at"),
        Index("ix_audit_user", "user_id"),
    )
