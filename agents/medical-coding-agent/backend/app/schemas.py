"""Pydantic request / response schemas for the Medical Coding API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    role: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool


# ---------------------------------------------------------------------------
# Encounter
# ---------------------------------------------------------------------------

class EncounterCreate(BaseModel):
    patient_mrn: str = Field(..., min_length=1, max_length=50)
    patient_name: str = Field(..., min_length=1, max_length=255)
    encounter_number: str = Field(..., min_length=1, max_length=50)
    encounter_type: str = Field(..., description="inpatient|outpatient|emergency|observation|ambulatory_surgery")
    service_date: datetime
    discharge_date: Optional[datetime] = None
    attending_physician: str = Field(..., min_length=1, max_length=255)
    facility_npi: str = Field(..., min_length=10, max_length=10)
    clinical_text: str = Field(..., min_length=10)
    document_type: str = "progress_note"


class EncounterUpdate(BaseModel):
    clinical_text: Optional[str] = None
    status: Optional[str] = None
    assigned_coder_id: Optional[uuid.UUID] = None


class EncounterOut(BaseModel):
    id: uuid.UUID
    patient_mrn: str
    patient_name: str
    encounter_number: str
    encounter_type: str
    service_date: datetime
    discharge_date: Optional[datetime]
    attending_physician: str
    facility_npi: str
    clinical_text: str
    document_type: str
    status: str
    assigned_coder_id: Optional[uuid.UUID]
    ai_confidence: Optional[float]
    drg_code: Optional[str]
    drg_weight: Optional[float]
    drg_description: Optional[str]
    estimated_reimbursement: Optional[float]
    codes: list[AssignedCodeOut] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EncounterListOut(BaseModel):
    id: uuid.UUID
    patient_mrn: str
    patient_name: str
    encounter_number: str
    encounter_type: str
    service_date: datetime
    status: str
    ai_confidence: Optional[float]
    drg_code: Optional[str]
    code_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Assigned Codes
# ---------------------------------------------------------------------------

class AssignedCodeCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=20)
    code_type: str
    role: str
    description: str
    sequence_number: int = 1
    modifiers: Optional[list[str]] = None
    units: int = 1
    confidence: float = 0.0
    poa_indicator: Optional[str] = None
    supporting_text: Optional[str] = None


class AssignedCodeOut(BaseModel):
    id: uuid.UUID
    code: str
    code_type: str
    role: str
    description: str
    sequence_number: int
    modifiers: Optional[list]
    units: int
    confidence: float
    ai_suggested: bool
    human_verified: bool
    poa_indicator: Optional[str]
    supporting_text: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Coding Request / Response
# ---------------------------------------------------------------------------

class CodingRequest(BaseModel):
    encounter_id: uuid.UUID
    force_recode: bool = False


class DiagnosisResult(BaseModel):
    code: str
    description: str
    confidence: float
    role: str
    poa_indicator: Optional[str] = None
    supporting_text: Optional[str] = None
    specificity_notes: Optional[str] = None


class ProcedureResult(BaseModel):
    code: str
    description: str
    code_type: str  # CPT or HCPCS
    confidence: float
    modifiers: list[str] = []
    units: int = 1
    supporting_text: Optional[str] = None


class DRGResult(BaseModel):
    drg_code: str
    description: str
    mdc: str
    relative_weight: float
    geometric_mean_los: float
    arithmetic_mean_los: float
    is_surgical: bool
    cc_mcc_tier: str


class ComplianceIssue(BaseModel):
    check_type: str
    code1: str
    code2: Optional[str] = None
    result: str
    description: str
    modifier_override: Optional[str] = None


class CDIQueryOut(BaseModel):
    id: uuid.UUID
    query_type: str
    query_text: str
    clinical_indicator: str
    priority: str
    status: str
    impact_description: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ReimbursementEstimate(BaseModel):
    total_rvu: float
    work_rvu: float
    pe_rvu: float
    mp_rvu: float
    conversion_factor: float
    estimated_payment: float
    drg_payment: Optional[float] = None
    adjustments: list[str] = []


class CodingResponse(BaseModel):
    encounter_id: uuid.UUID
    diagnoses: list[DiagnosisResult]
    procedures: list[ProcedureResult]
    drg: Optional[DRGResult] = None
    compliance_issues: list[ComplianceIssue] = []
    cdi_queries: list[CDIQueryOut] = []
    reimbursement: Optional[ReimbursementEstimate] = None
    overall_confidence: float
    processing_time_ms: int


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------

class ReviewCreate(BaseModel):
    encounter_id: uuid.UUID
    decision: str = Field(..., description="approved|modified|rejected|escalated")
    comments: Optional[str] = None
    modified_codes: Optional[list[AssignedCodeCreate]] = None


class ReviewOut(BaseModel):
    id: uuid.UUID
    encounter_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision: str
    comments: Optional[str]
    original_codes: Optional[dict]
    modified_codes: Optional[dict]
    review_time_seconds: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

class CodingAccuracyStats(BaseModel):
    total_encounters: int
    auto_coded: int
    human_reviewed: int
    accuracy_rate: float
    modification_rate: float
    rejection_rate: float
    avg_confidence: float
    avg_review_time_seconds: float


class ProductivityStats(BaseModel):
    period: str
    encounters_coded: int
    avg_codes_per_encounter: float
    avg_processing_time_ms: float
    coder_productivity: dict[str, int]


class DenialStats(BaseModel):
    total_denials: int
    denial_rate: float
    top_denial_reasons: list[dict]
    denials_by_code_type: dict[str, int]


class AnalyticsResponse(BaseModel):
    accuracy: CodingAccuracyStats
    productivity: ProductivityStats
    denials: DenialStats
    period_start: datetime
    period_end: datetime


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditEntryOut(BaseModel):
    id: uuid.UUID
    encounter_id: Optional[uuid.UUID]
    user_id: Optional[uuid.UUID]
    action: str
    details: Optional[dict]
    previous_hash: Optional[str]
    entry_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditReportRequest(BaseModel):
    start_date: datetime
    end_date: datetime
    encounter_id: Optional[uuid.UUID] = None
    action_filter: Optional[list[str]] = None


class AuditReportResponse(BaseModel):
    entries: list[AuditEntryOut]
    total_count: int
    chain_valid: bool
    period_start: datetime
    period_end: datetime
