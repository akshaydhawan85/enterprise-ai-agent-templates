"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from .models import (
    ApplicationStatus,
    CaseStatus,
    CitizenshipStatus,
    HouseholdRelationship,
    IncomeType,
    NoticeType,
    ProgramType,
    UserRole,
    VerificationMethod,
    VerificationStatus,
    VerificationType,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    user_id: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=255)
    role: UserRole = UserRole.CASE_WORKER


class UserOut(BaseModel):
    id: UUID
    username: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Household Members
# ---------------------------------------------------------------------------

class HouseholdMemberCreate(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    relationship: HouseholdRelationship
    ssn_last_four: Optional[str] = None
    citizenship_status: CitizenshipStatus = CitizenshipStatus.US_CITIZEN
    is_disabled: bool = False
    is_elderly: bool = False
    is_pregnant: bool = False
    purchases_and_prepares_together: bool = True
    is_tax_dependent: bool = False
    is_boarder: bool = False
    is_live_in_aide: bool = False


class HouseholdMemberOut(HouseholdMemberCreate):
    id: UUID
    applicant_id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Income
# ---------------------------------------------------------------------------

class IncomeRecordCreate(BaseModel):
    income_type: IncomeType
    amount_monthly: float = Field(ge=0)
    employer_name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class IncomeRecordOut(IncomeRecordCreate):
    id: UUID
    applicant_id: UUID
    is_verified: bool
    verification_source: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class MemberIncomeCreate(BaseModel):
    income_type: IncomeType
    amount_monthly: float = Field(ge=0)
    employer_name: Optional[str] = None


class MemberIncomeOut(MemberIncomeCreate):
    id: UUID
    member_id: UUID
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Applicant
# ---------------------------------------------------------------------------

class ApplicantCreate(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    ssn_last_four: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    citizenship_status: CitizenshipStatus = CitizenshipStatus.US_CITIZEN
    is_disabled: bool = False
    is_elderly: bool = False
    is_pregnant: bool = False
    is_veteran: bool = False
    primary_language: str = "English"
    household_members: list[HouseholdMemberCreate] = []
    income_records: list[IncomeRecordCreate] = []


class ApplicantOut(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    date_of_birth: date
    ssn_last_four: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    citizenship_status: CitizenshipStatus
    is_disabled: bool
    is_elderly: bool
    is_pregnant: bool
    is_veteran: bool
    primary_language: str
    created_at: datetime
    household_members: list[HouseholdMemberOut] = []
    income_records: list[IncomeRecordOut] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

class ApplicationCreate(BaseModel):
    applicant_id: UUID
    programs_requested: list[ProgramType]
    shelter_costs_monthly: float = 0
    dependent_care_costs_monthly: float = 0
    medical_costs_monthly: float = 0
    child_support_paid_monthly: float = 0
    resources_total: float = 0
    notes: Optional[str] = None

    @field_validator("programs_requested", mode="before")
    @classmethod
    def validate_programs(cls, v: Any) -> list[ProgramType]:
        if isinstance(v, str):
            v = json.loads(v)
        return v


class ApplicationOut(BaseModel):
    id: UUID
    applicant_id: UUID
    programs_requested: list[str]
    status: ApplicationStatus
    submission_date: Optional[date] = None
    is_expedited: bool
    expedited_reason: Optional[str] = None
    shelter_costs_monthly: float
    dependent_care_costs_monthly: float
    medical_costs_monthly: float
    child_support_paid_monthly: float
    resources_total: float
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("programs_requested", mode="before")
    @classmethod
    def parse_programs(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return json.loads(v)
        return v


class ApplicationSubmit(BaseModel):
    """Payload to move application from draft -> submitted."""
    pass


# ---------------------------------------------------------------------------
# Eligibility
# ---------------------------------------------------------------------------

class EligibilityRequest(BaseModel):
    application_id: UUID
    programs: Optional[list[ProgramType]] = None  # None = all requested


class ProgramEligibilityResult(BaseModel):
    program: ProgramType
    is_eligible: bool
    denial_reasons: list[str] = []
    monthly_benefit_amount: Optional[float] = None
    household_size_used: int
    gross_income_monthly: float
    net_income_monthly: Optional[float] = None
    income_limit_used: float
    is_categorically_eligible: bool = False
    coverage_group: Optional[str] = None
    ai_reasoning: Optional[str] = None


class EligibilityResponse(BaseModel):
    application_id: UUID
    applicant_name: str
    results: list[ProgramEligibilityResult]
    is_expedited: bool = False
    expedited_reason: Optional[str] = None
    verification_requirements: list[dict] = []
    timestamp: datetime


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

class VerificationCreate(BaseModel):
    verification_type: VerificationType
    method: Optional[VerificationMethod] = None
    document_name: Optional[str] = None
    due_date: Optional[date] = None


class VerificationUpdate(BaseModel):
    status: VerificationStatus
    method: Optional[VerificationMethod] = None
    document_name: Optional[str] = None
    document_url: Optional[str] = None
    notes: Optional[str] = None


class VerificationOut(BaseModel):
    id: UUID
    application_id: UUID
    verification_type: VerificationType
    status: VerificationStatus
    method: Optional[VerificationMethod] = None
    document_name: Optional[str] = None
    due_date: Optional[date] = None
    verified_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Cases
# ---------------------------------------------------------------------------

class CaseOut(BaseModel):
    id: UUID
    application_id: UUID
    case_number: str
    program: ProgramType
    status: CaseStatus
    monthly_benefit: Optional[float] = None
    effective_date: date
    next_redetermination_date: Optional[date] = None
    certification_period_months: int
    tanf_months_used: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CaseUpdate(BaseModel):
    status: Optional[CaseStatus] = None
    monthly_benefit: Optional[float] = None
    closure_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Notices
# ---------------------------------------------------------------------------

class NoticeOut(BaseModel):
    id: UUID
    application_id: UUID
    notice_type: NoticeType
    program: ProgramType
    content: str
    effective_date: date
    mailing_date: Optional[date] = None
    language: str
    includes_fair_hearing_rights: bool
    regulation_citation: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

class ProgramAnalytics(BaseModel):
    program: ProgramType
    total_applications: int
    approved: int
    denied: int
    pending: int
    approval_rate: float
    average_benefit: Optional[float] = None
    average_processing_days: Optional[float] = None


class DashboardAnalytics(BaseModel):
    total_active_cases: int
    total_applications_mtd: int
    programs: list[ProgramAnalytics]
    expedited_pending: int
    overdue_redeterminations: int


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: UUID
    user_id: Optional[UUID] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Agent chat
# ---------------------------------------------------------------------------

class AgentMessage(BaseModel):
    message: str
    application_id: Optional[UUID] = None
    context: Optional[dict] = None


class AgentResponse(BaseModel):
    reply: str
    tool_calls: list[dict] = []
    eligibility_results: Optional[EligibilityResponse] = None


# ---------------------------------------------------------------------------
# Income calculation detail
# ---------------------------------------------------------------------------

class IncomeBreakdown(BaseModel):
    total_earned: float
    total_unearned: float
    total_excluded: float
    gross_income: float
    earned_income_deduction: float
    standard_deduction: float
    dependent_care_deduction: float
    medical_deduction: float
    excess_shelter_deduction: float
    child_support_deduction: float
    total_deductions: float
    net_income: float


class HouseholdCompositionResult(BaseModel):
    program: ProgramType
    household_size: int
    members_included: list[str]
    members_excluded: list[str]
    exclusion_reasons: dict[str, str] = {}
    notes: list[str] = []
