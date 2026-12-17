"""
KYC/AML Agent — Pydantic Models and Enums
All data transfer objects for the compliance screening system.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Enums ───────────────────────────────────────────────────────────────────

class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    FALSE_POSITIVE = "false_positive"


class CaseStatus(str, Enum):
    NEW = "new"
    INVESTIGATING = "investigating"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    SAR_FILED = "sar_filed"
    CLOSED = "closed"


class SARStatus(str, Enum):
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    FILED = "filed"
    ACKNOWLEDGED = "acknowledged"


class ScreeningStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class SanctionsListType(str, Enum):
    OFAC_SDN = "ofac_sdn"
    EU_SANCTIONS = "eu_sanctions"
    UN_SANCTIONS = "un_sanctions"
    UK_SANCTIONS = "uk_sanctions"


class TransactionFlag(str, Enum):
    STRUCTURING = "structuring"
    RAPID_MOVEMENT = "rapid_movement"
    HIGH_RISK_GEOGRAPHY = "high_risk_geography"
    UNUSUAL_PATTERN = "unusual_pattern"
    ROUND_AMOUNTS = "round_amounts"
    LAYERING = "layering"
    SMURFING = "smurfing"


# ── Core Models ─────────────────────────────────────────────────────────────

class Customer(BaseModel):
    """Customer submitted for KYC screening."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    full_name: str = Field(..., min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    nationality: Optional[str] = Field(None, min_length=2, max_length=2, description="ISO 3166-1 alpha-2")
    country_of_residence: Optional[str] = Field(None, min_length=2, max_length=2)
    id_document_type: Optional[str] = None
    id_document_number: Optional[str] = None
    address: Optional[str] = None
    business_type: Optional[str] = None
    industry: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    employer: Optional[str] = None
    source_of_funds: Optional[str] = None
    expected_transaction_volume: Optional[float] = None
    account_open_date: Optional[date] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SanctionsMatch(BaseModel):
    """A match against a sanctions list entry."""
    list_type: SanctionsListType
    list_entry_id: str
    matched_name: str
    match_score: float = Field(..., ge=0.0, le=1.0)
    entry_type: str = Field(description="individual or entity")
    program: Optional[str] = Field(None, description="Sanctions program (e.g., SDGT, IRAN)")
    aliases: list[str] = Field(default_factory=list)
    country: Optional[str] = None
    remarks: Optional[str] = None
    listed_date: Optional[date] = None
    source_url: Optional[str] = None


class PEPMatch(BaseModel):
    """A match against a Politically Exposed Persons database."""
    pep_id: str
    matched_name: str
    match_score: float = Field(..., ge=0.0, le=1.0)
    position: str
    country: str
    level: str = Field(description="head_of_state, minister, legislator, judiciary, military, local")
    status: str = Field(description="active or former")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    associates: list[str] = Field(default_factory=list)
    family_members: list[str] = Field(default_factory=list)
    source: Optional[str] = None


class AdverseMediaHit(BaseModel):
    """An adverse media article match."""
    article_id: str
    title: str
    source: str
    published_date: Optional[date] = None
    url: Optional[str] = None
    snippet: str
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    categories: list[str] = Field(default_factory=list, description="e.g., fraud, corruption, sanctions_evasion")
    sentiment_score: float = Field(default=0.0, ge=-1.0, le=1.0, description="Negative sentiment score")
    entities_mentioned: list[str] = Field(default_factory=list)


class TransactionPattern(BaseModel):
    """Transaction analysis pattern results."""
    customer_id: str
    analysis_period_start: datetime
    analysis_period_end: datetime
    total_transactions: int
    total_volume_usd: float
    average_transaction_usd: float
    max_transaction_usd: float
    unique_counterparties: int
    high_risk_country_transactions: int
    flags: list[TransactionFlag] = Field(default_factory=list)
    structuring_indicators: list[dict[str, Any]] = Field(default_factory=list)
    velocity_anomaly_score: float = Field(default=0.0, ge=0.0, le=1.0)
    geographic_risk_score: float = Field(default=0.0, ge=0.0, le=1.0)
    counterparty_risk_score: float = Field(default=0.0, ge=0.0, le=1.0)
    details: Optional[str] = None


class RiskScoreBreakdown(BaseModel):
    """Weighted risk score with factor breakdown."""
    overall_score: int = Field(..., ge=0, le=100)
    risk_level: RiskLevel
    sanctions_score: int = Field(default=0, ge=0, le=100)
    pep_score: int = Field(default=0, ge=0, le=100)
    adverse_media_score: int = Field(default=0, ge=0, le=100)
    transaction_score: int = Field(default=0, ge=0, le=100)
    geography_score: int = Field(default=0, ge=0, le=100)
    industry_score: int = Field(default=0, ge=0, le=100)
    weights: dict[str, float] = Field(
        default_factory=lambda: {
            "sanctions": 0.30,
            "pep": 0.15,
            "adverse_media": 0.15,
            "transaction": 0.15,
            "geography": 0.15,
            "industry": 0.10,
        }
    )
    factors: list[str] = Field(default_factory=list, description="Human-readable risk factors")
    recommended_action: str = Field(default="review")


# ── Screening ───────────────────────────────────────────────────────────────

class Screening(BaseModel):
    """A KYC screening session."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer: Customer
    status: ScreeningStatus = ScreeningStatus.PENDING
    risk_level: Optional[RiskLevel] = None
    risk_score: Optional[int] = None
    analyst_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None


class ScreeningResult(BaseModel):
    """Complete screening results."""
    screening_id: str
    customer: Customer
    status: ScreeningStatus
    sanctions_matches: list[SanctionsMatch] = Field(default_factory=list)
    pep_matches: list[PEPMatch] = Field(default_factory=list)
    adverse_media_hits: list[AdverseMediaHit] = Field(default_factory=list)
    transaction_analysis: Optional[TransactionPattern] = None
    risk_breakdown: Optional[RiskScoreBreakdown] = None
    agent_reasoning: Optional[str] = None
    recommended_action: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None


# ── Alerts ──────────────────────────────────────────────────────────────────

class Alert(BaseModel):
    """Compliance alert generated from screening."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    screening_id: str
    customer_id: str
    customer_name: str
    risk_level: RiskLevel
    risk_score: int = Field(..., ge=0, le=100)
    alert_type: str = Field(description="sanctions_match, pep_match, adverse_media, transaction_anomaly, high_risk_score")
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)
    status: AlertStatus = AlertStatus.NEW
    assigned_to: Optional[str] = None
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None


# ── Cases ───────────────────────────────────────────────────────────────────

class CaseEvidence(BaseModel):
    """Evidence item attached to an investigation case."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    evidence_type: str = Field(description="screening_result, sanctions_match, pep_match, media_article, transaction_report, analyst_note")
    title: str
    content: dict[str, Any]
    added_by: str
    added_at: datetime = Field(default_factory=datetime.utcnow)


class Case(BaseModel):
    """Investigation case for compliance review."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_id: str
    customer_name: str
    alert_ids: list[str] = Field(default_factory=list)
    screening_ids: list[str] = Field(default_factory=list)
    status: CaseStatus = CaseStatus.NEW
    risk_level: RiskLevel
    assigned_to: Optional[str] = None
    summary: str
    evidence: list[CaseEvidence] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    escalated_to: Optional[str] = None
    escalation_reason: Optional[str] = None
    resolution: Optional[str] = None
    sar_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


# ── SAR ─────────────────────────────────────────────────────────────────────

class SARNarrative(BaseModel):
    """SAR narrative section following FinCEN guidelines."""
    who: str = Field(description="Who is conducting the suspicious activity")
    what: str = Field(description="What instruments/mechanisms are being used")
    when: str = Field(description="When did the activity take place")
    where: str = Field(description="Where did the activity take place")
    why: str = Field(description="Why the activity is suspicious")
    how: str = Field(description="How the activity was conducted")
    full_narrative: str = Field(description="Complete formatted SAR narrative")


class SAR(BaseModel):
    """Suspicious Activity Report — FinCEN format."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    case_id: str
    customer_id: str
    customer_name: str
    filing_type: str = Field(default="initial", description="initial, continuing, joint")
    status: SARStatus = SARStatus.DRAFT
    amount_involved: Optional[float] = None
    activity_start_date: Optional[date] = None
    activity_end_date: Optional[date] = None
    suspicious_activity_types: list[str] = Field(
        default_factory=list,
        description="FinCEN activity categories: structuring, terrorist_financing, fraud, etc.",
    )
    narrative: Optional[SARNarrative] = None
    law_enforcement_contact: bool = False
    filing_institution: str = Field(default="Compliance Department")
    prepared_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    filed_at: Optional[datetime] = None
    fincen_confirmation: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None


# ── Audit ───────────────────────────────────────────────────────────────────

class AuditEntry(BaseModel):
    """Immutable hash-chained audit log entry."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    entity_type: str = Field(description="screening, alert, case, sar, customer")
    entity_id: str
    action: str = Field(description="created, updated, status_changed, escalated, resolved, filed")
    actor: str
    previous_state: Optional[dict[str, Any]] = None
    new_state: Optional[dict[str, Any]] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    previous_hash: Optional[str] = None
    entry_hash: Optional[str] = None


# ── Request/Response Models ─────────────────────────────────────────────────

class CustomerScreeningRequest(BaseModel):
    """Request to screen a customer."""
    full_name: str = Field(..., min_length=2, max_length=200)
    date_of_birth: Optional[date] = None
    nationality: Optional[str] = Field(None, min_length=2, max_length=2)
    country_of_residence: Optional[str] = Field(None, min_length=2, max_length=2)
    id_document_type: Optional[str] = None
    id_document_number: Optional[str] = None
    address: Optional[str] = None
    business_type: Optional[str] = None
    industry: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    source_of_funds: Optional[str] = None
    expected_transaction_volume: Optional[float] = None
    analyst_id: Optional[str] = "system"


class ScreeningListResponse(BaseModel):
    """Paginated list of screenings."""
    items: list[ScreeningResult]
    total: int
    page: int
    page_size: int
    has_next: bool


class AlertAcknowledgeRequest(BaseModel):
    """Request to acknowledge an alert."""
    analyst_id: str
    notes: Optional[str] = None


class CaseEscalateRequest(BaseModel):
    """Request to escalate a case."""
    escalated_to: str
    reason: str
    analyst_id: str


class CaseResolveRequest(BaseModel):
    """Request to resolve a case."""
    resolution: str
    analyst_id: str
    file_sar: bool = False


class SARCreateRequest(BaseModel):
    """Request to generate a SAR."""
    case_id: str
    filing_type: str = "initial"
    analyst_id: str
    amount_involved: Optional[float] = None
    activity_start_date: Optional[date] = None
    activity_end_date: Optional[date] = None
    suspicious_activity_types: list[str] = Field(default_factory=list)
    law_enforcement_contact: bool = False


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    database: str
    redis: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class PaginationParams(BaseModel):
    """Pagination parameters."""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    status: Optional[str] = None
    risk_level: Optional[str] = None
    sort_by: str = "created_at"
    sort_order: str = "desc"
