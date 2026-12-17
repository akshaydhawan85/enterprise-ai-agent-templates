"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field

from .models import (
    AuditAction,
    ESGCategory,
    EmissionScope,
    FrameworkName,
    ReportStatus,
    TargetStatus,
    UserRole,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    user_id: uuid.UUID


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: UserRole = UserRole.ANALYST
    organization_id: Optional[uuid.UUID] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    organization_id: Optional[uuid.UUID]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Organization
# ---------------------------------------------------------------------------

class OrganizationCreate(BaseModel):
    name: str
    industry: Optional[str] = None
    sector: Optional[str] = None
    country: Optional[str] = None
    employee_count: Optional[int] = None
    revenue_usd: Optional[float] = None
    fiscal_year_end: str = "12-31"


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    industry: Optional[str]
    sector: Optional[str]
    country: Optional[str]
    employee_count: Optional[int]
    revenue_usd: Optional[float]
    fiscal_year_end: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# ESG Metrics
# ---------------------------------------------------------------------------

class MetricCreate(BaseModel):
    name: str
    description: Optional[str] = None
    category: ESGCategory
    subcategory: Optional[str] = None
    unit: str
    emission_scope: Optional[EmissionScope] = None
    framework_references: list[dict[str, Any]] = Field(default_factory=list)
    is_quantitative: bool = True


class MetricResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: Optional[str]
    category: ESGCategory
    subcategory: Optional[str]
    unit: str
    emission_scope: Optional[EmissionScope]
    framework_references: list[dict[str, Any]]
    is_quantitative: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DataPointCreate(BaseModel):
    metric_id: uuid.UUID
    value: float
    unit: str
    reporting_year: int
    reporting_period: str = "annual"
    source: Optional[str] = None
    verified: bool = False
    verifier: Optional[str] = None
    notes: Optional[str] = None
    metadata_: dict[str, Any] = Field(default_factory=dict, alias="metadata")


class DataPointResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    metric_id: uuid.UUID
    value: float
    unit: str
    reporting_year: int
    reporting_period: str
    source: Optional[str]
    verified: bool
    verifier: Optional[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class ReportCreate(BaseModel):
    title: str
    framework: FrameworkName
    reporting_year: int


class ReportUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[ReportStatus] = None
    content: Optional[dict[str, Any]] = None
    narrative_sections: Optional[dict[str, Any]] = None


class ReportResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    framework: FrameworkName
    reporting_year: int
    status: ReportStatus
    content: dict[str, Any]
    narrative_sections: dict[str, Any]
    gap_analysis: dict[str, Any]
    coverage_score: Optional[float]
    generated_by: Optional[uuid.UUID]
    approved_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ReportGenerateRequest(BaseModel):
    framework: FrameworkName
    reporting_year: int
    include_narratives: bool = True
    include_gap_analysis: bool = True
    sections: Optional[list[str]] = None


# ---------------------------------------------------------------------------
# Frameworks
# ---------------------------------------------------------------------------

class FrameworkMappingResponse(BaseModel):
    id: uuid.UUID
    framework: FrameworkName
    disclosure_id: str
    disclosure_name: str
    description: Optional[str]
    category: ESGCategory
    pillar: Optional[str]
    required: bool
    industry_specific: bool
    industries: list[str]

    model_config = {"from_attributes": True}


class GapAnalysisResponse(BaseModel):
    framework: FrameworkName
    total_disclosures: int
    covered_disclosures: int
    coverage_pct: float
    missing_disclosures: list[dict[str, Any]]
    partially_covered: list[dict[str, Any]]
    fully_covered: list[dict[str, Any]]
    priority_gaps: list[dict[str, Any]]


class FrameworkAlignmentResponse(BaseModel):
    framework: FrameworkName
    metrics_mapped: int
    disclosures_addressed: int
    coverage_pct: float
    mappings: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Targets
# ---------------------------------------------------------------------------

class TargetCreate(BaseModel):
    name: str
    category: ESGCategory
    metric_name: str
    base_year: int
    base_value: float
    target_year: int
    target_value: float
    current_value: Optional[float] = None
    unit: str
    target_type: str = "absolute"
    sbti_aligned: bool = False
    pathway: Optional[str] = None
    notes: Optional[str] = None


class TargetUpdate(BaseModel):
    current_value: Optional[float] = None
    status: Optional[TargetStatus] = None
    notes: Optional[str] = None


class TargetResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    category: ESGCategory
    metric_name: str
    base_year: int
    base_value: float
    target_year: int
    target_value: float
    current_value: Optional[float]
    unit: str
    target_type: str
    sbti_aligned: bool
    pathway: Optional[str]
    status: TargetStatus
    progress_pct: float
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TargetProgressResponse(BaseModel):
    target_id: uuid.UUID
    name: str
    progress_pct: float
    status: TargetStatus
    years_remaining: int
    required_annual_reduction: float
    actual_annual_reduction: float
    on_trajectory: bool
    carbon_budget_remaining: Optional[float]


# ---------------------------------------------------------------------------
# Materiality
# ---------------------------------------------------------------------------

class MaterialityTopicCreate(BaseModel):
    topic_name: str
    category: ESGCategory
    impact_score: float = Field(ge=0, le=10)
    financial_score: float = Field(ge=0, le=10)
    stakeholder_ratings: dict[str, float] = Field(default_factory=dict)
    risk_assessment: dict[str, Any] = Field(default_factory=dict)
    reporting_year: int


class MaterialityTopicResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    topic_name: str
    category: ESGCategory
    impact_score: float
    financial_score: float
    combined_score: float
    is_material: bool
    stakeholder_ratings: dict[str, float]
    risk_assessment: dict[str, Any]
    reporting_year: int
    created_at: datetime

    model_config = {"from_attributes": True}


class MaterialityAssessmentRequest(BaseModel):
    reporting_year: int
    topics: list[MaterialityTopicCreate]
    threshold: float = 5.0


class MaterialityAssessmentResponse(BaseModel):
    reporting_year: int
    total_topics: int
    material_topics: list[MaterialityTopicResponse]
    non_material_topics: list[MaterialityTopicResponse]
    threshold: float


# ---------------------------------------------------------------------------
# Emissions
# ---------------------------------------------------------------------------

class EmissionsCalculationRequest(BaseModel):
    reporting_year: int
    scope: EmissionScope
    activities: list[dict[str, Any]]


class EmissionsResult(BaseModel):
    scope: EmissionScope
    total_emissions_tco2e: float
    breakdown: list[dict[str, Any]]
    methodology: str
    reporting_year: int


# ---------------------------------------------------------------------------
# ESG Score
# ---------------------------------------------------------------------------

class ESGScoreResponse(BaseModel):
    overall_score: float
    letter_grade: str
    environmental_score: float
    social_score: float
    governance_score: float
    component_scores: dict[str, float]
    peer_percentile: Optional[float]
    reporting_year: int


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    action: AuditAction
    resource_type: str
    resource_id: Optional[uuid.UUID]
    details: dict[str, Any]
    ip_address: Optional[str]
    timestamp: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    context: dict[str, Any] = Field(default_factory=dict)


class AgentResponse(BaseModel):
    response: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    conversation_id: str
