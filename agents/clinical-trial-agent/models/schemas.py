"""
Pydantic models for the Clinical Trial Patient Matching Agent.

All models that cross API boundaries use de-identified patient data.
Internal models carry a clear ``_internal`` suffix when they may hold PHI.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ── Enumerations ────────────────────────────────────────────────────────

class TrialPhase(str, Enum):
    EARLY_PHASE_1 = "Early Phase 1"
    PHASE_1 = "Phase 1"
    PHASE_2 = "Phase 2"
    PHASE_3 = "Phase 3"
    PHASE_4 = "Phase 4"
    NOT_APPLICABLE = "Not Applicable"


class TrialStatus(str, Enum):
    NOT_YET_RECRUITING = "NOT_YET_RECRUITING"
    RECRUITING = "RECRUITING"
    ENROLLING_BY_INVITATION = "ENROLLING_BY_INVITATION"
    ACTIVE_NOT_RECRUITING = "ACTIVE_NOT_RECRUITING"
    COMPLETED = "COMPLETED"
    SUSPENDED = "SUSPENDED"
    TERMINATED = "TERMINATED"
    WITHDRAWN = "WITHDRAWN"


class MatchStatus(str, Enum):
    PENDING = "pending"
    MATCHED = "matched"
    NO_MATCH = "no_match"
    REVIEW_REQUIRED = "review_required"
    IRB_PENDING = "irb_pending"
    IRB_APPROVED = "irb_approved"
    IRB_REJECTED = "irb_rejected"


class ConsentStatus(str, Enum):
    GRANTED = "granted"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"


class ConsentPurpose(str, Enum):
    RESEARCH = "research"
    TREATMENT = "treatment"
    OPERATIONS = "operations"
    MARKETING = "marketing"


class Role(str, Enum):
    PI = "PI"               # Principal Investigator
    CRC = "CRC"             # Clinical Research Coordinator
    SPONSOR = "Sponsor"     # Study Sponsor


class IRBDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFICATIONS_REQUIRED = "modifications_required"


class AuditAction(str, Enum):
    VIEW = "view"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    EXPORT = "export"
    MATCH = "match"
    DE_IDENTIFY = "de_identify"
    RE_IDENTIFY = "re_identify"


# ── FHIR-aligned Patient (de-identified) ───────────────────────────────

class Condition(BaseModel):
    code: str = Field(..., description="SNOMED CT or ICD-10 code")
    display: str = Field(..., description="Human-readable condition name")
    onset_date: str | None = Field(None, description="Year only for Safe Harbor")
    clinical_status: str = "active"


class Medication(BaseModel):
    code: str = Field(..., description="RxNorm code")
    display: str = Field(..., description="Medication name")
    status: str = "active"
    dosage: str | None = None


class Observation(BaseModel):
    code: str = Field(..., description="LOINC code")
    display: str = Field(..., description="Observation type")
    value: str | None = None
    unit: str | None = None
    effective_date: str | None = Field(None, description="Year only for Safe Harbor")


class Procedure(BaseModel):
    code: str = Field(..., description="CPT or SNOMED CT code")
    display: str = Field(..., description="Procedure name")
    performed_date: str | None = None
    status: str = "completed"


class AllergyIntolerance(BaseModel):
    code: str
    display: str
    category: str | None = None  # food | medication | environment | biologic
    criticality: str | None = None  # low | high | unable-to-assess


class Patient(BaseModel):
    """De-identified patient representation. No PHI fields are present."""
    model_config = ConfigDict(from_attributes=True)

    patient_token: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Opaque token replacing real patient ID",
    )
    age: int | None = Field(None, ge=0, le=89, description="Capped at 89 per Safe Harbor")
    gender: str | None = None
    conditions: list[Condition] = []
    medications: list[Medication] = []
    observations: list[Observation] = []
    procedures: list[Procedure] = []
    allergies: list[AllergyIntolerance] = []
    state: str | None = Field(None, description="US state only (no smaller geography)")


# ── Clinical Trial ──────────────────────────────────────────────────────

class EligibilityCriteria(BaseModel):
    criterion_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    category: str = Field(..., description="inclusion | exclusion")
    description: str
    fhir_query_hint: str | None = Field(
        None,
        description="Suggested FHIR search to verify this criterion",
    )


class TrialContact(BaseModel):
    name: str | None = None
    role: str | None = None
    phone: str | None = None
    email: str | None = None


class TrialLocation(BaseModel):
    facility: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    status: str | None = None


class Trial(BaseModel):
    nct_id: str = Field(..., description="ClinicalTrials.gov NCT identifier")
    title: str
    brief_summary: str | None = None
    detailed_description: str | None = None
    phase: TrialPhase | None = None
    status: TrialStatus = TrialStatus.RECRUITING
    conditions: list[str] = []
    interventions: list[str] = []
    eligibility_criteria: list[EligibilityCriteria] = []
    eligibility_criteria_text: str | None = Field(
        None, description="Raw eligibility text from ClinicalTrials.gov"
    )
    sponsor: str | None = None
    contacts: list[TrialContact] = []
    locations: list[TrialLocation] = []
    start_date: str | None = None
    completion_date: str | None = None
    enrollment: int | None = None
    url: str | None = None


# ── Match / Scoring ─────────────────────────────────────────────────────

class CriterionScore(BaseModel):
    criterion_id: str
    criterion_text: str
    met: bool | None = Field(
        None, description="True = met, False = not met, None = unable to determine"
    )
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    evidence: str | None = None
    notes: str | None = None


class Match(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    match_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_token: str
    nct_id: str
    trial_title: str | None = None
    status: MatchStatus = MatchStatus.PENDING
    overall_score: float = Field(0.0, ge=0.0, le=1.0)
    inclusion_scores: list[CriterionScore] = []
    exclusion_scores: list[CriterionScore] = []
    contraindications: list[str] = []
    recommendation: str | None = Field(
        None,
        description="Never recommends enrollment; only indicates potential suitability for clinician review",
    )
    created_at: datetime = Field(default_factory=datetime.utcnow)
    reviewed_by: str | None = None


# ── Match request / response ────────────────────────────────────────────

class MatchRequest(BaseModel):
    patient_id: str = Field(..., description="Internal patient ID (will be de-identified)")
    condition_query: str | None = Field(None, description="Primary condition to match on")
    location_state: str | None = Field(None, description="Preferred US state for trial location")
    max_results: int = Field(10, ge=1, le=50)


class MatchResponse(BaseModel):
    match_id: str
    patient_token: str
    status: MatchStatus
    matches: list[Match] = []
    message: str | None = None


# ── Trial Search ────────────────────────────────────────────────────────

class TrialSearchRequest(BaseModel):
    condition: str | None = None
    intervention: str | None = None
    status: TrialStatus | None = TrialStatus.RECRUITING
    location_state: str | None = None
    phase: TrialPhase | None = None
    page_size: int = Field(20, ge=1, le=100)
    page_token: str | None = None


class TrialSearchResponse(BaseModel):
    trials: list[Trial]
    total_count: int | None = None
    next_page_token: str | None = None


# ── Consent ─────────────────────────────────────────────────────────────

class ConsentRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    consent_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_id: str
    purpose: ConsentPurpose
    status: ConsentStatus = ConsentStatus.GRANTED
    granted_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    granted_by: str | None = None
    notes: str | None = None


# ── IRB Submission ──────────────────────────────────────────────────────

class IRBSubmission(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    match_id: str
    patient_token: str
    nct_id: str
    submitted_by: str
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    decision: IRBDecision = IRBDecision.PENDING
    decision_at: datetime | None = None
    decision_by: str | None = None
    comments: str | None = None
    protocol_version: str | None = None


class IRBSubmissionRequest(BaseModel):
    match_id: str
    nct_id: str
    patient_token: str
    justification: str = Field(..., min_length=10)
    protocol_version: str | None = None


class IRBSubmissionResponse(BaseModel):
    submission_id: str
    status: IRBDecision
    message: str


# ── Audit ───────────────────────────────────────────────────────────────

class AuditEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    audit_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    user_id: str
    user_role: Role
    action: AuditAction
    resource_type: str = Field(..., description="E.g. Patient, Match, Trial, Consent")
    resource_id: str
    patient_id: str | None = Field(None, description="Patient whose PHI was accessed, if applicable")
    justification: str
    ip_address: str | None = None
    session_id: str | None = None
    details: dict[str, Any] | None = None


class AuditLogResponse(BaseModel):
    entries: list[AuditEntry]
    total_count: int
    page: int = 1
    page_size: int = 50


# ── Health ──────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str
    services: dict[str, str] = {}


# ── Auth ────────────────────────────────────────────────────────────────

class UserContext(BaseModel):
    user_id: str
    role: Role
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    ip_address: str | None = None
