"""Pydantic request / response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import (
    ClauseCategory,
    ContractStatus,
    ContractType,
    DeadlineType,
    ObligationType,
    PlaybookAction,
    RiskLevel,
    UserRole,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    expires_in: int


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=256)
    role: UserRole = UserRole.BUSINESS_USER


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Contract
# ---------------------------------------------------------------------------

class ContractUpload(BaseModel):
    contract_type: ContractType = ContractType.OTHER
    company_position: str = "buyer"
    counterparty: Optional[str] = None


class ContractResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    filename: str
    contract_type: ContractType
    status: ContractStatus
    company_position: str
    counterparty: Optional[str]
    aggregate_risk: Optional[float]
    aggregate_risk_level: Optional[RiskLevel]
    page_count: Optional[int]
    created_at: datetime
    updated_at: datetime


class ContractDetailResponse(ContractResponse):
    original_text: str
    metadata_json: Optional[dict]
    clauses: list["ClauseResponse"] = []
    risks: list["RiskResponse"] = []
    obligations: list["ObligationResponse"] = []
    redlines: list["RedlineResponse"] = []


class ContractListResponse(BaseModel):
    items: list[ContractResponse]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Clause
# ---------------------------------------------------------------------------

class ClauseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    clause_type: str
    category: ClauseCategory
    title: str
    text: str
    section_number: Optional[str]
    start_offset: int
    end_offset: int
    parent_clause_id: Optional[uuid.UUID]
    confidence: float
    created_at: datetime


# ---------------------------------------------------------------------------
# Risk
# ---------------------------------------------------------------------------

class RiskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    clause_id: Optional[uuid.UUID]
    risk_level: RiskLevel
    score: float
    factor: str
    description: str
    recommendation: Optional[str]
    playbook_action: Optional[PlaybookAction]
    created_at: datetime


class RiskSummary(BaseModel):
    overall_score: float
    overall_level: RiskLevel
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    acceptable_count: int
    top_risks: list[RiskResponse]
    section_breakdown: dict[str, float]


# ---------------------------------------------------------------------------
# Obligation
# ---------------------------------------------------------------------------

class ObligationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    obligation_type: ObligationType
    description: str
    responsible_party: str
    deadline_type: DeadlineType
    deadline_date: Optional[datetime]
    deadline_description: Optional[str]
    recurrence_rule: Optional[str]
    advance_notice_days: Optional[int]
    amount: Optional[float]
    currency: Optional[str]
    sla_threshold: Optional[str]
    sla_remedy: Optional[str]
    is_completed: bool
    created_at: datetime


class ObligationCalendar(BaseModel):
    upcoming: list[ObligationResponse]
    overdue: list[ObligationResponse]
    completed: list[ObligationResponse]
    renewal_dates: list[ObligationResponse]
    notice_deadlines: list[ObligationResponse]


# ---------------------------------------------------------------------------
# Redline
# ---------------------------------------------------------------------------

class RedlineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    clause_id: uuid.UUID
    original_text: str
    suggested_text: str
    option_level: str
    rationale: str
    talking_points: Optional[list]
    insertions: Optional[list]
    deletions: Optional[list]
    is_accepted: Optional[bool]
    created_at: datetime


class RedlineAccept(BaseModel):
    redline_id: uuid.UUID
    is_accepted: bool


# ---------------------------------------------------------------------------
# Playbook
# ---------------------------------------------------------------------------

class PlaybookRuleCreate(BaseModel):
    clause_type: str
    contract_type: Optional[ContractType] = None
    category: ClauseCategory
    preferred_position: str
    fallback_position: Optional[str] = None
    reject_position: Optional[str] = None
    acceptable_range_min: Optional[float] = None
    acceptable_range_max: Optional[float] = None
    priority: int = 50
    template_language: Optional[str] = None
    fallback_language: Optional[str] = None


class PlaybookRuleUpdate(BaseModel):
    preferred_position: Optional[str] = None
    fallback_position: Optional[str] = None
    reject_position: Optional[str] = None
    acceptable_range_min: Optional[float] = None
    acceptable_range_max: Optional[float] = None
    priority: Optional[int] = None
    template_language: Optional[str] = None
    fallback_language: Optional[str] = None
    is_active: Optional[bool] = None


class PlaybookRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    clause_type: str
    contract_type: Optional[ContractType]
    category: ClauseCategory
    preferred_position: str
    fallback_position: Optional[str]
    reject_position: Optional[str]
    acceptable_range_min: Optional[float]
    acceptable_range_max: Optional[float]
    priority: int
    template_language: Optional[str]
    fallback_language: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Analysis / Review
# ---------------------------------------------------------------------------

class AnalysisRequest(BaseModel):
    contract_id: uuid.UUID
    run_clause_extraction: bool = True
    run_risk_analysis: bool = True
    run_obligation_tracking: bool = True
    run_playbook_check: bool = True
    run_market_comparison: bool = True
    run_missing_clause_detection: bool = True
    run_redline_generation: bool = True


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    contract_id: uuid.UUID
    reviewer_id: uuid.UUID
    status: str
    summary: Optional[str]
    overall_risk_level: Optional[RiskLevel]
    overall_risk_score: Optional[float]
    clause_count: int
    risk_count: int
    obligation_count: int
    redline_count: int
    missing_clauses: Optional[list]
    started_at: datetime
    completed_at: Optional[datetime]


class ComparisonResult(BaseModel):
    clause_type: str
    contract_value: str
    market_standard: str
    deviation_pct: float
    assessment: str
    details: Optional[dict] = None


class ComparisonReport(BaseModel):
    contract_id: uuid.UUID
    comparisons: list[ComparisonResult]
    overall_deviation: float
    favorable_count: int
    unfavorable_count: int
    neutral_count: int


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    contract_id: Optional[uuid.UUID]
    user_id: Optional[uuid.UUID]
    action: str
    entity_type: str
    entity_id: str
    details: Optional[dict]
    previous_hash: Optional[str]
    entry_hash: str
    created_at: datetime


class AuditLogResponse(BaseModel):
    entries: list[AuditEntryResponse]
    total: int
    chain_valid: bool


# ---------------------------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------------------------

class ExecutiveSummary(BaseModel):
    contract_id: uuid.UUID
    contract_type: ContractType
    counterparty: Optional[str]
    key_terms: dict[str, Any]
    overall_risk: RiskLevel
    critical_issues: list[str]
    recommended_actions: list[str]
    missing_clauses: list[str]
    negotiation_priorities: list[str]
