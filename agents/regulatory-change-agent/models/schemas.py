"""Pydantic request/response schemas for the Regulatory Change Impact Agent API."""

from __future__ import annotations

import enum
from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Jurisdiction(str, enum.Enum):
    US = "US"
    UK = "UK"
    EU = "EU"
    SG = "SG"
    AU = "AU"
    HK = "HK"
    GLOBAL = "GLOBAL"


class Authority(str, enum.Enum):
    SEC = "SEC"
    FCA = "FCA"
    ESMA = "ESMA"
    MAS = "MAS"
    APRA = "APRA"
    HKMA = "HKMA"
    OTHER = "OTHER"


class AssessmentStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ActionItemPriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActionItemStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


# ---------------------------------------------------------------------------
# Regulation
# ---------------------------------------------------------------------------

class RegulationBase(BaseModel):
    authority: Authority
    jurisdiction: Jurisdiction
    title: str = Field(..., max_length=500)
    summary: str | None = None
    effective_date: date | None = None
    full_text_url: str | None = None
    sections: dict[str, Any] | None = None


class RegulationCreate(RegulationBase):
    pass


class RegulationOut(RegulationBase):
    id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Assessment
# ---------------------------------------------------------------------------

class ReasoningStep(BaseModel):
    """A single step in the impact-assessment reasoning chain."""
    step: int
    description: str
    evidence: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class AssessmentBase(BaseModel):
    regulation_id: UUID
    business_area: str = Field(..., max_length=200)
    impact_score: int = Field(..., ge=1, le=5)
    reasoning_chain: list[ReasoningStep]


class AssessmentCreate(AssessmentBase):
    created_by: str


class AssessmentOut(AssessmentBase):
    id: UUID
    status: AssessmentStatus
    created_by: str
    reviewed_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Action items
# ---------------------------------------------------------------------------

class ActionItemBase(BaseModel):
    assessment_id: UUID
    description: str
    owner: str
    deadline: date
    priority: ActionItemPriority


class ActionItemCreate(ActionItemBase):
    pass


class ActionItemOut(ActionItemBase):
    id: UUID
    status: ActionItemStatus
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

class AuditEntryOut(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    action: str
    actor: str
    timestamp: datetime
    previous_hash: str | None
    current_hash: str
    details: dict[str, Any] | None = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# API request / response wrappers
# ---------------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    """Submit a regulation URL or text for automated impact analysis."""
    regulation_url: str | None = Field(None, description="Public URL of the regulation")
    regulation_text: str | None = Field(None, description="Raw text of the regulation (if no URL)")
    jurisdiction: Jurisdiction = Jurisdiction.US
    authority: Authority = Authority.SEC
    title: str = Field(..., max_length=500)
    focus_areas: list[str] | None = Field(
        None,
        description="Optional list of business areas to focus on (e.g. 'Wealth Management', 'Trading')",
    )
    user: str = Field(..., description="Username of the person submitting the analysis request")


class AnalyzeResponse(BaseModel):
    assessment_id: UUID
    status: str = "processing"
    message: str = "Regulatory impact analysis has been initiated."


class ApproveRequest(BaseModel):
    reviewer: str = Field(..., description="Username of the reviewer approving the assessment")
    comment: str | None = None


class RegulationSearchParams(BaseModel):
    jurisdiction: Jurisdiction | None = None
    authority: Authority | None = None
    topic: str | None = None
    date_from: date | None = None
    date_to: date | None = None


class ComplianceStatusOut(BaseModel):
    jurisdiction: Jurisdiction
    total_actions: int
    open_actions: int
    overdue_actions: int
    critical_actions: int


class RegulatoryTimelineEntry(BaseModel):
    regulation_id: UUID
    title: str
    authority: Authority
    jurisdiction: Jurisdiction
    effective_date: date
    days_until_effective: int


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    database: str = "connected"
    redis: str = "connected"


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
