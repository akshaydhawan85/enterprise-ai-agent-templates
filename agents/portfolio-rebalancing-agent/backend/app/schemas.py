"""Pydantic schemas for request/response validation."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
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


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1)
    role: str = "analyst"


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Portfolio
# ---------------------------------------------------------------------------

class HoldingCreate(BaseModel):
    symbol: str
    security_name: str
    asset_class: str
    sector: Optional[str] = None
    sub_asset_class: Optional[str] = None
    quantity: float = Field(gt=0)
    current_price: float = Field(gt=0)
    cost_basis: float = Field(ge=0)
    issuer: Optional[str] = None
    security_type: Optional[str] = None  # etf / mutual_fund / index_fund are exempt from concentration limits
    country: str = "US"
    esg_score: Optional[float] = None
    is_restricted: bool = False


class HoldingResponse(BaseModel):
    id: str
    portfolio_id: str
    symbol: str
    security_name: str
    asset_class: str
    sector: Optional[str]
    sub_asset_class: Optional[str]
    quantity: float
    current_price: float
    market_value: float
    weight_pct: float
    cost_basis: float
    unrealized_gain_loss: float
    issuer: Optional[str]
    security_type: Optional[str] = None
    country: str
    esg_score: Optional[float]
    is_restricted: bool
    last_updated: datetime

    class Config:
        from_attributes = True


class TargetAllocationCreate(BaseModel):
    asset_class: str
    sub_asset_class: Optional[str] = None
    sector: Optional[str] = None
    target_weight_pct: float = Field(ge=0, le=100)
    lower_band_pct: float = Field(ge=0, le=100)
    upper_band_pct: float = Field(ge=0, le=100)


class TargetAllocationResponse(BaseModel):
    id: str
    portfolio_id: str
    asset_class: str
    sub_asset_class: Optional[str]
    sector: Optional[str]
    target_weight_pct: float
    lower_band_pct: float
    upper_band_pct: float

    class Config:
        from_attributes = True


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1)
    client_name: str = Field(min_length=1)
    portfolio_type: str = "individual"
    description: Optional[str] = None
    inception_date: date
    benchmark_id: Optional[str] = None
    currency: str = "USD"
    risk_tolerance: str = "moderate"
    rebalance_frequency: str = "quarterly"
    drift_threshold_pct: float = 5.0
    tax_managed: bool = False
    esg_compliant: bool = False
    holdings: Optional[List[HoldingCreate]] = None
    target_allocations: Optional[List[TargetAllocationCreate]] = None


class PortfolioResponse(BaseModel):
    id: str
    name: str
    client_name: str
    portfolio_type: str
    description: Optional[str]
    inception_date: date
    benchmark_id: Optional[str]
    manager_id: str
    currency: str
    total_value: float
    cash_balance: float
    risk_tolerance: str
    rebalance_frequency: str
    drift_threshold_pct: float
    tax_managed: bool
    esg_compliant: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PortfolioSummary(BaseModel):
    portfolio: PortfolioResponse
    holdings: List[HoldingResponse]
    target_allocations: List[TargetAllocationResponse]
    allocation_by_class: Dict[str, float]
    total_unrealized_gain_loss: float


# ---------------------------------------------------------------------------
# Drift & Rebalancing
# ---------------------------------------------------------------------------

class DriftItem(BaseModel):
    asset_class: str
    sub_asset_class: Optional[str] = None
    sector: Optional[str] = None
    current_weight_pct: float
    target_weight_pct: float
    absolute_drift_pct: float
    relative_drift_pct: float
    is_over_threshold: bool
    direction: str  # "overweight" | "underweight"


class DriftAnalysis(BaseModel):
    portfolio_id: str
    total_value: float
    drift_items: List[DriftItem]
    max_absolute_drift: float
    urgency_score: float  # 0-100
    requires_rebalance: bool
    trigger_reason: Optional[str] = None


class ProposedTrade(BaseModel):
    symbol: str
    security_name: str
    asset_class: str
    side: str  # "buy" | "sell"
    quantity: float
    estimated_price: float
    estimated_amount: float
    estimated_commission: float
    tax_impact: Optional[float] = None
    priority: int  # 1=highest
    reason: str


class RebalanceProposalCreate(BaseModel):
    portfolio_id: str
    trigger: str = "drift"


class RebalanceProposalResponse(BaseModel):
    id: str
    portfolio_id: str
    status: str
    trigger: str
    proposed_trades: Optional[List[Dict[str, Any]]]
    drift_analysis: Optional[Dict[str, Any]]
    tax_impact: Optional[Dict[str, Any]]
    estimated_costs: float
    estimated_tax_liability: float
    estimated_tax_savings: float
    compliance_check: Optional[Dict[str, Any]]
    risk_impact: Optional[Dict[str, Any]]
    agent_reasoning: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Tax
# ---------------------------------------------------------------------------

class TaxLotResponse(BaseModel):
    id: str
    portfolio_id: str
    symbol: str
    acquisition_date: date
    quantity: float
    cost_per_share: float
    total_cost: float
    current_price: float
    current_value: float
    unrealized_gain_loss: float
    is_long_term: bool
    is_closed: bool

    class Config:
        from_attributes = True


class TaxHarvestOpportunity(BaseModel):
    tax_lot_id: str
    symbol: str
    acquisition_date: date
    quantity: float
    cost_per_share: float
    current_price: float
    unrealized_loss: float
    is_long_term: bool
    estimated_tax_savings: float
    wash_sale_risk: bool
    wash_sale_window_end: Optional[date] = None
    substitute_securities: List[str]


class TaxHarvestingSummary(BaseModel):
    portfolio_id: str
    total_harvestable_losses: float
    estimated_tax_savings: float
    opportunities: List[TaxHarvestOpportunity]
    ytd_realized_gains: float
    ytd_realized_losses: float
    remaining_loss_deduction: float


# ---------------------------------------------------------------------------
# Risk
# ---------------------------------------------------------------------------

class RiskMetrics(BaseModel):
    portfolio_id: str
    total_value: float
    var_95_1day: float
    var_99_1day: float
    var_95_10day: float
    var_99_10day: float
    sharpe_ratio: float
    sortino_ratio: float
    beta: float
    tracking_error: float
    information_ratio: float
    max_drawdown: float
    annualized_return: float
    annualized_volatility: float
    correlation_matrix: Optional[Dict[str, Dict[str, float]]] = None
    calculated_at: datetime


# ---------------------------------------------------------------------------
# Compliance
# ---------------------------------------------------------------------------

class ComplianceCheckResult(BaseModel):
    portfolio_id: str
    is_compliant: bool
    violations: List[Dict[str, Any]]
    hard_breaches: int
    soft_breaches: int
    warnings: int
    checked_at: datetime


class ComplianceViolationResponse(BaseModel):
    id: str
    portfolio_id: str
    rule_name: str
    rule_description: str
    severity: str
    current_value: str
    limit_value: str
    affected_security: Optional[str]
    is_resolved: bool
    detected_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Performance Attribution
# ---------------------------------------------------------------------------

class AttributionEffect(BaseModel):
    asset_class: str
    portfolio_weight: float
    benchmark_weight: float
    portfolio_return: float
    benchmark_return: float
    allocation_effect: float
    selection_effect: float
    interaction_effect: float
    total_effect: float


class PerformanceAttribution(BaseModel):
    portfolio_id: str
    period_start: date
    period_end: date
    portfolio_return: float
    benchmark_return: float
    active_return: float
    total_allocation_effect: float
    total_selection_effect: float
    total_interaction_effect: float
    effects_by_class: List[AttributionEffect]


# ---------------------------------------------------------------------------
# Scenario Modeling
# ---------------------------------------------------------------------------

class ScenarioRequest(BaseModel):
    portfolio_id: str
    scenario_type: str  # "rate_shock", "sector_rotation", "market_drawdown", "custom"
    parameters: Dict[str, Any]


class ScenarioResult(BaseModel):
    portfolio_id: str
    scenario_type: str
    parameters: Dict[str, Any]
    current_value: float
    projected_value: float
    projected_change_pct: float
    impact_by_holding: List[Dict[str, Any]]
    risk_metrics_after: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: str
    user_id: str
    action: str
    resource_type: str
    resource_id: str
    details: Optional[Dict[str, Any]]
    timestamp: datetime

    class Config:
        from_attributes = True


class AuditLogQuery(BaseModel):
    user_id: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    action: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = 50
    offset: int = 0


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class AgentRequest(BaseModel):
    portfolio_id: str
    message: str
    context: Optional[Dict[str, Any]] = None


class AgentResponse(BaseModel):
    response: str
    tool_calls: List[Dict[str, Any]]
    reasoning: Optional[str] = None
    actions_taken: List[str]
