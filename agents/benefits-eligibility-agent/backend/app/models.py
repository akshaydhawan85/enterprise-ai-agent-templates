"""SQLAlchemy async ORM models for the Benefits Eligibility system."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import orm
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Shared base for all models."""
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ProgramType(str, enum.Enum):
    SNAP = "SNAP"
    MEDICAID = "Medicaid"
    TANF = "TANF"
    HOUSING = "Housing"
    LIHEAP = "LIHEAP"
    WIC = "WIC"


class ApplicationStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    PENDING_VERIFICATION = "pending_verification"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"
    CLOSED = "closed"


class IncomeType(str, enum.Enum):
    EARNED_WAGES = "earned_wages"
    EARNED_SALARY = "earned_salary"
    EARNED_SELF_EMPLOYMENT = "earned_self_employment"
    UNEARNED_SSI = "unearned_ssi"
    UNEARNED_SSDI = "unearned_ssdi"
    UNEARNED_UNEMPLOYMENT = "unearned_unemployment"
    UNEARNED_CHILD_SUPPORT = "unearned_child_support"
    UNEARNED_VA = "unearned_va"
    UNEARNED_PENSION = "unearned_pension"
    UNEARNED_OTHER = "unearned_other"
    EXCLUDED_TANF_LUMP = "excluded_tanf_lump"
    EXCLUDED_LIHEAP = "excluded_liheap"
    EXCLUDED_LOANS = "excluded_loans"
    EXCLUDED_STUDENT_AID = "excluded_student_aid"


class VerificationStatus(str, enum.Enum):
    REQUIRED = "required"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    WAIVED = "waived"
    FAILED = "failed"


class VerificationType(str, enum.Enum):
    IDENTITY = "identity"
    CITIZENSHIP = "citizenship"
    SSN = "ssn"
    INCOME = "income"
    RESOURCES = "resources"
    RESIDENCY = "residency"
    HOUSEHOLD = "household"
    MEDICAL = "medical"
    IMMIGRATION = "immigration"
    SHELTER_COSTS = "shelter_costs"
    DEPENDENT_CARE = "dependent_care"


class VerificationMethod(str, enum.Enum):
    ELECTRONIC = "electronic"
    PAPER = "paper"
    COLLATERAL = "collateral"
    SELF_DECLARATION = "self_declaration"


class CaseStatus(str, enum.Enum):
    ACTIVE = "active"
    PENDING_REDETERMINATION = "pending_redetermination"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class NoticeType(str, enum.Enum):
    APPROVAL = "approval"
    DENIAL = "denial"
    CHANGE = "change"
    ADVERSE_ACTION = "adverse_action"
    REDETERMINATION = "redetermination"
    FAIR_HEARING = "fair_hearing"


class UserRole(str, enum.Enum):
    CASE_WORKER = "case_worker"
    SUPERVISOR = "supervisor"
    ELIGIBILITY_SPECIALIST = "eligibility_specialist"
    QUALITY_REVIEWER = "quality_reviewer"
    ADMIN = "admin"


class HouseholdRelationship(str, enum.Enum):
    SELF = "self"
    SPOUSE = "spouse"
    CHILD = "child"
    PARENT = "parent"
    SIBLING = "sibling"
    GRANDPARENT = "grandparent"
    GRANDCHILD = "grandchild"
    OTHER_RELATIVE = "other_relative"
    UNRELATED = "unrelated"


class CitizenshipStatus(str, enum.Enum):
    US_CITIZEN = "us_citizen"
    LAWFUL_PERMANENT_RESIDENT = "lpr"
    QUALIFIED_ALIEN = "qualified_alien"
    PRUCOL = "prucol"
    UNDOCUMENTED = "undocumented"
    REFUGEE = "refugee"
    ASYLEE = "asylee"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username: str = Column(String(120), unique=True, nullable=False)
    email: str = Column(String(255), unique=True, nullable=False)
    hashed_password: str = Column(String(512), nullable=False)
    full_name: str = Column(String(255), nullable=False)
    role: UserRole = Column(Enum(UserRole), nullable=False, default=UserRole.CASE_WORKER)
    is_active: bool = Column(Boolean, default=True)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())


class Applicant(Base):
    __tablename__ = "applicants"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    first_name: str = Column(String(120), nullable=False)
    last_name: str = Column(String(120), nullable=False)
    date_of_birth: date = Column(Date, nullable=False)
    ssn_last_four: str = Column(String(4))
    email: str = Column(String(255))
    phone: str = Column(String(20))
    address_line1: str = Column(String(255))
    address_line2: str = Column(String(255))
    city: str = Column(String(120))
    state: str = Column(String(2))
    zip_code: str = Column(String(10))
    citizenship_status: CitizenshipStatus = Column(
        Enum(CitizenshipStatus), default=CitizenshipStatus.US_CITIZEN
    )
    is_disabled: bool = Column(Boolean, default=False)
    is_elderly: bool = Column(Boolean, default=False)
    is_pregnant: bool = Column(Boolean, default=False)
    is_veteran: bool = Column(Boolean, default=False)
    primary_language: str = Column(String(50), default="English")
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    updated_at: datetime = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    household_members = relationship("HouseholdMember", back_populates="applicant", cascade="all, delete-orphan")
    income_records = relationship("IncomeRecord", back_populates="applicant", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="applicant", cascade="all, delete-orphan")


class HouseholdMember(Base):
    __tablename__ = "household_members"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    applicant_id: str = Column(UUID(as_uuid=True), ForeignKey("applicants.id"), nullable=False)
    first_name: str = Column(String(120), nullable=False)
    last_name: str = Column(String(120), nullable=False)
    date_of_birth: date = Column(Date, nullable=False)
    relationship: HouseholdRelationship = Column(Enum(HouseholdRelationship), nullable=False)
    ssn_last_four: str = Column(String(4))
    citizenship_status: CitizenshipStatus = Column(
        Enum(CitizenshipStatus), default=CitizenshipStatus.US_CITIZEN
    )
    is_disabled: bool = Column(Boolean, default=False)
    is_elderly: bool = Column(Boolean, default=False)
    is_pregnant: bool = Column(Boolean, default=False)
    purchases_and_prepares_together: bool = Column(Boolean, default=True)
    is_tax_dependent: bool = Column(Boolean, default=False)
    is_boarder: bool = Column(Boolean, default=False)
    is_live_in_aide: bool = Column(Boolean, default=False)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    # orm.relationship: the `relationship` column above hides the bare name inside this class
    applicant = orm.relationship("Applicant", back_populates="household_members")
    income_records = orm.relationship("MemberIncomeRecord", back_populates="member", cascade="all, delete-orphan")


class IncomeRecord(Base):
    __tablename__ = "income_records"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    applicant_id: str = Column(UUID(as_uuid=True), ForeignKey("applicants.id"), nullable=False)
    income_type: IncomeType = Column(Enum(IncomeType), nullable=False)
    amount_monthly: float = Column(Float, nullable=False)
    employer_name: str = Column(String(255))
    start_date: date = Column(Date)
    end_date: date = Column(Date)
    is_verified: bool = Column(Boolean, default=False)
    verification_source: str = Column(String(255))
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    applicant = relationship("Applicant", back_populates="income_records")


class MemberIncomeRecord(Base):
    __tablename__ = "member_income_records"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    member_id: str = Column(UUID(as_uuid=True), ForeignKey("household_members.id"), nullable=False)
    income_type: IncomeType = Column(Enum(IncomeType), nullable=False)
    amount_monthly: float = Column(Float, nullable=False)
    employer_name: str = Column(String(255))
    is_verified: bool = Column(Boolean, default=False)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    member = relationship("HouseholdMember", back_populates="income_records")


class Application(Base):
    __tablename__ = "applications"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    applicant_id: str = Column(UUID(as_uuid=True), ForeignKey("applicants.id"), nullable=False)
    programs_requested: str = Column(Text, nullable=False)  # JSON list of ProgramType
    status: ApplicationStatus = Column(
        Enum(ApplicationStatus), default=ApplicationStatus.DRAFT
    )
    submission_date: date = Column(Date)
    is_expedited: bool = Column(Boolean, default=False)
    expedited_reason: str = Column(Text)
    assigned_worker_id: str = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    shelter_costs_monthly: float = Column(Float, default=0)
    dependent_care_costs_monthly: float = Column(Float, default=0)
    medical_costs_monthly: float = Column(Float, default=0)
    child_support_paid_monthly: float = Column(Float, default=0)
    resources_total: float = Column(Float, default=0)
    notes: str = Column(Text)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    updated_at: datetime = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    applicant = relationship("Applicant", back_populates="applications")
    determinations = relationship("ProgramDetermination", back_populates="application", cascade="all, delete-orphan")
    verifications = relationship("Verification", back_populates="application", cascade="all, delete-orphan")
    notices = relationship("Notice", back_populates="application", cascade="all, delete-orphan")


class ProgramDetermination(Base):
    __tablename__ = "program_determinations"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: str = Column(UUID(as_uuid=True), ForeignKey("applications.id"), nullable=False)
    program: ProgramType = Column(Enum(ProgramType), nullable=False)
    is_eligible: bool = Column(Boolean, nullable=False)
    denial_reasons: str = Column(Text)  # JSON list
    monthly_benefit_amount: float = Column(Float)
    household_size_used: int = Column(Integer)
    gross_income_monthly: float = Column(Float)
    net_income_monthly: float = Column(Float)
    income_limit_used: float = Column(Float)
    resource_limit_used: float = Column(Float)
    is_categorically_eligible: bool = Column(Boolean, default=False)
    coverage_group: str = Column(String(120))
    effective_date: date = Column(Date)
    end_date: date = Column(Date)
    determined_by_id: str = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    determined_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    ai_reasoning: str = Column(Text)

    application = relationship("Application", back_populates="determinations")


class Verification(Base):
    __tablename__ = "verifications"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: str = Column(UUID(as_uuid=True), ForeignKey("applications.id"), nullable=False)
    verification_type: VerificationType = Column(Enum(VerificationType), nullable=False)
    status: VerificationStatus = Column(
        Enum(VerificationStatus), default=VerificationStatus.REQUIRED
    )
    method: VerificationMethod = Column(Enum(VerificationMethod))
    document_name: str = Column(String(255))
    document_url: str = Column(String(1024))
    verified_by_id: str = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    verified_at: datetime = Column(DateTime(timezone=True))
    notes: str = Column(Text)
    due_date: date = Column(Date)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    application = relationship("Application", back_populates="verifications")


class Case(Base):
    __tablename__ = "cases"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: str = Column(UUID(as_uuid=True), ForeignKey("applications.id"), nullable=False)
    case_number: str = Column(String(20), unique=True, nullable=False)
    program: ProgramType = Column(Enum(ProgramType), nullable=False)
    status: CaseStatus = Column(Enum(CaseStatus), default=CaseStatus.ACTIVE)
    monthly_benefit: float = Column(Float)
    effective_date: date = Column(Date, nullable=False)
    next_redetermination_date: date = Column(Date)
    certification_period_months: int = Column(Integer, default=12)
    assigned_worker_id: str = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    tanf_months_used: int = Column(Integer, default=0)
    last_change_date: date = Column(Date)
    closure_reason: str = Column(Text)
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())
    updated_at: datetime = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Notice(Base):
    __tablename__ = "notices"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: str = Column(UUID(as_uuid=True), ForeignKey("applications.id"), nullable=False)
    notice_type: NoticeType = Column(Enum(NoticeType), nullable=False)
    program: ProgramType = Column(Enum(ProgramType), nullable=False)
    content: str = Column(Text, nullable=False)
    effective_date: date = Column(Date, nullable=False)
    mailing_date: date = Column(Date)
    language: str = Column(String(50), default="English")
    includes_fair_hearing_rights: bool = Column(Boolean, default=True)
    regulation_citation: str = Column(String(255))
    created_at: datetime = Column(DateTime(timezone=True), server_default=func.now())

    application = relationship("Application", back_populates="notices")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: str = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: str = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    action: str = Column(String(120), nullable=False)
    resource_type: str = Column(String(80), nullable=False)
    resource_id: str = Column(String(80))
    details: str = Column(Text)
    ip_address: str = Column(String(45))
    timestamp: datetime = Column(DateTime(timezone=True), server_default=func.now())
