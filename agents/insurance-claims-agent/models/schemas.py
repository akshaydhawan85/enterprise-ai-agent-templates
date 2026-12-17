"""
Pydantic models and enums for the Insurance Claims Agent.
"""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, EmailStr, ConfigDict


# ── Enums ─────────────────────────────────────────────────────


class ClaimType(str, enum.Enum):
    AUTO_COLLISION = "auto_collision"
    AUTO_COMPREHENSIVE = "auto_comprehensive"
    AUTO_LIABILITY = "auto_liability"
    PROPERTY_DAMAGE = "property_damage"
    BODILY_INJURY = "bodily_injury"
    PERSONAL_INJURY_PROTECTION = "personal_injury_protection"
    UNINSURED_MOTORIST = "uninsured_motorist"
    HOMEOWNERS = "homeowners"
    RENTERS = "renters"
    COMMERCIAL_PROPERTY = "commercial_property"
    WORKERS_COMPENSATION = "workers_compensation"
    GENERAL_LIABILITY = "general_liability"


class ClaimStatus(str, enum.Enum):
    FNOL = "fnol"
    UNDER_INVESTIGATION = "under_investigation"
    EVALUATION = "evaluation"
    NEGOTIATION = "negotiation"
    APPROVED = "approved"
    DENIED = "denied"
    SETTLED = "settled"
    CLOSED = "closed"
    REOPENED = "reopened"
    LITIGATION = "litigation"
    SUBROGATION = "subrogation"


class FraudRisk(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DocumentType(str, enum.Enum):
    ACCIDENT_REPORT = "accident_report"
    POLICE_REPORT = "police_report"
    MEDICAL_RECORD = "medical_record"
    MEDICAL_BILL = "medical_bill"
    REPAIR_ESTIMATE = "repair_estimate"
    PHOTO = "photo"
    WITNESS_STATEMENT = "witness_statement"
    POLICY_DOCUMENT = "policy_document"
    CORRESPONDENCE = "correspondence"
    LEGAL_DOCUMENT = "legal_document"
    EXPERT_REPORT = "expert_report"
    OTHER = "other"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    PROCESSING = "processing"
    ISSUED = "issued"
    CLEARED = "cleared"
    VOIDED = "voided"
    RETURNED = "returned"


class AuthorityLevel(str, enum.Enum):
    AUTO = "auto"
    ADJUSTER = "adjuster"
    SUPERVISOR = "supervisor"
    MANAGER = "manager"
    DIRECTOR = "director"


class SettlementStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    SENT_TO_CLAIMANT = "sent_to_claimant"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COUNTER_OFFERED = "counter_offered"


# ── Policy Schemas ────────────────────────────────────────────


class CoverageLimits(BaseModel):
    bodily_injury_per_person: Decimal = Decimal("0")
    bodily_injury_per_accident: Decimal = Decimal("0")
    property_damage: Decimal = Decimal("0")
    collision: Decimal = Decimal("0")
    comprehensive: Decimal = Decimal("0")
    medical_payments: Decimal = Decimal("0")
    uninsured_motorist: Decimal = Decimal("0")
    dwelling: Decimal = Decimal("0")
    personal_property: Decimal = Decimal("0")
    personal_liability: Decimal = Decimal("0")
    loss_of_use: Decimal = Decimal("0")


class Deductibles(BaseModel):
    collision: Decimal = Decimal("0")
    comprehensive: Decimal = Decimal("0")
    all_perils: Decimal = Decimal("0")
    wind_hail: Decimal = Decimal("0")


class PolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_number: str
    holder_name: str
    holder_email: Optional[str] = None
    holder_phone: Optional[str] = None
    policy_type: str
    effective_date: date
    expiration_date: date
    premium: Optional[Decimal] = None
    coverage_limits: dict[str, Any] = {}
    deductibles: dict[str, Any] = {}
    exclusions: list[str] = []
    state: str
    created_at: datetime


# ── Claim Schemas ─────────────────────────────────────────────


class ClaimCreate(BaseModel):
    policy_number: str = Field(..., description="Policy number for the claim")
    claim_type: ClaimType
    date_of_loss: date
    location: Optional[str] = None
    description: str = Field(..., min_length=10, max_length=5000)
    claimant_name: str = Field(..., min_length=1, max_length=200)
    claimant_phone: Optional[str] = None
    claimant_email: Optional[str] = None
    metadata: dict[str, Any] = {}


class ClaimUpdate(BaseModel):
    status: Optional[ClaimStatus] = None
    assigned_adjuster: Optional[str] = None
    description: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_number: str
    policy_id: UUID
    claim_type: ClaimType
    status: ClaimStatus
    date_of_loss: date
    date_reported: datetime
    location: Optional[str] = None
    description: str
    claimant_name: str
    claimant_phone: Optional[str] = None
    claimant_email: Optional[str] = None
    assigned_adjuster: Optional[str] = None
    fraud_risk: FraudRisk = FraudRisk.LOW
    fraud_score: Decimal = Decimal("0")
    total_reserve: Decimal = Decimal("0")
    total_paid: Decimal = Decimal("0")
    authority_level: AuthorityLevel = AuthorityLevel.AUTO
    state: Optional[str] = None
    metadata: dict[str, Any] = {}
    created_at: datetime
    updated_at: datetime


class ClaimDetail(ClaimResponse):
    documents: list[DocumentResponse] = []
    assessments: list[AssessmentResponse] = []
    fraud_indicators: list[FraudIndicatorResponse] = []
    reserves: list[ReserveResponse] = []
    payments: list[PaymentResponse] = []
    timeline: list[AuditEntry] = []


class ClaimListResponse(BaseModel):
    claims: list[ClaimResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ── Document Schemas ──────────────────────────────────────────


class DocumentUpload(BaseModel):
    document_type: DocumentType
    uploaded_by: Optional[str] = None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    document_type: DocumentType
    file_name: str
    file_path: str
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    extracted_text: Optional[str] = None
    extracted_data: dict[str, Any] = {}
    classification: dict[str, Any] = {}
    uploaded_by: Optional[str] = None
    created_at: datetime


# ── Assessment Schemas ────────────────────────────────────────


class AssessmentCreate(BaseModel):
    assessment_type: str = "comprehensive"
    notes: Optional[str] = None
    assessed_by: Optional[str] = None


class VehicleDamage(BaseModel):
    description: str = ""
    repair_estimate: Decimal = Decimal("0")
    total_loss: bool = False
    actual_cash_value: Decimal = Decimal("0")
    salvage_value: Decimal = Decimal("0")
    diminished_value: Decimal = Decimal("0")


class PropertyDamage(BaseModel):
    description: str = ""
    repair_estimate: Decimal = Decimal("0")
    replacement_cost: Decimal = Decimal("0")
    actual_cash_value: Decimal = Decimal("0")
    contents_damage: Decimal = Decimal("0")


class BodilyInjury(BaseModel):
    description: str = ""
    injury_severity: int = Field(1, ge=1, le=5)
    medical_expenses: Decimal = Decimal("0")
    future_medical: Decimal = Decimal("0")
    lost_wages: Decimal = Decimal("0")
    future_lost_wages: Decimal = Decimal("0")
    permanent_impairment: Decimal = Decimal("0")


class PainSuffering(BaseModel):
    multiplier: Decimal = Decimal("1.5")
    amount: Decimal = Decimal("0")
    methodology: str = "multiplier"
    factors: list[str] = []


class AssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    assessment_type: str
    vehicle_damage: dict[str, Any] = {}
    property_damage: dict[str, Any] = {}
    bodily_injury: dict[str, Any] = {}
    pain_suffering: dict[str, Any] = {}
    total_estimated: Decimal = Decimal("0")
    confidence_score: Decimal = Decimal("0")
    notes: Optional[str] = None
    assessed_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ── Fraud Indicator Schemas ───────────────────────────────────


class FraudIndicatorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    indicator_name: str
    indicator_code: str
    score: Decimal
    severity: FraudRisk
    description: Optional[str] = None
    evidence: dict[str, Any] = {}
    flagged: bool = False
    reviewed: bool = False
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class FraudAnalysisResponse(BaseModel):
    claim_id: UUID
    overall_score: Decimal
    risk_level: FraudRisk
    indicators: list[FraudIndicatorResponse]
    recommendation: str
    auto_refer: bool = False


# ── Reserve Schemas ───────────────────────────────────────────


class ReserveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    reserve_type: str
    amount: Decimal
    case_reserve: Decimal = Decimal("0")
    ibnr_reserve: Decimal = Decimal("0")
    loss_development: Decimal = Decimal("1.0")
    confidence_level: Decimal = Decimal("0.80")
    methodology: Optional[str] = None
    notes: Optional[str] = None
    approved_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ReserveEstimateResponse(BaseModel):
    claim_id: UUID
    reserves: list[ReserveResponse]
    total_reserve: Decimal
    total_case_reserve: Decimal
    total_ibnr: Decimal
    adequacy_rating: str
    notes: str = ""


# ── Payment Schemas ───────────────────────────────────────────


class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_type: str
    payee_name: str
    payee_address: Optional[str] = None
    notes: Optional[str] = None


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    payment_status: PaymentStatus
    amount: Decimal
    payment_type: str
    payee_name: str
    payee_address: Optional[str] = None
    check_number: Optional[str] = None
    reference_number: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    issued_at: Optional[datetime] = None
    cleared_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ── Settlement Schemas ────────────────────────────────────────


class SettlementCreate(BaseModel):
    notes: Optional[str] = None


class ItemizedBreakdown(BaseModel):
    vehicle_damage: Decimal = Decimal("0")
    property_damage: Decimal = Decimal("0")
    medical_expenses: Decimal = Decimal("0")
    future_medical: Decimal = Decimal("0")
    lost_wages: Decimal = Decimal("0")
    future_lost_wages: Decimal = Decimal("0")
    pain_and_suffering: Decimal = Decimal("0")
    other_damages: Decimal = Decimal("0")
    deductible: Decimal = Decimal("0")
    subrogation_credit: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


class SettlementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    offer_amount: Decimal
    itemized_breakdown: dict[str, Any] = {}
    demand_amount: Optional[Decimal] = None
    counter_offer: Optional[Decimal] = None
    final_amount: Optional[Decimal] = None
    authority_required: AuthorityLevel
    approved: bool = False
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    claimant_accepted: Optional[bool] = None
    accepted_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ── Approval Schemas ──────────────────────────────────────────


class ApprovalRequest(BaseModel):
    approved_by: str
    authority_level: AuthorityLevel
    notes: Optional[str] = None


class ApprovalResponse(BaseModel):
    claim_id: UUID
    approved: bool
    authority_level: AuthorityLevel
    approved_by: str
    settlement_amount: Optional[Decimal] = None
    notes: str = ""


# ── Audit Schemas ─────────────────────────────────────────────


class AuditEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_type: str
    entity_id: UUID
    action: str
    actor: str
    old_values: dict[str, Any] = {}
    new_values: dict[str, Any] = {}
    ip_address: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class AuditListResponse(BaseModel):
    entries: list[AuditEntry]
    total: int


# ── Subrogation Schemas ──────────────────────────────────────


class SubrogationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    liable_party_name: Optional[str] = None
    liable_party_insurer: Optional[str] = None
    liable_party_policy: Optional[str] = None
    liability_percentage: Decimal = Decimal("0")
    recovery_potential: Decimal = Decimal("0")
    amount_recovered: Decimal = Decimal("0")
    status: str = "identified"
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ── Medical Code Schemas ──────────────────────────────────────


class MedicalCodeResponse(BaseModel):
    code: str
    code_type: str
    description: str
    category: Optional[str] = None
    severity: Optional[int] = None
    avg_cost: Optional[Decimal] = None


class MedicalCodeValidation(BaseModel):
    codes: list[MedicalCodeResponse]
    total_estimated_cost: Decimal
    severity_assessment: str
    treatment_summary: str


# ── Health Check ──────────────────────────────────────────────


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    uptime_seconds: float
    active_claims: int = 0


# Forward reference updates
ClaimDetail.model_rebuild()
