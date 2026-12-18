"""SQLAlchemy async ORM models for the portfolio rebalancing domain."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AssetClass(str, enum.Enum):
    EQUITY = "equity"
    FIXED_INCOME = "fixed_income"
    CASH = "cash"
    ALTERNATIVES = "alternatives"
    REAL_ESTATE = "real_estate"
    COMMODITIES = "commodities"


class RebalanceStatus(str, enum.Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class TradeSide(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class LotSelectionMethod(str, enum.Enum):
    FIFO = "fifo"
    LIFO = "lifo"
    HIFO = "hifo"
    SPECIFIC_ID = "specific_id"
    TAX_RATE_OPT = "tax_rate_opt"


class ComplianceViolationSeverity(str, enum.Enum):
    HARD = "hard"
    SOFT = "soft"
    WARNING = "warning"


class UserRole(str, enum.Enum):
    PORTFOLIO_MANAGER = "portfolio_manager"
    ANALYST = "analyst"
    COMPLIANCE_OFFICER = "compliance_officer"
    CLIENT_ADVISOR = "client_advisor"
    ADMIN = "admin"


class RebalanceTrigger(str, enum.Enum):
    DRIFT = "drift"
    CALENDAR = "calendar"
    CASH_FLOW = "cash_flow"
    MANUAL = "manual"
    COMPLIANCE = "compliance"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.ANALYST)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    portfolios: Mapped[List["Portfolio"]] = relationship(back_populates="manager")


class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    portfolio_type: Mapped[str] = mapped_column(String(100), nullable=False, default="individual")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inception_date: Mapped[date] = mapped_column(Date, nullable=False)
    benchmark_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("benchmarks.id"), nullable=True)
    manager_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    total_value: Mapped[float] = mapped_column(Float, default=0.0)
    cash_balance: Mapped[float] = mapped_column(Float, default=0.0)
    risk_tolerance: Mapped[str] = mapped_column(String(50), default="moderate")
    rebalance_frequency: Mapped[str] = mapped_column(String(50), default="quarterly")
    drift_threshold_pct: Mapped[float] = mapped_column(Float, default=5.0)
    tax_managed: Mapped[bool] = mapped_column(Boolean, default=False)
    esg_compliant: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    manager: Mapped["User"] = relationship(back_populates="portfolios")
    benchmark: Mapped[Optional["Benchmark"]] = relationship(back_populates="portfolios")
    holdings: Mapped[List["Holding"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    target_allocations: Mapped[List["TargetAllocation"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    rebalance_proposals: Mapped[List["RebalanceProposal"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    tax_lots: Mapped[List["TaxLot"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    compliance_violations: Mapped[List["ComplianceViolation"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    investment_guidelines: Mapped[List["InvestmentGuideline"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_portfolios_manager", "manager_id"),
        Index("ix_portfolios_client", "client_name"),
    )


class Holding(Base):
    __tablename__ = "holdings"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    security_name: Mapped[str] = mapped_column(String(255), nullable=False)
    asset_class: Mapped[AssetClass] = mapped_column(Enum(AssetClass), nullable=False)
    sector: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sub_asset_class: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    market_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    weight_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_basis: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unrealized_gain_loss: Mapped[float] = mapped_column(Float, default=0.0)
    issuer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    security_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # stock, etf, mutual_fund, ...
    country: Mapped[str] = mapped_column(String(3), default="US")
    esg_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="holdings")

    __table_args__ = (
        Index("ix_holdings_portfolio", "portfolio_id"),
        Index("ix_holdings_symbol", "symbol"),
        UniqueConstraint("portfolio_id", "symbol", name="uq_holdings_portfolio_symbol"),
    )


class TargetAllocation(Base):
    __tablename__ = "target_allocations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    asset_class: Mapped[AssetClass] = mapped_column(Enum(AssetClass), nullable=False)
    sub_asset_class: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    target_weight_pct: Mapped[float] = mapped_column(Float, nullable=False)
    lower_band_pct: Mapped[float] = mapped_column(Float, nullable=False)
    upper_band_pct: Mapped[float] = mapped_column(Float, nullable=False)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="target_allocations")

    __table_args__ = (
        Index("ix_target_alloc_portfolio", "portfolio_id"),
    )


class Benchmark(Base):
    __tablename__ = "benchmarks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    components: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    returns_history: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    portfolios: Mapped[List["Portfolio"]] = relationship(back_populates="benchmark")


class RebalanceProposal(Base):
    __tablename__ = "rebalance_proposals"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    status: Mapped[RebalanceStatus] = mapped_column(Enum(RebalanceStatus), default=RebalanceStatus.PROPOSED)
    trigger: Mapped[RebalanceTrigger] = mapped_column(Enum(RebalanceTrigger), default=RebalanceTrigger.DRIFT)
    proposed_trades: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    drift_analysis: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    tax_impact: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    estimated_costs: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_tax_liability: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_tax_savings: Mapped[float] = mapped_column(Float, default=0.0)
    compliance_check: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    risk_impact: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    agent_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="rebalance_proposals")

    __table_args__ = (
        Index("ix_proposals_portfolio", "portfolio_id"),
        Index("ix_proposals_status", "status"),
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    proposal_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("rebalance_proposals.id"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    side: Mapped[TradeSide] = mapped_column(Enum(TradeSide), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    tax_lot_id: Mapped[Optional[str]] = mapped_column(UUID(as_uuid=False), ForeignKey("tax_lots.id"), nullable=True)
    realized_gain_loss: Mapped[float] = mapped_column(Float, default=0.0)
    is_wash_sale: Mapped[bool] = mapped_column(Boolean, default=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_transactions_portfolio", "portfolio_id"),
        Index("ix_transactions_symbol", "symbol"),
        Index("ix_transactions_date", "executed_at"),
    )


class TaxLot(Base):
    __tablename__ = "tax_lots"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    acquisition_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_share: Mapped[float] = mapped_column(Float, nullable=False)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False)
    current_price: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unrealized_gain_loss: Mapped[float] = mapped_column(Float, default=0.0)
    is_long_term: Mapped[bool] = mapped_column(Boolean, default=False)
    wash_sale_disallowed: Mapped[float] = mapped_column(Float, default=0.0)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    closed_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    lot_selection_method: Mapped[Optional[LotSelectionMethod]] = mapped_column(Enum(LotSelectionMethod), nullable=True)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="tax_lots")

    __table_args__ = (
        Index("ix_tax_lots_portfolio", "portfolio_id"),
        Index("ix_tax_lots_symbol", "symbol"),
    )


class ComplianceViolation(Base):
    __tablename__ = "compliance_violations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(255), nullable=False)
    rule_description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[ComplianceViolationSeverity] = mapped_column(Enum(ComplianceViolationSeverity), nullable=False)
    current_value: Mapped[str] = mapped_column(String(255), nullable=False)
    limit_value: Mapped[str] = mapped_column(String(255), nullable=False)
    affected_security: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="compliance_violations")

    __table_args__ = (
        Index("ix_violations_portfolio", "portfolio_id"),
        Index("ix_violations_severity", "severity"),
    )


class InvestmentGuideline(Base):
    __tablename__ = "investment_guidelines"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    portfolio_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("portfolios.id"), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="investment_guidelines")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index("ix_audit_user", "user_id"),
        Index("ix_audit_resource", "resource_type", "resource_id"),
    )
