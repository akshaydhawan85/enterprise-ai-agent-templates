"""Pydantic request/response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


# --- Case Schemas ---

class CaseCreate(BaseModel):
    case_number: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=500)
    case_type: str
    plaintiff: str
    defendant: str
    court: Optional[str] = None
    judge: Optional[str] = None
    jurisdiction_state: Optional[str] = None
    jurisdiction_federal: bool = False
    jurisdiction_circuit: Optional[str] = None
    fact_summary: str = Field(..., min_length=10)
    claim_types: list[str] = Field(default_factory=list)
    key_issues: list[str] = Field(default_factory=list)
    claimed_damages: float = 0.0
    business_unit: Optional[str] = None
    outside_counsel: Optional[str] = None
    lead_attorney: Optional[str] = None
    filing_date: Optional[datetime] = None
    discovery_deadline: Optional[datetime] = None
    trial_date: Optional[datetime] = None
    notes: Optional[str] = None

    @field_validator("case_type")
    @classmethod
    def validate_case_type(cls, v: str) -> str:
        valid = {"employment", "patent", "securities", "product_liability", "contract",
                 "antitrust", "tort", "regulatory", "ip_other", "class_action"}
        if v not in valid:
            raise ValueError(f"Invalid case type: {v}. Must be one of {valid}")
        return v


class CaseUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    court: Optional[str] = None
    judge: Optional[str] = None
    fact_summary: Optional[str] = None
    claim_types: Optional[list[str]] = None
    key_issues: Optional[list[str]] = None
    claimed_damages: Optional[float] = None
    outside_counsel: Optional[str] = None
    lead_attorney: Optional[str] = None
    trial_date: Optional[datetime] = None
    notes: Optional[str] = None


class CaseResponse(BaseModel):
    id: uuid.UUID
    case_number: str
    title: str
    case_type: str
    status: str
    plaintiff: str
    defendant: str
    court: Optional[str]
    judge: Optional[str]
    jurisdiction_state: Optional[str]
    jurisdiction_federal: bool
    jurisdiction_circuit: Optional[str]
    fact_summary: str
    claim_types: list[str]
    key_issues: list[str]
    claimed_damages: float
    business_unit: Optional[str]
    outside_counsel: Optional[str]
    lead_attorney: Optional[str]
    filing_date: Optional[datetime]
    discovery_deadline: Optional[datetime]
    trial_date: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    closed_at: Optional[datetime]
    notes: Optional[str]

    model_config = {"from_attributes": True}


class CaseListResponse(BaseModel):
    cases: list[CaseResponse]
    total: int
    page: int
    page_size: int


# --- Risk Assessment Schemas ---

class RiskFactors(BaseModel):
    """Individual risk factor scores (1-10 scale)."""
    legal_theory_strength: float = Field(5.0, ge=1.0, le=10.0)
    factual_support: float = Field(5.0, ge=1.0, le=10.0)
    adverse_evidence: float = Field(5.0, ge=1.0, le=10.0)
    comparative_fault: float = Field(5.0, ge=1.0, le=10.0)
    damages_quantum: float = Field(5.0, ge=1.0, le=10.0)
    damages_certainty: float = Field(5.0, ge=1.0, le=10.0)
    punitive_risk: float = Field(5.0, ge=1.0, le=10.0)
    fee_shifting: float = Field(5.0, ge=1.0, le=10.0)
    jurisdiction_favorability: float = Field(5.0, ge=1.0, le=10.0)
    judge_history: float = Field(5.0, ge=1.0, le=10.0)
    litigation_stage: float = Field(5.0, ge=1.0, le=10.0)
    class_certification_risk: float = Field(5.0, ge=1.0, le=10.0)
    publicity_risk: float = Field(5.0, ge=1.0, le=10.0)
    regulatory_exposure: float = Field(5.0, ge=1.0, le=10.0)
    precedent_risk: float = Field(5.0, ge=1.0, le=10.0)
    business_impact: float = Field(5.0, ge=1.0, le=10.0)


class RiskAssessmentRequest(BaseModel):
    case_id: uuid.UUID
    factors: Optional[RiskFactors] = None
    use_ai: bool = True


class RiskAssessmentResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    overall_score: float
    risk_level: str
    factors: RiskFactors
    ai_reasoning: Optional[str]
    confidence: float
    recommendations: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Damages Schemas ---

class DamagesComponent(BaseModel):
    category: str
    description: str
    low: float
    mid: float
    high: float
    methodology: str


class DamagesRequest(BaseModel):
    case_id: uuid.UUID
    claim_types: list[str] = Field(default_factory=list)
    claimed_amount: float = 0.0
    jurisdiction_state: Optional[str] = None
    num_plaintiffs: int = 1
    use_ai: bool = True


class DamagesResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    compensatory_low: float
    compensatory_mid: float
    compensatory_high: float
    punitive_low: float
    punitive_mid: float
    punitive_high: float
    statutory_low: float
    statutory_mid: float
    statutory_high: float
    total_low: float
    total_mid: float
    total_high: float
    liability_probability: float
    expected_value: float
    components: list[DamagesComponent]
    methodology: Optional[str]
    assumptions: list[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Precedent Schemas ---

class PrecedentCreate(BaseModel):
    case_id: uuid.UUID
    precedent_name: str
    citation: Optional[str] = None
    court: Optional[str] = None
    year: Optional[int] = None
    jurisdiction: Optional[str] = None
    outcome: str
    damages_awarded: Optional[float] = None
    key_holding: Optional[str] = None
    similarity_score: float = 0.0
    matching_factors: list[str] = Field(default_factory=list)
    distinguishing_factors: list[str] = Field(default_factory=list)
    relevance_notes: Optional[str] = None


class PrecedentResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    precedent_name: str
    citation: Optional[str]
    court: Optional[str]
    year: Optional[int]
    jurisdiction: Optional[str]
    outcome: str
    damages_awarded: Optional[float]
    key_holding: Optional[str]
    similarity_score: float
    matching_factors: list[str]
    distinguishing_factors: list[str]
    relevance_notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class PrecedentSearchRequest(BaseModel):
    case_id: uuid.UUID
    claim_types: list[str] = Field(default_factory=list)
    jurisdiction: Optional[str] = None
    max_results: int = 10


class PrecedentSearchResponse(BaseModel):
    precedents: list[PrecedentResponse]
    outcome_statistics: dict[str, Any]
    trend_analysis: dict[str, Any]


# --- Settlement Schemas ---

class SettlementRequest(BaseModel):
    case_id: uuid.UUID
    estimated_defense_cost: float = 500000.0
    estimated_plaintiff_cost: float = 300000.0
    time_to_trial_months: int = 24
    discount_rate: float = 0.05
    use_ai: bool = True


class SettlementResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    defendant_batna: float
    plaintiff_batna: float
    zopa_low: float
    zopa_high: float
    zopa_exists: bool
    nash_point: float
    recommended_range_low: float
    recommended_range_high: float
    estimated_defense_cost: float
    estimated_plaintiff_cost: float
    time_to_trial_months: int
    decision_tree: dict[str, Any]
    scenarios: list[dict[str, Any]]
    recommendation: Optional[str]
    confidence: float
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Reserve Schemas ---

class ReserveRequest(BaseModel):
    case_id: uuid.UUID
    quarter: str = Field(..., pattern=r"^\d{4}Q[1-4]$")
    accounting_standard: str = "ASC 450"
    probability_of_loss: Optional[float] = None


class ReserveResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    reserve_status: str
    reserve_low: float
    reserve_mid: float
    reserve_high: float
    accrued_amount: float
    damages_component: float
    defense_cost_component: float
    interest_component: float
    accounting_standard: str
    probability_of_loss: float
    disclosure_required: bool
    disclosure_text: Optional[str]
    quarter: str
    prior_reserve: float
    change_amount: float
    change_reason: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Portfolio Schemas ---

class PortfolioSummary(BaseModel):
    total_cases: int
    active_cases: int
    total_claimed_damages: float
    total_expected_exposure: float
    total_reserves: float
    reserve_adequacy_ratio: float
    by_type: dict[str, int]
    by_status: dict[str, int]
    by_risk_level: dict[str, int]
    by_jurisdiction: dict[str, int]
    top_exposures: list[dict[str, Any]]
    trends: dict[str, Any]


class PortfolioConcentration(BaseModel):
    dimension: str
    categories: list[dict[str, Any]]
    herfindahl_index: float
    top_concentration_pct: float


# --- Scenario Modeling ---

class ScenarioRequest(BaseModel):
    case_id: uuid.UUID
    num_simulations: int = Field(10000, ge=100, le=100000)
    liability_probability: float = Field(0.5, ge=0.0, le=1.0)
    damages_mean: float = Field(1000000.0, gt=0)
    damages_std: float = Field(500000.0, gt=0)
    duration_mean_months: int = Field(24, ge=1)
    include_settlement: bool = True
    seed: Optional[int] = None


class ScenarioResult(BaseModel):
    expected_value: float
    median: float
    percentile_5: float
    percentile_25: float
    percentile_75: float
    percentile_95: float
    var_95: float
    cvar_95: float
    probability_of_loss: float
    histogram_bins: list[float]
    histogram_counts: list[int]
    tornado_factors: list[dict[str, Any]]
    scenario_comparison: list[dict[str, Any]]


# --- Auth ---

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


class UserInfo(BaseModel):
    user_id: str
    username: str
    role: str
    permissions: list[str]


# --- Audit ---

class AuditEntryResponse(BaseModel):
    id: uuid.UUID
    case_id: Optional[uuid.UUID]
    user_id: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: dict[str, Any]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditListResponse(BaseModel):
    entries: list[AuditEntryResponse]
    total: int
    page: int
    page_size: int


# --- Agent ---

class AgentRequest(BaseModel):
    case_id: Optional[uuid.UUID] = None
    case_facts: str = Field(..., min_length=10)
    claim_types: list[str] = Field(default_factory=list)
    jurisdiction: Optional[str] = None
    question: Optional[str] = None


class AgentResponse(BaseModel):
    risk_assessment: Optional[RiskAssessmentResponse] = None
    damages_estimate: Optional[DamagesResponse] = None
    settlement_advice: Optional[SettlementResponse] = None
    precedents: list[PrecedentResponse] = Field(default_factory=list)
    summary: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    reasoning: str
