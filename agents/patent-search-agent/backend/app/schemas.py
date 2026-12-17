"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field

from .models import (
    AnalysisType,
    ClaimType,
    InfringementRisk,
    SearchStatus,
    SearchStrategy,
    TransitionalPhrase,
    UserRole,
)

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str
    role: UserRole = UserRole.analyst
    organization: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    organization: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------------------
# Patent Search
# ---------------------------------------------------------------------------

class SearchCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    invention_description: str = Field(..., min_length=10)
    keywords: Optional[List[str]] = None
    cpc_codes: Optional[List[str]] = None
    ipc_codes: Optional[List[str]] = None
    strategy: SearchStrategy = SearchStrategy.combined
    databases: Optional[List[str]] = Field(None, description="USPTO, EPO, WIPO, GooglePatents")
    max_results: int = Field(50, ge=1, le=500)
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    jurisdictions: Optional[List[str]] = None


class SearchOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    invention_description: str
    keywords: Optional[List[str]] = None
    cpc_codes: Optional[List[str]] = None
    strategy: SearchStrategy
    status: SearchStatus
    databases_searched: Optional[List[str]] = None
    result_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class SearchListOut(BaseModel):
    searches: List[SearchOut]
    total: int


# ---------------------------------------------------------------------------
# Patent Result
# ---------------------------------------------------------------------------

class PatentResultOut(BaseModel):
    id: uuid.UUID
    patent_number: str
    title: str
    abstract: Optional[str] = None
    applicant: Optional[str] = None
    assignee: Optional[str] = None
    inventors: Optional[List[str]] = None
    filing_date: Optional[datetime] = None
    publication_date: Optional[datetime] = None
    grant_date: Optional[datetime] = None
    priority_date: Optional[datetime] = None
    cpc_codes: Optional[List[str]] = None
    jurisdiction: Optional[str] = None
    source_database: Optional[str] = None
    family_id: Optional[str] = None
    relevance_score: float
    keyword_score: float
    semantic_score: float
    classification_score: float
    citation_score: float
    full_text_url: Optional[str] = None
    is_expired: bool
    created_at: datetime

    class Config:
        from_attributes = True


class SearchDetailOut(SearchOut):
    results: List[PatentResultOut] = []


# ---------------------------------------------------------------------------
# Claims
# ---------------------------------------------------------------------------

class ClaimOut(BaseModel):
    id: uuid.UUID
    claim_number: int
    claim_type: ClaimType
    parent_claim_id: Optional[uuid.UUID] = None
    full_text: str
    preamble: Optional[str] = None
    transitional_phrase: Optional[TransitionalPhrase] = None
    body_text: Optional[str] = None
    limitations: Optional[List[Dict[str, Any]]] = None
    is_method_claim: bool
    is_means_plus_function: bool
    scope_breadth: Optional[float] = None

    class Config:
        from_attributes = True


class ClaimParseRequest(BaseModel):
    patent_result_id: uuid.UUID
    claims_text: str


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

class AnalysisCreate(BaseModel):
    analysis_type: AnalysisType
    title: str = Field(..., min_length=1, max_length=512)
    search_id: Optional[uuid.UUID] = None
    invention_description: Optional[str] = None
    product_description: Optional[str] = None
    target_patent_numbers: Optional[List[str]] = None


class AnalysisOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    analysis_type: AnalysisType
    title: str
    status: SearchStatus
    search_id: Optional[uuid.UUID] = None

    # 101
    eligibility_step1_result: Optional[str] = None
    eligibility_step2a_result: Optional[str] = None
    eligibility_step2b_result: Optional[str] = None
    eligibility_conclusion: Optional[str] = None

    # 102
    novelty_element_mapping: Optional[Dict[str, Any]] = None
    novelty_missing_elements: Optional[List[Dict[str, Any]]] = None
    novelty_conclusion: Optional[str] = None

    # 103
    obviousness_prior_art_scope: Optional[str] = None
    obviousness_differences: Optional[List[Dict[str, Any]]] = None
    obviousness_skill_level: Optional[str] = None
    obviousness_secondary_considerations: Optional[Dict[str, Any]] = None
    obviousness_motivation_to_combine: Optional[str] = None
    obviousness_conclusion: Optional[str] = None

    # FTO
    fto_claim_charts: Optional[List[Dict[str, Any]]] = None
    fto_risk_matrix: Optional[Dict[str, Any]] = None
    fto_overall_risk: Optional[InfringementRisk] = None
    fto_design_around_suggestions: Optional[List[Dict[str, Any]]] = None

    # General
    overall_conclusion: Optional[str] = None
    recommendations: Optional[List[Dict[str, Any]]] = None
    confidence_score: Optional[float] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AnalysisListOut(BaseModel):
    analyses: List[AnalysisOut]
    total: int


# ---------------------------------------------------------------------------
# Landscape
# ---------------------------------------------------------------------------

class LandscapeCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    technology_area: str = Field(..., min_length=1)
    cpc_codes: Optional[List[str]] = None
    keywords: Optional[List[str]] = None


class LandscapeOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    technology_area: str
    cpc_codes: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    status: SearchStatus
    total_patents_analyzed: int
    filing_trends: Optional[Dict[str, Any]] = None
    top_assignees: Optional[List[Dict[str, Any]]] = None
    geographic_distribution: Optional[Dict[str, Any]] = None
    cpc_distribution: Optional[Dict[str, Any]] = None
    white_spaces: Optional[List[Dict[str, Any]]] = None
    citation_clusters: Optional[List[Dict[str, Any]]] = None
    key_patents: Optional[List[Dict[str, Any]]] = None
    technology_evolution: Optional[Dict[str, Any]] = None
    competitive_positioning: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class LandscapeListOut(BaseModel):
    landscapes: List[LandscapeOut]
    total: int


# ---------------------------------------------------------------------------
# Monitoring
# ---------------------------------------------------------------------------

class MonitorCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    monitor_type: str = Field(..., pattern="^(competitor|technology|keyword)$")
    query_params: Dict[str, Any]
    cpc_codes: Optional[List[str]] = None
    assignees: Optional[List[str]] = None
    check_interval_hours: int = Field(24, ge=1, le=720)


class MonitorOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    is_active: bool
    monitor_type: str
    query_params: Dict[str, Any]
    cpc_codes: Optional[List[str]] = None
    assignees: Optional[List[str]] = None
    check_interval_hours: int
    last_checked_at: Optional[datetime] = None
    total_alerts: int
    created_at: datetime

    class Config:
        from_attributes = True


class AlertOut(BaseModel):
    id: uuid.UUID
    monitor_id: uuid.UUID
    patent_number: str
    patent_title: str
    assignee: Optional[str] = None
    filing_date: Optional[datetime] = None
    relevance_score: float
    summary: Optional[str] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class MonitorDetailOut(MonitorOut):
    alerts: List[AlertOut] = []


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    detail: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuditListOut(BaseModel):
    entries: List[AuditLogOut]
    total: int


# ---------------------------------------------------------------------------
# Similarity
# ---------------------------------------------------------------------------

class SimilarityRequest(BaseModel):
    source_text: str = Field(..., min_length=10)
    target_texts: List[str]
    weights: Optional[Dict[str, float]] = None  # semantic, structural, classification, citation


class SimilarityResult(BaseModel):
    target_index: int
    semantic_score: float
    structural_score: float
    classification_score: float
    citation_score: float
    hybrid_score: float


class SimilarityResponse(BaseModel):
    results: List[SimilarityResult]


# ---------------------------------------------------------------------------
# Agent chat
# ---------------------------------------------------------------------------

class AgentMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class AgentChatRequest(BaseModel):
    resource_type: str  # search, analysis, landscape
    resource_id: uuid.UUID
    message: str


class AgentChatResponse(BaseModel):
    reply: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    updated: bool = False
