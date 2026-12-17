"""Pydantic request / response schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


class UserInfo(BaseModel):
    id: uuid.UUID
    username: str
    role: str


# ---------------------------------------------------------------------------
# Matter
# ---------------------------------------------------------------------------

class MatterCreate(BaseModel):
    name: str = Field(..., max_length=500)
    matter_number: str = Field(..., max_length=100)
    matter_type: str
    description: str | None = None
    client_name: str | None = None
    opposing_party: str | None = None
    court: str | None = None
    case_number: str | None = None
    issues: list[str] = Field(default_factory=list)
    key_date_ranges: dict[str, Any] = Field(default_factory=dict)


class MatterUpdate(BaseModel):
    name: str | None = None
    status: str | None = None
    description: str | None = None
    issues: list[str] | None = None
    key_date_ranges: dict[str, Any] | None = None


class MatterResponse(BaseModel):
    id: uuid.UUID
    name: str
    matter_number: str
    matter_type: str
    status: str
    description: str | None
    client_name: str | None
    opposing_party: str | None
    court: str | None
    case_number: str | None
    issues: list[str]
    key_date_ranges: dict[str, Any]
    created_at: datetime
    document_count: int = 0
    reviewed_count: int = 0
    produced_count: int = 0

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Custodian
# ---------------------------------------------------------------------------

class CustodianCreate(BaseModel):
    name: str = Field(..., max_length=300)
    email: str | None = None
    title: str | None = None
    department: str | None = None
    company: str | None = None
    is_key_custodian: bool = False
    data_sources: list[str] = Field(default_factory=list)
    notes: str | None = None


class CustodianResponse(BaseModel):
    id: uuid.UUID
    matter_id: uuid.UUID
    name: str
    email: str | None
    title: str | None
    department: str | None
    company: str | None
    is_key_custodian: bool
    collection_status: str
    data_sources: list[str]
    document_count: int = 0

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------

class DocumentIngest(BaseModel):
    file_name: str
    custodian_id: uuid.UUID | None = None
    source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentResponse(BaseModel):
    id: uuid.UUID
    matter_id: uuid.UUID
    custodian_id: uuid.UUID | None
    family_id: uuid.UUID | None
    file_name: str
    file_extension: str | None
    file_size_bytes: int | None
    text_length: int
    page_count: int | None
    md5_hash: str | None
    sha256_hash: str | None
    is_duplicate: bool
    status: str
    relevance_code: str | None
    relevance_confidence: float | None
    relevance_issues: list[str]
    privilege_code: str | None
    privilege_confidence: float | None
    confidentiality_code: str | None
    is_hot_document: bool
    entities: dict[str, Any]
    tar_score: float | None
    tar_rank: int | None
    bates_begin: str | None
    bates_end: str | None
    email_subject: str | None
    email_from: str | None
    email_to: list[str] | None
    email_date: datetime | None
    ingested_at: datetime
    reviewed_at: datetime | None

    model_config = {"from_attributes": True}


class DocumentSearchRequest(BaseModel):
    query: str | None = None
    custodian_ids: list[uuid.UUID] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    status: list[str] | None = None
    relevance_codes: list[str] | None = None
    privilege_codes: list[str] | None = None
    issues: list[str] | None = None
    file_extensions: list[str] | None = None
    has_entities: list[str] | None = None
    is_hot: bool | None = None
    is_duplicate: bool | None = None
    sort_by: str = "ingested_at"
    sort_order: str = "desc"
    page: int = 1
    page_size: int = 50


class BatchCodingRequest(BaseModel):
    document_ids: list[uuid.UUID]
    decision_type: str  # relevance, privilege, confidentiality
    code: str
    issues: list[str] = Field(default_factory=list)
    notes: str | None = None


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------

class ReviewDecisionCreate(BaseModel):
    decision_type: str
    code: str
    issues: list[str] = Field(default_factory=list)
    notes: str | None = None
    is_ai_assisted: bool = False
    ai_confidence: float | None = None
    ai_explanation: str | None = None


class ReviewDecisionResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision_type: str
    code: str
    previous_code: str | None
    confidence: float | None
    issues: list[str]
    notes: str | None
    is_ai_assisted: bool
    ai_confidence: float | None
    ai_explanation: str | None
    is_overturned: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class QCRequest(BaseModel):
    sample_size: int = 50
    target_error_rate: float = 0.05
    reviewer_id: uuid.UUID | None = None


class QCSummary(BaseModel):
    total_sampled: int
    errors_found: int
    error_rate: float
    overturn_rate: float
    pass_qc: bool
    details: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# TAR
# ---------------------------------------------------------------------------

class TARInitRequest(BaseModel):
    recall_target: float = 0.80
    method: str = "cal"  # cal or sal
    seed_document_ids: list[uuid.UUID] = Field(default_factory=list)
    control_set_size: int = 300


class TARBatchResponse(BaseModel):
    batch_number: int
    document_ids: list[uuid.UUID]
    method: str
    current_recall_estimate: float | None
    current_precision: float | None
    richness: float | None
    total_reviewed: int
    total_relevant: int
    should_stop: bool
    stop_reason: str | None


class TARMetrics(BaseModel):
    recall_estimate: float
    precision: float
    f1_score: float
    richness: float
    total_documents: int
    total_reviewed: int
    total_relevant_found: int
    overturned_rate: float
    elusion_rate: float | None
    confidence_interval: tuple[float, float] | None
    is_validated: bool
    validation_method: str | None


class ElusionTestRequest(BaseModel):
    sample_size: int = 50


class ElusionTestResult(BaseModel):
    sample_size: int
    relevant_found: int
    elusion_rate: float
    estimated_missed_relevant: int
    adjusted_recall: float
    confidence_interval: tuple[float, float]
    passes_threshold: bool


# ---------------------------------------------------------------------------
# Production
# ---------------------------------------------------------------------------

class ProductionCreate(BaseModel):
    name: str
    bates_prefix: str = "PROD"
    bates_start: int = 1
    production_format: str = "TIFF"
    load_file_format: str = "concordance_dat"
    inclusion_criteria: dict[str, Any] = Field(default_factory=dict)
    exclusion_criteria: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class ProductionResponse(BaseModel):
    id: uuid.UUID
    matter_id: uuid.UUID
    name: str
    status: str
    bates_prefix: str
    bates_start: int
    bates_end: int | None
    total_documents: int
    total_pages: int
    production_format: str
    load_file_format: str
    delivered_to: str | None
    delivered_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductionAddDocuments(BaseModel):
    document_ids: list[uuid.UUID]


class RedactionRequest(BaseModel):
    document_id: uuid.UUID
    redaction_type: str  # pii, confidential, privilege
    page: int
    x: float
    y: float
    width: float
    height: float
    reason: str


# ---------------------------------------------------------------------------
# Privilege Log
# ---------------------------------------------------------------------------

class PrivilegeLogEntryCreate(BaseModel):
    privilege_basis: list[str]
    description: str


class PrivilegeLogEntryResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    bates_begin: str | None
    bates_end: str | None
    doc_date: datetime | None
    doc_from: str | None
    doc_to: str | None
    doc_cc: str | None
    subject: str | None
    doc_type: str | None
    privilege_basis: list[str]
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditEntryResponse(BaseModel):
    id: uuid.UUID
    matter_id: uuid.UUID
    user_id: uuid.UUID
    action: str
    entity_type: str
    entity_id: uuid.UUID
    details: dict[str, Any]
    chain_hash: str
    previous_hash: str | None
    timestamp: datetime

    model_config = {"from_attributes": True}


class DefensibilityReport(BaseModel):
    matter_id: uuid.UUID
    matter_name: str
    generated_at: datetime
    total_documents: int
    total_reviewed: int
    review_methodology: str
    tar_metrics: TARMetrics | None
    privilege_log_count: int
    productions: list[ProductionResponse]
    audit_chain_valid: bool
    audit_entry_count: int
    key_dates: dict[str, str]
    methodology_summary: str


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    message: str
    matter_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class AgentResponse(BaseModel):
    message: str
    conversation_id: uuid.UUID
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    documents_referenced: list[uuid.UUID] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
