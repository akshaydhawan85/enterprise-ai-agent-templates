"""
Prior Authorization Agent — Pydantic Models and Enums
All data transfer objects for the prior authorization system.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# -- Enums -------------------------------------------------------------------

class AuthStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    DENIED = "denied"
    APPEAL = "appeal"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class Urgency(str, Enum):
    URGENT = "urgent"
    STANDARD = "standard"
    RETROSPECTIVE = "retrospective"


class ServiceType(str, Enum):
    MEDICATION = "medication"
    PROCEDURE = "procedure"
    IMAGING = "imaging"
    DME = "dme"  # Durable Medical Equipment
    INPATIENT = "inpatient"
    OUTPATIENT = "outpatient"
    BEHAVIORAL_HEALTH = "behavioral_health"
    HOME_HEALTH = "home_health"
    GENETIC_TESTING = "genetic_testing"
    SPECIALTY_REFERRAL = "specialty_referral"


class PayerDecision(str, Enum):
    APPROVED = "approved"
    DENIED = "denied"
    PENDING = "pending"
    PARTIAL = "partial"
    MODIFIED = "modified"
    CANCELLED = "cancelled"


class DenialReason(str, Enum):
    NOT_MEDICALLY_NECESSARY = "not_medically_necessary"
    STEP_THERAPY_REQUIRED = "step_therapy_required"
    OUT_OF_NETWORK = "out_of_network"
    QUANTITY_LIMIT_EXCEEDED = "quantity_limit_exceeded"
    AGE_RESTRICTION = "age_restriction"
    EXPERIMENTAL = "experimental"
    DUPLICATE_REQUEST = "duplicate_request"
    MISSING_DOCUMENTATION = "missing_documentation"
    FORMULARY_EXCLUSION = "formulary_exclusion"
    BENEFIT_NOT_COVERED = "benefit_not_covered"


class ClinicalGuidelineSource(str, Enum):
    INTERQUAL = "interqual"
    MCG = "mcg"  # Milliman Care Guidelines
    CMS_NCD = "cms_ncd"  # CMS National Coverage Determination
    CMS_LCD = "cms_lcd"  # CMS Local Coverage Determination
    ACR = "acr"  # American College of Radiology
    NCCN = "nccn"  # National Comprehensive Cancer Network
    AMA = "ama"
    CUSTOM = "custom"


# -- Core Models -------------------------------------------------------------

class Patient(BaseModel):
    """Patient demographics and identifiers."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    fhir_id: Optional[str] = None
    mrn: Optional[str] = Field(None, description="Medical Record Number")
    first_name: str
    last_name: str
    date_of_birth: date
    gender: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Condition(BaseModel):
    """Patient diagnosis / condition."""
    icd10_code: str = Field(..., description="ICD-10-CM code (e.g., E11.65)")
    description: str
    onset_date: Optional[date] = None
    clinical_status: str = Field(default="active", description="active, recurrence, relapse, inactive, remission, resolved")
    verification_status: str = Field(default="confirmed", description="unconfirmed, provisional, differential, confirmed")


class Medication(BaseModel):
    """Patient medication."""
    ndc_code: Optional[str] = None
    rxnorm_code: Optional[str] = None
    name: str
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str = Field(default="active", description="active, completed, stopped, on-hold")
    prescriber: Optional[str] = None


class Procedure(BaseModel):
    """Clinical procedure."""
    cpt_code: str = Field(..., description="CPT code (e.g., 27447)")
    description: str
    hcpcs_code: Optional[str] = None
    date_of_service: Optional[date] = None
    quantity: int = 1
    provider_npi: Optional[str] = None
    facility_npi: Optional[str] = None


class Coverage(BaseModel):
    """Insurance coverage details."""
    payer_id: str
    payer_name: str
    plan_id: Optional[str] = None
    plan_name: Optional[str] = None
    member_id: str
    group_number: Optional[str] = None
    subscriber_id: Optional[str] = None
    coverage_start: Optional[date] = None
    coverage_end: Optional[date] = None
    plan_type: Optional[str] = Field(None, description="HMO, PPO, EPO, POS, HDHP")
    in_network: bool = True


class ClinicalEvidence(BaseModel):
    """Clinical evidence supporting medical necessity."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    evidence_type: str = Field(description="lab_result, imaging_report, clinical_note, pathology, peer_reviewed_study")
    title: str
    content: str
    source: Optional[str] = None
    date_collected: Optional[date] = None
    guideline_source: Optional[ClinicalGuidelineSource] = None
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)


class PayerRule(BaseModel):
    """Payer-specific prior authorization rule."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    payer_id: str
    payer_name: str
    service_type: ServiceType
    cpt_codes: list[str] = Field(default_factory=list)
    icd10_codes: list[str] = Field(default_factory=list)
    requires_prior_auth: bool = True
    medical_necessity_criteria: list[str] = Field(default_factory=list)
    step_therapy_required: bool = False
    step_therapy_drugs: list[str] = Field(default_factory=list)
    quantity_limit: Optional[int] = None
    quantity_period_days: Optional[int] = None
    age_min: Optional[int] = None
    age_max: Optional[int] = None
    gender_restriction: Optional[str] = None
    documentation_required: list[str] = Field(default_factory=list)
    turnaround_hours: int = 336  # 14 days default
    effective_date: Optional[date] = None
    expiration_date: Optional[date] = None
    notes: Optional[str] = None


class MedicalNecessityResult(BaseModel):
    """Result of a medical necessity assessment."""
    score: int = Field(..., ge=0, le=100)
    recommendation: str = Field(description="approve, deny, request_info, peer_review")
    criteria_met: list[str] = Field(default_factory=list)
    criteria_not_met: list[str] = Field(default_factory=list)
    guideline_source: Optional[ClinicalGuidelineSource] = None
    guideline_reference: Optional[str] = None
    clinical_rationale: str = ""
    evidence_summary: list[str] = Field(default_factory=list)


class StepTherapyResult(BaseModel):
    """Result of step therapy compliance check."""
    compliant: bool
    required_drugs: list[str] = Field(default_factory=list)
    tried_drugs: list[str] = Field(default_factory=list)
    failed_drugs: list[str] = Field(default_factory=list)
    missing_drugs: list[str] = Field(default_factory=list)
    notes: Optional[str] = None


class RuleMatchResult(BaseModel):
    """Result of matching patient data against payer rules."""
    requires_prior_auth: bool
    matched_rule_id: Optional[str] = None
    payer_id: str
    payer_name: str
    criteria_results: list[dict[str, Any]] = Field(default_factory=list)
    step_therapy: Optional[StepTherapyResult] = None
    quantity_check: Optional[dict[str, Any]] = None
    age_gender_check: Optional[dict[str, Any]] = None
    overall_pass: bool = False
    recommended_action: str = ""


# -- Auth Request ------------------------------------------------------------

class AuthRequest(BaseModel):
    """A prior authorization request."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient: Patient
    coverage: Coverage
    service_type: ServiceType
    urgency: Urgency = Urgency.STANDARD
    requesting_provider_npi: Optional[str] = None
    requesting_provider_name: Optional[str] = None
    servicing_provider_npi: Optional[str] = None
    facility_npi: Optional[str] = None
    diagnoses: list[Condition] = Field(default_factory=list)
    procedures: list[Procedure] = Field(default_factory=list)
    medications: list[Medication] = Field(default_factory=list)
    clinical_evidence: list[ClinicalEvidence] = Field(default_factory=list)
    clinical_notes: Optional[str] = None
    status: AuthStatus = AuthStatus.DRAFT
    payer_decision: Optional[PayerDecision] = None
    payer_reference_number: Optional[str] = None
    payer_response_date: Optional[datetime] = None
    denial_reasons: list[DenialReason] = Field(default_factory=list)
    appeal_count: int = 0
    medical_necessity: Optional[MedicalNecessityResult] = None
    rule_match: Optional[RuleMatchResult] = None
    agent_reasoning: Optional[str] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class PriorAuth(BaseModel):
    """Lightweight prior auth response/summary."""
    id: str
    patient_name: str
    payer_name: str
    service_type: ServiceType
    urgency: Urgency
    status: AuthStatus
    payer_decision: Optional[PayerDecision] = None
    medical_necessity_score: Optional[int] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime
    payer_reference_number: Optional[str] = None


class AppealLetter(BaseModel):
    """Generated appeal letter for denied prior auth."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    auth_request_id: str
    appeal_number: int = 1
    denial_reasons: list[DenialReason] = Field(default_factory=list)
    clinical_argument: str
    cited_evidence: list[str] = Field(default_factory=list)
    peer_reviewed_references: list[str] = Field(default_factory=list)
    full_letter: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class Review(BaseModel):
    """Agent review of a prior auth request."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    auth_request_id: str
    reviewer: str = "agent"
    action: str = Field(description="approve, deny, escalate, request_info")
    reasoning: str
    medical_necessity: Optional[MedicalNecessityResult] = None
    rule_match: Optional[RuleMatchResult] = None
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# -- Audit -------------------------------------------------------------------

class AuditEntry(BaseModel):
    """Immutable hash-chained audit log entry."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    entity_type: str = Field(description="auth_request, appeal, review, patient, payer_rule")
    entity_id: str
    action: str = Field(description="created, updated, submitted, approved, denied, appealed, status_changed")
    actor: str
    previous_state: Optional[dict[str, Any]] = None
    new_state: Optional[dict[str, Any]] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    previous_hash: Optional[str] = None
    entry_hash: Optional[str] = None


# -- Turnaround Tracking ----------------------------------------------------

class TurnaroundRecord(BaseModel):
    """Tracks SLA compliance for a prior auth request."""
    auth_request_id: str
    urgency: Urgency
    sla_hours: int
    submitted_at: datetime
    resolved_at: Optional[datetime] = None
    elapsed_hours: Optional[float] = None
    within_sla: Optional[bool] = None
    payer_id: str
    payer_name: str


# -- Request/Response Models -------------------------------------------------

class AuthRequestCreate(BaseModel):
    """Request to create a new prior auth."""
    patient_first_name: str = Field(..., min_length=1, max_length=100)
    patient_last_name: str = Field(..., min_length=1, max_length=100)
    patient_date_of_birth: date
    patient_gender: Optional[str] = None
    patient_mrn: Optional[str] = None
    payer_id: str
    payer_name: str
    member_id: str
    group_number: Optional[str] = None
    plan_type: Optional[str] = None
    service_type: ServiceType
    urgency: Urgency = Urgency.STANDARD
    requesting_provider_npi: Optional[str] = None
    requesting_provider_name: Optional[str] = None
    icd10_codes: list[str] = Field(default_factory=list)
    cpt_codes: list[str] = Field(default_factory=list)
    medication_names: list[str] = Field(default_factory=list)
    clinical_notes: Optional[str] = None
    analyst_id: Optional[str] = "system"


class AuthRequestListResponse(BaseModel):
    """Paginated list of auth requests."""
    items: list[PriorAuth]
    total: int
    page: int
    page_size: int
    has_next: bool


class AppealRequest(BaseModel):
    """Request to generate and submit an appeal."""
    analyst_id: str
    additional_evidence: Optional[str] = None
    additional_clinical_notes: Optional[str] = None


class TurnaroundReport(BaseModel):
    """Turnaround SLA compliance report."""
    total_requests: int
    within_sla: int
    outside_sla: int
    sla_compliance_rate: float
    avg_turnaround_hours: float
    by_urgency: dict[str, dict[str, Any]] = Field(default_factory=dict)
    by_payer: dict[str, dict[str, Any]] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    database: str
    redis: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
