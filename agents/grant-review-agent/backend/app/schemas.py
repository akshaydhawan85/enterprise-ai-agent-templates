"""Pydantic schemas for request/response serialization."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str

class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    organization: Optional[str] = None
    is_active: bool

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Grant Programs
# ---------------------------------------------------------------------------

class ProgramCreate(BaseModel):
    title: str = Field(..., max_length=500)
    nofo_number: str = Field(..., max_length=100)
    description: str
    funding_agency: str
    total_funding: float = Field(..., gt=0)
    min_award: float = Field(..., gt=0)
    max_award: float = Field(..., gt=0)
    cost_sharing_required: bool = False
    cost_sharing_ratio: Optional[float] = None
    eligible_entity_types: List[str] = []
    evaluation_criteria: Dict[str, Any] = {}
    program_specific_requirements: Dict[str, Any] = {}
    open_date: date
    close_date: date
    cfda_number: Optional[str] = None

    @field_validator("max_award")
    @classmethod
    def max_gte_min(cls, v: float, info) -> float:
        if "min_award" in info.data and v < info.data["min_award"]:
            raise ValueError("max_award must be >= min_award")
        return v

class ProgramUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    total_funding: Optional[float] = None
    evaluation_criteria: Optional[Dict[str, Any]] = None
    close_date: Optional[date] = None

class ProgramOut(BaseModel):
    id: uuid.UUID
    title: str
    nofo_number: str
    description: str
    funding_agency: str
    total_funding: float
    min_award: float
    max_award: float
    cost_sharing_required: bool
    cost_sharing_ratio: Optional[float]
    eligible_entity_types: Any
    evaluation_criteria: Any
    status: str
    open_date: date
    close_date: date
    cfda_number: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

class ApplicationCreate(BaseModel):
    program_id: uuid.UUID
    applicant_name: str
    applicant_uei: Optional[str] = None
    applicant_ein: Optional[str] = None
    entity_type: str
    sam_registered: bool = False
    sam_expiration: Optional[date] = None
    requested_amount: float = Field(..., gt=0)
    cost_share_amount: Optional[float] = None
    project_title: str
    project_abstract: str
    project_narrative: str
    logic_model: Optional[Dict[str, Any]] = None
    evaluation_plan: Optional[Dict[str, Any]] = None
    sustainability_plan: Optional[str] = None
    key_personnel: List[Dict[str, Any]] = []
    organizational_capacity: Optional[str] = None
    past_performance: Optional[Dict[str, Any]] = None
    certifications: Dict[str, Any] = {}

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    requested_amount: Optional[float] = None
    project_narrative: Optional[str] = None
    composite_score: Optional[float] = None
    rank: Optional[int] = None
    risk_level: Optional[str] = None

class ApplicationOut(BaseModel):
    id: uuid.UUID
    program_id: uuid.UUID
    application_number: str
    applicant_name: str
    applicant_uei: Optional[str]
    entity_type: str
    sam_registered: bool
    requested_amount: float
    cost_share_amount: Optional[float]
    project_title: str
    project_abstract: str
    status: str
    composite_score: Optional[float]
    rank: Optional[int]
    risk_level: Optional[str]
    submitted_at: datetime

    class Config:
        from_attributes = True

class ApplicationDetail(ApplicationOut):
    project_narrative: str
    logic_model: Optional[Any]
    evaluation_plan: Optional[Any]
    sustainability_plan: Optional[str]
    key_personnel: Any
    organizational_capacity: Optional[str]
    past_performance: Optional[Any]
    certifications: Any
    budget_items: List["BudgetItemOut"] = []
    eligibility_checks: List["EligibilityCheckOut"] = []

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

class BudgetItemCreate(BaseModel):
    category: str
    description: str
    federal_amount: float = Field(..., ge=0)
    non_federal_amount: float = Field(default=0.0, ge=0)
    unit_cost: Optional[float] = None
    quantity: Optional[float] = None
    indirect_cost_rate: Optional[float] = None
    justification: Optional[str] = None

class BudgetItemOut(BaseModel):
    id: uuid.UUID
    category: str
    description: str
    federal_amount: float
    non_federal_amount: float
    total_amount: float
    is_allowable: Optional[bool]
    allowability_notes: Optional[str]
    requires_prior_approval: bool

    class Config:
        from_attributes = True

class BudgetAnalysisResult(BaseModel):
    total_federal: float
    total_non_federal: float
    total_budget: float
    category_breakdown: Dict[str, float]
    unallowable_costs: List[Dict[str, Any]]
    prior_approval_needed: List[Dict[str, Any]]
    indirect_cost_analysis: Dict[str, Any]
    match_analysis: Optional[Dict[str, Any]]
    reasonableness_flags: List[Dict[str, Any]]
    overall_assessment: str


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

class ReviewCreate(BaseModel):
    application_id: uuid.UUID
    reviewer_id: uuid.UUID
    is_primary: bool = False

class ScoreSubmit(BaseModel):
    scores: List["CriterionScore"]
    overall_comments: str
    recommendation: str  # fund, do_not_fund, conditional
    strengths: str
    weaknesses: str

class CriterionScore(BaseModel):
    criterion: str
    raw_score: int = Field(..., ge=1, le=5)
    comments: Optional[str] = None

class ReviewOut(BaseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    reviewer_id: uuid.UUID
    is_primary: bool
    overall_score: Optional[float]
    recommendation: Optional[str]
    is_complete: bool
    submitted_at: Optional[datetime]
    scores: List["ReviewScoreOut"] = []

    class Config:
        from_attributes = True

class ReviewScoreOut(BaseModel):
    criterion: str
    weight: float
    raw_score: int
    weighted_score: float
    comments: Optional[str]

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Eligibility
# ---------------------------------------------------------------------------

class EligibilityCheckOut(BaseModel):
    id: uuid.UUID
    check_name: str
    check_category: str
    result: str
    details: str
    checked_at: datetime

    class Config:
        from_attributes = True

class EligibilityReport(BaseModel):
    application_id: uuid.UUID
    applicant_name: str
    overall_result: str  # pass, fail, warning
    checks: List[EligibilityCheckOut]
    summary: str


# ---------------------------------------------------------------------------
# Compliance
# ---------------------------------------------------------------------------

class ComplianceCheckOut(BaseModel):
    id: uuid.UUID
    area: str
    requirement: str
    status: str
    cfr_reference: Optional[str]
    details: str
    corrective_action: Optional[str]
    checked_at: datetime

    class Config:
        from_attributes = True

class ComplianceReport(BaseModel):
    application_id: uuid.UUID
    overall_status: str
    checks: List[ComplianceCheckOut]
    risk_level: str
    summary: str


# ---------------------------------------------------------------------------
# Conflict of Interest
# ---------------------------------------------------------------------------

class ConflictDeclare(BaseModel):
    application_id: uuid.UUID
    conflict_type: str
    description: str
    severity: str = Field(..., pattern="^(low|medium|high)$")

class ConflictOut(BaseModel):
    id: uuid.UUID
    reviewer_id: uuid.UUID
    application_id: uuid.UUID
    conflict_type: str
    description: str
    severity: str
    mitigation: str
    is_cleared: bool
    declared_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Narrative
# ---------------------------------------------------------------------------

class NarrativeAssessmentOut(BaseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    logic_model_score: Optional[float]
    logic_model_feedback: Optional[str]
    smart_objectives_score: Optional[float]
    smart_objectives_feedback: Optional[str]
    evaluation_plan_score: Optional[float]
    evaluation_plan_feedback: Optional[str]
    sustainability_score: Optional[float]
    sustainability_feedback: Optional[str]
    innovation_score: Optional[float]
    innovation_feedback: Optional[str]
    overall_narrative_score: Optional[float]
    overall_feedback: Optional[str]
    assessed_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------

class RankingEntry(BaseModel):
    application_id: uuid.UUID
    applicant_name: str
    project_title: str
    composite_score: float
    rank: int
    requested_amount: float
    cumulative_funding: float
    above_funding_line: bool

class RankingReport(BaseModel):
    program_id: uuid.UUID
    total_funding: float
    ranked_applications: List[RankingEntry]
    funding_line_rank: int
    funded_count: int
    unfunded_count: int


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    action: str
    resource_type: str
    resource_id: str
    details: Optional[Any]
    ip_address: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    message: str
    context: Optional[Dict[str, Any]] = None

class AgentResponse(BaseModel):
    response: str
    tool_calls: List[Dict[str, Any]] = []
    metadata: Dict[str, Any] = {}
