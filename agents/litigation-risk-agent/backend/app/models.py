"""SQLAlchemy async models for litigation risk assessment."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Declarative base for all models."""

    pass


class CaseStatus(str, enum.Enum):
    INTAKE = "intake"
    ACTIVE = "active"
    DISCOVERY = "discovery"
    TRIAL = "trial"
    APPEAL = "appeal"
    SETTLED = "settled"
    CLOSED = "closed"


class CaseType(str, enum.Enum):
    EMPLOYMENT = "employment"
    PATENT = "patent"
    SECURITIES = "securities"
    PRODUCT_LIABILITY = "product_liability"
    CONTRACT = "contract"
    ANTITRUST = "antitrust"
    TORT = "tort"
    REGULATORY = "regulatory"
    IP_OTHER = "ip_other"
    CLASS_ACTION = "class_action"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class ReserveStatus(str, enum.Enum):
    PROBABLE = "probable"
    REASONABLY_POSSIBLE = "reasonably_possible"
    REMOTE = "remote"


class LitigationCase(Base):
    """Primary litigation case record."""

    __tablename__ = "cases"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_number = Column(String(100), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    case_type = Column(Enum(CaseType), nullable=False)
    status = Column(Enum(CaseStatus), nullable=False, default=CaseStatus.INTAKE)

    # Parties
    plaintiff = Column(String(500), nullable=False)
    defendant = Column(String(500), nullable=False)
    court = Column(String(300))
    judge = Column(String(200))

    # Jurisdiction
    jurisdiction_state = Column(String(100))
    jurisdiction_federal = Column(Boolean, default=False)
    jurisdiction_circuit = Column(String(50))

    # Case facts
    fact_summary = Column(Text, nullable=False)
    claim_types = Column(JSONB, default=list)
    key_issues = Column(JSONB, default=list)

    # Financial
    claimed_damages = Column(Float, default=0.0)
    business_unit = Column(String(200))

    # Counsel
    outside_counsel = Column(String(300))
    lead_attorney = Column(String(200))

    # Dates
    filing_date = Column(DateTime)
    discovery_deadline = Column(DateTime)
    trial_date = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    closed_at = Column(DateTime)

    # Metadata
    created_by = Column(String(200))
    notes = Column(Text)
    metadata_ = Column("metadata", JSONB, default=dict)

    # Relationships
    risk_assessments = relationship("RiskAssessment", back_populates="case", cascade="all, delete-orphan")
    damages_analyses = relationship("DamagesAnalysis", back_populates="case", cascade="all, delete-orphan")
    precedents = relationship("CasePrecedent", back_populates="case", cascade="all, delete-orphan")
    settlements = relationship("SettlementAnalysis", back_populates="case", cascade="all, delete-orphan")
    reserves = relationship("LitigationReserve", back_populates="case", cascade="all, delete-orphan")
    audit_entries = relationship("AuditEntry", back_populates="case", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_cases_type_status", "case_type", "status"),
        Index("ix_cases_jurisdiction", "jurisdiction_state", "jurisdiction_federal"),
    )


class RiskAssessment(Base):
    """Multi-factor risk assessment for a case."""

    __tablename__ = "risk_assessments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)

    # Composite score
    overall_score = Column(Float, nullable=False)
    risk_level = Column(Enum(RiskLevel), nullable=False)

    # Liability factors (40% weight)
    legal_theory_strength = Column(Float, default=5.0)
    factual_support = Column(Float, default=5.0)
    adverse_evidence = Column(Float, default=5.0)
    comparative_fault = Column(Float, default=5.0)

    # Damages factors (25% weight)
    damages_quantum = Column(Float, default=5.0)
    damages_certainty = Column(Float, default=5.0)
    punitive_risk = Column(Float, default=5.0)
    fee_shifting = Column(Float, default=5.0)

    # Procedural factors (20% weight)
    jurisdiction_favorability = Column(Float, default=5.0)
    judge_history = Column(Float, default=5.0)
    litigation_stage = Column(Float, default=5.0)
    class_certification_risk = Column(Float, default=5.0)

    # Strategic factors (15% weight)
    publicity_risk = Column(Float, default=5.0)
    regulatory_exposure = Column(Float, default=5.0)
    precedent_risk = Column(Float, default=5.0)
    business_impact = Column(Float, default=5.0)

    # AI analysis
    ai_reasoning = Column(Text)
    confidence = Column(Float, default=0.5)
    recommendations = Column(JSONB, default=list)

    # Metadata
    assessed_by = Column(String(200))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    case = relationship("LitigationCase", back_populates="risk_assessments")


class DamagesAnalysis(Base):
    """Damages estimation analysis for a case."""

    __tablename__ = "damages_analyses"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)

    # Compensatory damages
    compensatory_low = Column(Float, default=0.0)
    compensatory_mid = Column(Float, default=0.0)
    compensatory_high = Column(Float, default=0.0)

    # Punitive damages
    punitive_low = Column(Float, default=0.0)
    punitive_mid = Column(Float, default=0.0)
    punitive_high = Column(Float, default=0.0)

    # Statutory damages
    statutory_low = Column(Float, default=0.0)
    statutory_mid = Column(Float, default=0.0)
    statutory_high = Column(Float, default=0.0)

    # Totals
    total_low = Column(Float, default=0.0)
    total_mid = Column(Float, default=0.0)
    total_high = Column(Float, default=0.0)

    # Expected value (probability-weighted)
    liability_probability = Column(Float, default=0.5)
    expected_value = Column(Float, default=0.0)

    # Components detail
    components = Column(JSONB, default=dict)
    methodology = Column(Text)
    assumptions = Column(JSONB, default=list)

    # Metadata
    analyzed_by = Column(String(200))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    case = relationship("LitigationCase", back_populates="damages_analyses")


class CasePrecedent(Base):
    """Relevant case precedents for analysis."""

    __tablename__ = "precedents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)

    # Precedent case info
    precedent_name = Column(String(500), nullable=False)
    citation = Column(String(300))
    court = Column(String(200))
    year = Column(Integer)
    jurisdiction = Column(String(100))

    # Outcome
    outcome = Column(String(100))  # plaintiff_win, defendant_win, settled, mixed
    damages_awarded = Column(Float)
    key_holding = Column(Text)

    # Relevance
    similarity_score = Column(Float, default=0.0)
    matching_factors = Column(JSONB, default=list)
    distinguishing_factors = Column(JSONB, default=list)
    relevance_notes = Column(Text)

    # Metadata
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    case = relationship("LitigationCase", back_populates="precedents")


class SettlementAnalysis(Base):
    """Settlement strategy analysis."""

    __tablename__ = "settlements"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)

    # BATNA
    defendant_batna = Column(Float, default=0.0)
    plaintiff_batna = Column(Float, default=0.0)

    # ZOPA
    zopa_low = Column(Float, default=0.0)
    zopa_high = Column(Float, default=0.0)
    zopa_exists = Column(Boolean, default=True)

    # Nash bargaining
    nash_point = Column(Float, default=0.0)
    recommended_range_low = Column(Float, default=0.0)
    recommended_range_high = Column(Float, default=0.0)

    # Litigation costs
    estimated_defense_cost = Column(Float, default=0.0)
    estimated_plaintiff_cost = Column(Float, default=0.0)
    time_to_trial_months = Column(Integer, default=24)

    # Decision tree
    decision_tree = Column(JSONB, default=dict)
    scenarios = Column(JSONB, default=list)

    # Recommendation
    recommendation = Column(Text)
    confidence = Column(Float, default=0.5)

    # Metadata
    analyzed_by = Column(String(200))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    case = relationship("LitigationCase", back_populates="settlements")


class LitigationReserve(Base):
    """Litigation reserve tracking per ASC 450 / IAS 37."""

    __tablename__ = "reserves"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False)

    # Classification
    reserve_status = Column(Enum(ReserveStatus), nullable=False)

    # Amounts
    reserve_low = Column(Float, default=0.0)
    reserve_mid = Column(Float, default=0.0)
    reserve_high = Column(Float, default=0.0)
    accrued_amount = Column(Float, default=0.0)

    # Components
    damages_component = Column(Float, default=0.0)
    defense_cost_component = Column(Float, default=0.0)
    interest_component = Column(Float, default=0.0)

    # Accounting
    accounting_standard = Column(String(50), default="ASC 450")
    probability_of_loss = Column(Float, default=0.5)
    disclosure_required = Column(Boolean, default=True)
    disclosure_text = Column(Text)

    # Quarterly tracking
    quarter = Column(String(10))  # e.g., "2024Q4"
    prior_reserve = Column(Float, default=0.0)
    change_amount = Column(Float, default=0.0)
    change_reason = Column(Text)

    # Metadata
    approved_by = Column(String(200))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    case = relationship("LitigationCase", back_populates="reserves")


class AuditEntry(Base):
    """Audit log for all actions."""

    __tablename__ = "audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id = Column(UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True)
    user_id = Column(String(200), nullable=False)
    action = Column(String(100), nullable=False)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(200))
    details = Column(JSONB, default=dict)
    ip_address = Column(String(50))
    user_agent = Column(String(500))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    case = relationship("LitigationCase", back_populates="audit_entries")

    __table_args__ = (
        Index("ix_audit_user_action", "user_id", "action"),
        Index("ix_audit_created", "created_at"),
    )
