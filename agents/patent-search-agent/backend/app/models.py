"""SQLAlchemy async ORM models for Patent Search & Analysis Agent."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSON, UUID
from sqlalchemy.orm import relationship

from .database import Base

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------
import enum


class UserRole(str, enum.Enum):
    patent_attorney = "patent_attorney"
    analyst = "analyst"
    inventor = "inventor"
    admin = "admin"


class SearchStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class SearchStrategy(str, enum.Enum):
    keyword = "keyword"
    semantic = "semantic"
    classification = "classification"
    citation = "citation"
    combined = "combined"


class AnalysisType(str, enum.Enum):
    novelty_102 = "novelty_102"
    obviousness_103 = "obviousness_103"
    eligibility_101 = "eligibility_101"
    fto = "fto"
    full_patentability = "full_patentability"


class InfringementRisk(str, enum.Enum):
    high = "high"
    medium = "medium"
    low = "low"
    clear = "clear"


class ClaimType(str, enum.Enum):
    independent = "independent"
    dependent = "dependent"


class TransitionalPhrase(str, enum.Enum):
    comprising = "comprising"
    consisting_of = "consisting_of"
    consisting_essentially_of = "consisting_essentially_of"


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(320), unique=True, nullable=False, index=True)
    hashed_password = Column(String(256), nullable=False)
    full_name = Column(String(256), nullable=False)
    role = Column(SAEnum(UserRole), nullable=False, default=UserRole.analyst)
    organization = Column(String(256), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    searches = relationship("PatentSearch", back_populates="user")
    analyses = relationship("PatentAnalysis", back_populates="user")
    landscapes = relationship("LandscapeAnalysis", back_populates="user")
    audit_entries = relationship("AuditLog", back_populates="user")


# ---------------------------------------------------------------------------
# Patent Search
# ---------------------------------------------------------------------------
class PatentSearch(Base):
    __tablename__ = "patent_searches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(512), nullable=False)
    invention_description = Column(Text, nullable=False)
    keywords = Column(ARRAY(String), nullable=True)
    cpc_codes = Column(ARRAY(String), nullable=True)
    ipc_codes = Column(ARRAY(String), nullable=True)
    strategy = Column(SAEnum(SearchStrategy), default=SearchStrategy.combined, nullable=False)
    status = Column(SAEnum(SearchStatus), default=SearchStatus.pending, nullable=False)
    databases_searched = Column(ARRAY(String), nullable=True)
    max_results = Column(Integer, default=50)
    date_range_start = Column(DateTime, nullable=True)
    date_range_end = Column(DateTime, nullable=True)
    jurisdictions = Column(ARRAY(String), nullable=True)
    result_count = Column(Integer, default=0)
    agent_conversation = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="searches")
    results = relationship("PatentResult", back_populates="search", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_search_user_status", "user_id", "status"),
        Index("idx_search_created", "created_at"),
    )


# ---------------------------------------------------------------------------
# Patent Result (individual patent found in search)
# ---------------------------------------------------------------------------
class PatentResult(Base):
    __tablename__ = "patent_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    search_id = Column(UUID(as_uuid=True), ForeignKey("patent_searches.id"), nullable=False)
    patent_number = Column(String(64), nullable=False)
    title = Column(String(1024), nullable=False)
    abstract = Column(Text, nullable=True)
    applicant = Column(String(512), nullable=True)
    assignee = Column(String(512), nullable=True)
    inventors = Column(ARRAY(String), nullable=True)
    filing_date = Column(DateTime, nullable=True)
    publication_date = Column(DateTime, nullable=True)
    grant_date = Column(DateTime, nullable=True)
    priority_date = Column(DateTime, nullable=True)
    cpc_codes = Column(ARRAY(String), nullable=True)
    ipc_codes = Column(ARRAY(String), nullable=True)
    jurisdiction = Column(String(10), nullable=True)
    source_database = Column(String(64), nullable=True)
    family_id = Column(String(64), nullable=True)
    relevance_score = Column(Float, default=0.0)
    keyword_score = Column(Float, default=0.0)
    semantic_score = Column(Float, default=0.0)
    classification_score = Column(Float, default=0.0)
    citation_score = Column(Float, default=0.0)
    full_text_url = Column(String(1024), nullable=True)
    pdf_url = Column(String(1024), nullable=True)
    is_expired = Column(Boolean, default=False)
    raw_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    search = relationship("PatentSearch", back_populates="results")
    claims = relationship("PatentClaim", back_populates="patent_result", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_result_search", "search_id"),
        Index("idx_result_patent_number", "patent_number"),
        Index("idx_result_relevance", "relevance_score"),
    )


# ---------------------------------------------------------------------------
# Patent Claims (parsed)
# ---------------------------------------------------------------------------
class PatentClaim(Base):
    __tablename__ = "patent_claims"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patent_result_id = Column(UUID(as_uuid=True), ForeignKey("patent_results.id"), nullable=False)
    claim_number = Column(Integer, nullable=False)
    claim_type = Column(SAEnum(ClaimType), nullable=False)
    parent_claim_id = Column(UUID(as_uuid=True), ForeignKey("patent_claims.id"), nullable=True)
    full_text = Column(Text, nullable=False)
    preamble = Column(Text, nullable=True)
    transitional_phrase = Column(SAEnum(TransitionalPhrase), nullable=True)
    body_text = Column(Text, nullable=True)
    limitations = Column(JSON, nullable=True)  # list of parsed limitation elements
    is_method_claim = Column(Boolean, default=False)
    is_means_plus_function = Column(Boolean, default=False)
    scope_breadth = Column(Float, nullable=True)  # 0.0 narrow -> 1.0 broad
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    patent_result = relationship("PatentResult", back_populates="claims")
    parent_claim = relationship("PatentClaim", remote_side=[id], backref="dependent_claims")

    __table_args__ = (
        Index("idx_claim_patent", "patent_result_id"),
        Index("idx_claim_number", "patent_result_id", "claim_number"),
    )


# ---------------------------------------------------------------------------
# Patent Analysis
# ---------------------------------------------------------------------------
class PatentAnalysis(Base):
    __tablename__ = "patent_analyses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    search_id = Column(UUID(as_uuid=True), ForeignKey("patent_searches.id"), nullable=True)
    analysis_type = Column(SAEnum(AnalysisType), nullable=False)
    title = Column(String(512), nullable=False)
    invention_description = Column(Text, nullable=True)
    product_description = Column(Text, nullable=True)  # for FTO
    target_patent_numbers = Column(ARRAY(String), nullable=True)  # for FTO
    status = Column(SAEnum(SearchStatus), default=SearchStatus.pending, nullable=False)

    # 101 Analysis
    eligibility_step1_result = Column(Text, nullable=True)
    eligibility_step2a_result = Column(Text, nullable=True)
    eligibility_step2b_result = Column(Text, nullable=True)
    eligibility_conclusion = Column(Text, nullable=True)

    # 102 Novelty
    novelty_element_mapping = Column(JSON, nullable=True)
    novelty_missing_elements = Column(JSON, nullable=True)
    novelty_conclusion = Column(Text, nullable=True)

    # 103 Obviousness
    obviousness_prior_art_scope = Column(Text, nullable=True)
    obviousness_differences = Column(JSON, nullable=True)
    obviousness_skill_level = Column(Text, nullable=True)
    obviousness_secondary_considerations = Column(JSON, nullable=True)
    obviousness_motivation_to_combine = Column(Text, nullable=True)
    obviousness_conclusion = Column(Text, nullable=True)

    # FTO
    fto_claim_charts = Column(JSON, nullable=True)
    fto_risk_matrix = Column(JSON, nullable=True)
    fto_overall_risk = Column(SAEnum(InfringementRisk), nullable=True)
    fto_design_around_suggestions = Column(JSON, nullable=True)

    # General
    overall_conclusion = Column(Text, nullable=True)
    recommendations = Column(JSON, nullable=True)
    confidence_score = Column(Float, nullable=True)
    agent_conversation = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="analyses")
    search = relationship("PatentSearch")

    __table_args__ = (
        Index("idx_analysis_user", "user_id"),
        Index("idx_analysis_type", "analysis_type"),
    )


# ---------------------------------------------------------------------------
# Landscape Analysis
# ---------------------------------------------------------------------------
class LandscapeAnalysis(Base):
    __tablename__ = "landscape_analyses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(512), nullable=False)
    technology_area = Column(String(512), nullable=False)
    cpc_codes = Column(ARRAY(String), nullable=True)
    keywords = Column(ARRAY(String), nullable=True)
    status = Column(SAEnum(SearchStatus), default=SearchStatus.pending, nullable=False)

    # Results
    total_patents_analyzed = Column(Integer, default=0)
    filing_trends = Column(JSON, nullable=True)  # {year: count, ...}
    top_assignees = Column(JSON, nullable=True)  # [{name, count, focus_areas}, ...]
    geographic_distribution = Column(JSON, nullable=True)
    cpc_distribution = Column(JSON, nullable=True)
    white_spaces = Column(JSON, nullable=True)  # [{area, opportunity_score, description}, ...]
    citation_clusters = Column(JSON, nullable=True)
    key_patents = Column(JSON, nullable=True)  # most cited/influential patents
    technology_evolution = Column(JSON, nullable=True)
    competitive_positioning = Column(JSON, nullable=True)

    agent_conversation = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="landscapes")

    __table_args__ = (Index("idx_landscape_user", "user_id"),)


# ---------------------------------------------------------------------------
# Patent Monitor
# ---------------------------------------------------------------------------
class PatentMonitor(Base):
    __tablename__ = "patent_monitors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True)
    monitor_type = Column(String(64), nullable=False)  # competitor, technology, keyword
    query_params = Column(JSON, nullable=False)
    cpc_codes = Column(ARRAY(String), nullable=True)
    assignees = Column(ARRAY(String), nullable=True)
    check_interval_hours = Column(Integer, default=24)
    last_checked_at = Column(DateTime, nullable=True)
    total_alerts = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    alerts = relationship("MonitorAlert", back_populates="monitor", cascade="all, delete-orphan")

    __table_args__ = (Index("idx_monitor_user", "user_id"),)


class MonitorAlert(Base):
    __tablename__ = "monitor_alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    monitor_id = Column(UUID(as_uuid=True), ForeignKey("patent_monitors.id"), nullable=False)
    patent_number = Column(String(64), nullable=False)
    patent_title = Column(String(1024), nullable=False)
    assignee = Column(String(512), nullable=True)
    filing_date = Column(DateTime, nullable=True)
    relevance_score = Column(Float, default=0.0)
    summary = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    monitor = relationship("PatentMonitor", back_populates="alerts")


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------
class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action = Column(String(128), nullable=False)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=True)
    detail = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(512), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="audit_entries")

    __table_args__ = (
        Index("idx_audit_user", "user_id"),
        Index("idx_audit_action", "action"),
        Index("idx_audit_resource", "resource_type", "resource_id"),
        Index("idx_audit_created", "created_at"),
    )
