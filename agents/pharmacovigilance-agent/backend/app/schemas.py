"""Pydantic request/response schemas for the pharmacovigilance API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Auth ───────────────────────────────────────────────────────────────────


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: str = "safety_officer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


# ── Patient ────────────────────────────────────────────────────────────────


class PatientSchema(BaseModel):
    initials: Optional[str] = None
    age: Optional[int] = Field(None, ge=0, le=150)
    age_unit: str = "years"
    sex: Optional[str] = None
    weight: Optional[float] = Field(None, ge=0)
    weight_unit: str = "kg"
    height: Optional[float] = Field(None, ge=0)
    height_unit: str = "cm"
    medical_history: list[str] = []
    allergies: list[str] = []
    concomitant_medications: list[dict[str, Any]] = []
    lab_results: list[dict[str, Any]] = []


# ── Drug ───────────────────────────────────────────────────────────────────


class DrugSchema(BaseModel):
    drug_name: str
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    manufacturer: Optional[str] = None
    indication: Optional[str] = None
    dose: Optional[str] = None
    dose_unit: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    action_taken: str = "unknown"
    lot_number: Optional[str] = None
    is_suspect: bool = True
    dechallenge_result: Optional[str] = None
    rechallenge_result: Optional[str] = None


# ── Adverse Event ──────────────────────────────────────────────────────────


class AdverseEventSchema(BaseModel):
    description: str
    meddra_pt: Optional[str] = None
    meddra_pt_code: Optional[str] = None
    meddra_llt: Optional[str] = None
    meddra_llt_code: Optional[str] = None
    meddra_hlt: Optional[str] = None
    meddra_hlgt: Optional[str] = None
    meddra_soc: Optional[str] = None
    onset_date: Optional[datetime] = None
    resolution_date: Optional[datetime] = None
    duration_days: Optional[int] = None
    outcome: str = "unknown"
    seriousness: str = "non_serious"
    is_serious: bool = False
    is_expected: Optional[bool] = None
    severity_grade: Optional[int] = Field(None, ge=1, le=5)
    treatment: Optional[str] = None


class AdverseEventResponse(AdverseEventSchema):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


# ── Case ───────────────────────────────────────────────────────────────────


class CaseCreate(BaseModel):
    report_type: str = "spontaneous"
    narrative: Optional[str] = None
    reporter_qualification: Optional[str] = None
    reporter_name: Optional[str] = None
    reporter_email: Optional[str] = None
    reporter_country: Optional[str] = None
    patient: Optional[PatientSchema] = None
    drugs: list[DrugSchema] = []
    events: list[AdverseEventSchema] = []


class CaseUpdate(BaseModel):
    status: Optional[str] = None
    narrative: Optional[str] = None
    is_serious: Optional[bool] = None
    seriousness_criteria: Optional[list[str]] = None
    listedness: Optional[str] = None
    expectedness: Optional[str] = None


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_number: str
    status: str
    report_type: str
    version: int
    is_serious: bool
    seriousness_criteria: list[str]
    listedness: str
    expectedness: str
    narrative: Optional[str]
    reporter_qualification: Optional[str]
    reporter_name: Optional[str]
    reporter_country: Optional[str]
    receipt_date: datetime
    submission_deadline: Optional[datetime]
    quality_score: Optional[float]
    completeness_score: Optional[float]
    created_at: datetime
    updated_at: datetime


class CaseListResponse(BaseModel):
    cases: list[CaseResponse]
    total: int
    page: int
    page_size: int


class CaseDetailResponse(CaseResponse):
    patient: Optional[PatientSchema] = None
    drugs: list[DrugSchema] = []
    events: list[AdverseEventSchema] = []


# ── Causality Assessment ───────────────────────────────────────────────────


class NaranjoAnswers(BaseModel):
    previous_reports: Optional[int] = Field(None, ge=-1, le=1)
    ae_after_drug: Optional[int] = Field(None, ge=-1, le=2)
    improved_on_withdrawal: Optional[int] = Field(None, ge=-1, le=1)
    reappeared_on_rechallenge: Optional[int] = Field(None, ge=-1, le=2)
    alternative_causes: Optional[int] = Field(None, ge=-1, le=2)
    placebo_reaction: Optional[int] = Field(None, ge=-1, le=1)
    toxic_concentration: Optional[int] = Field(None, ge=-1, le=1)
    dose_response: Optional[int] = Field(None, ge=-1, le=1)
    previous_similar_reaction: Optional[int] = Field(None, ge=-1, le=1)
    objective_evidence: Optional[int] = Field(None, ge=-1, le=1)


class CausalityRequest(BaseModel):
    case_id: uuid.UUID
    drug_id: uuid.UUID
    event_id: uuid.UUID
    naranjo_answers: Optional[NaranjoAnswers] = None
    notes: Optional[str] = None


class CausalityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    drug_id: uuid.UUID
    event_id: uuid.UUID
    who_umc_category: Optional[str]
    who_umc_rationale: Optional[str]
    naranjo_score: Optional[int]
    naranjo_category: Optional[str]
    naranjo_answers: dict[str, Any]
    combined_assessment: Optional[str]
    confidence_score: Optional[float]
    assessed_at: datetime
    notes: Optional[str]


# ── Signal Detection ──────────────────────────────────────────────────────


class SignalDetectionRequest(BaseModel):
    drug_name: str
    event_pt: Optional[str] = None
    min_case_count: int = 3


class SignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    signal_number: str
    drug_name: str
    event_pt: str
    event_soc: Optional[str]
    status: str
    detection_date: datetime
    case_count: int
    prr: Optional[float]
    prr_chi_squared: Optional[float]
    ror: Optional[float]
    ror_ci_lower: Optional[float]
    ror_ci_upper: Optional[float]
    ic: Optional[float]
    ic025: Optional[float]
    ebgm: Optional[float]
    eb05: Optional[float]
    is_signal: bool
    priority_score: Optional[float]


class SignalListResponse(BaseModel):
    signals: list[SignalResponse]
    total: int


# ── Regulatory Reports ───────────────────────────────────────────────────


class ReportGenerateRequest(BaseModel):
    case_id: uuid.UUID
    format: str = "e2b_r3"
    authority: str = "fda"


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_number: str
    case_id: uuid.UUID
    format: str
    authority: str
    status: str
    is_expedited: bool
    submission_deadline: Optional[datetime]
    submitted_at: Optional[datetime]
    acknowledged_at: Optional[datetime]
    version: int
    created_at: datetime


class ReportListResponse(BaseModel):
    reports: list[ReportResponse]
    total: int


# ── Analytics ─────────────────────────────────────────────────────────────


class AnalyticsSummary(BaseModel):
    total_cases: int
    serious_cases: int
    non_serious_cases: int
    open_cases: int
    submitted_cases: int
    overdue_cases: int
    cases_by_status: dict[str, int]
    cases_by_seriousness: dict[str, int]
    top_drugs: list[dict[str, Any]]
    top_events: list[dict[str, Any]]
    monthly_trend: list[dict[str, Any]]
    active_signals: int
    pending_reports: int


class DisproportionalityResult(BaseModel):
    drug_name: str
    event_pt: str
    case_count: int
    prr: float
    prr_ci_lower: float
    prr_ci_upper: float
    ror: float
    ror_ci_lower: float
    ror_ci_upper: float
    ic: float
    ic025: float
    ebgm: float
    eb05: float
    is_signal: bool


# ── Literature ────────────────────────────────────────────────────────────


class LiteratureSearchRequest(BaseModel):
    drug_name: str
    event_term: str
    max_results: int = 50


class LiteratureHitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pmid: Optional[str]
    doi: Optional[str]
    title: str
    authors: list[str]
    journal: Optional[str]
    publication_date: Optional[datetime]
    study_type: Optional[str]
    relevance_score: float
    classification: str
    evidence_grade: Optional[str]


# ── Audit ─────────────────────────────────────────────────────────────────


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timestamp: datetime
    username: Optional[str]
    action: str
    entity_type: str
    entity_id: Optional[str]
    old_values: Optional[dict[str, Any]]
    new_values: Optional[dict[str, Any]]
    reason: Optional[str]
    record_hash: str


class AuditLogListResponse(BaseModel):
    entries: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


# ── Agent ─────────────────────────────────────────────────────────────────


class AgentProcessRequest(BaseModel):
    case_narrative: str
    drugs: list[DrugSchema] = []
    reporter_info: Optional[dict[str, Any]] = None
    auto_submit: bool = False


class AgentProcessResponse(BaseModel):
    case_id: uuid.UUID
    case_number: str
    extracted_events: list[dict[str, Any]]
    causality_assessments: list[dict[str, Any]]
    seriousness: str
    expectedness: str
    reportability: dict[str, Any]
    narrative: str
    signals_detected: list[dict[str, Any]]
    literature_evidence: list[dict[str, Any]]
    recommended_actions: list[str]
    processing_time_ms: int
