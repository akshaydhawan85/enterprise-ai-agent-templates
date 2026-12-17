"""Pydantic schemas for API request/response serialisation."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from .models import (
    ABCClass,
    ForecastMethod,
    ForecastStatus,
    HierarchyLevel,
    PromotionType,
    UserRole,
    XYZClass,
)


# ── Auth ─────────────────────────────────────────────────────────────────
class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    expires_in: int


class UserInfo(BaseModel):
    username: str
    role: UserRole


# ── Product ──────────────────────────────────────────────────────────────
class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=256)
    description: str = ""
    category: str = Field(..., min_length=1, max_length=128)
    division: str = Field(..., min_length=1, max_length=128)
    unit_cost: float = 0.0
    unit_price: float = 0.0
    lead_time_days: int = 14
    shelf_life_days: Optional[int] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    division: Optional[str] = None
    unit_cost: Optional[float] = None
    unit_price: Optional[float] = None
    lead_time_days: Optional[int] = None
    shelf_life_days: Optional[int] = None
    abc_class: Optional[ABCClass] = None
    xyz_class: Optional[XYZClass] = None
    is_active: Optional[bool] = None


class ProductOut(BaseModel):
    id: str
    sku: str
    name: str
    description: str
    category: str
    division: str
    unit_cost: float
    unit_price: float
    lead_time_days: int
    shelf_life_days: Optional[int]
    abc_class: Optional[str]
    xyz_class: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Demand History ───────────────────────────────────────────────────────
class DemandHistoryCreate(BaseModel):
    product_id: str
    period_start: datetime
    quantity: float
    revenue: float = 0.0
    is_promo_period: bool = False
    channel: str = "all"
    region: str = "all"


class DemandHistoryOut(BaseModel):
    id: str
    product_id: str
    period_start: datetime
    quantity: float
    revenue: float
    is_promo_period: bool
    channel: str
    region: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Forecast ─────────────────────────────────────────────────────────────
class ForecastRequest(BaseModel):
    product_id: str
    horizon: int = Field(12, ge=1, le=36)
    method: ForecastMethod = ForecastMethod.AUTO
    confidence_level: float = Field(0.95, ge=0.5, le=0.99)
    include_promotions: bool = True
    hierarchy_level: HierarchyLevel = HierarchyLevel.SKU


class ForecastPointOut(BaseModel):
    period_start: datetime
    quantity: float
    lower_bound: Optional[float]
    upper_bound: Optional[float]
    method: str

    model_config = {"from_attributes": True}


class ForecastResponse(BaseModel):
    product_id: str
    method: str
    horizon: int
    points: list[ForecastPointOut]
    accuracy_metrics: Optional[dict] = None
    status: str = "draft"


class ForecastOverride(BaseModel):
    forecast_id: str
    override_quantity: float
    reason: str


class ConsensusRequest(BaseModel):
    product_id: str
    period_start: datetime
    consensus_quantity: float
    participants: list[str] = []
    notes: str = ""


# ── Decomposition ────────────────────────────────────────────────────────
class DecompositionRequest(BaseModel):
    product_id: str
    model_type: str = "multiplicative"  # additive | multiplicative


class DecompositionComponent(BaseModel):
    period_start: datetime
    trend: float
    seasonal: float
    residual: float
    original: float


class DecompositionResponse(BaseModel):
    product_id: str
    model_type: str
    components: list[DecompositionComponent]
    seasonal_period: int
    trend_direction: str  # "increasing" | "decreasing" | "flat"
    seasonality_strength: float  # 0-1


# ── Promotion ────────────────────────────────────────────────────────────
class PromotionCreate(BaseModel):
    product_id: str
    name: str
    promotion_type: PromotionType
    start_date: datetime
    end_date: datetime
    discount_pct: float = 0.0


class PromotionOut(BaseModel):
    id: str
    product_id: str
    name: str
    promotion_type: str
    start_date: datetime
    end_date: datetime
    discount_pct: float
    estimated_lift_pct: float
    actual_lift_pct: Optional[float]
    cannibalization_pct: float
    halo_pct: float
    post_promo_dip_pct: float
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class PromotionImpact(BaseModel):
    baseline_demand: float
    promoted_demand: float
    lift_pct: float
    cannibalization_pct: float
    halo_pct: float
    post_promo_dip_pct: float
    net_incremental_units: float
    net_incremental_revenue: float


# ── Inventory ────────────────────────────────────────────────────────────
class InventoryOptRequest(BaseModel):
    product_id: str
    service_level: float = Field(0.95, ge=0.5, le=0.9999)
    lead_time_days: Optional[int] = None
    review_period_days: Optional[int] = None


class InventoryOptResponse(BaseModel):
    product_id: str
    safety_stock: float
    reorder_point: float
    reorder_quantity: float
    days_of_supply: float
    service_level: float
    fill_rate: float
    abc_class: Optional[str]
    xyz_class: Optional[str]
    annual_holding_cost: float
    annual_ordering_cost: float
    total_annual_cost: float


class InventoryOut(BaseModel):
    id: str
    product_id: str
    on_hand: float
    in_transit: float
    on_order: float
    safety_stock: float
    reorder_point: float
    reorder_quantity: float
    service_level: float
    days_of_supply: float
    last_calculated: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Accuracy ─────────────────────────────────────────────────────────────
class AccuracyMetrics(BaseModel):
    product_id: str
    periods_evaluated: int
    mape: float
    wmape: float
    bias_pct: float
    tracking_signal: float
    mad: float
    rmse: float
    forecast_value_added: Optional[float] = None
    is_biased: bool
    bias_direction: str  # "over" | "under" | "none"


class AccuracyByHorizon(BaseModel):
    horizon_months: int
    mape: float
    wmape: float
    bias_pct: float
    sample_size: int


# ── Demand Sensing ───────────────────────────────────────────────────────
class DemandSignal(BaseModel):
    signal_type: str  # "structural_break", "trend_change", "outlier", "regime_change"
    detected_at: datetime
    severity: str  # "low", "medium", "high"
    description: str
    recommended_action: str


class DemandSensingResponse(BaseModel):
    product_id: str
    signals: list[DemandSignal]
    adjusted_forecast: Optional[list[ForecastPointOut]] = None
    confidence: float


# ── Hierarchy ────────────────────────────────────────────────────────────
class HierarchyNode(BaseModel):
    level: HierarchyLevel
    name: str
    forecast_total: float
    children: list["HierarchyNode"] = []


class ReconciliationRequest(BaseModel):
    product_ids: list[str]
    method: str = "middle_out"  # top_down | bottom_up | middle_out
    target_level: HierarchyLevel = HierarchyLevel.CATEGORY


class ReconciliationResponse(BaseModel):
    method: str
    tree: HierarchyNode
    adjustments: list[dict]


# ── S&OP ─────────────────────────────────────────────────────────────────
class SOPSummary(BaseModel):
    generated_at: datetime
    period_label: str
    total_demand_forecast: float
    total_revenue_forecast: float
    forecast_accuracy_avg: float
    top_risks: list[dict]
    top_opportunities: list[dict]
    inventory_health: dict
    recommendations: list[str]
    executive_narrative: str


# ── Audit ────────────────────────────────────────────────────────────────
class AuditLogOut(BaseModel):
    id: str
    timestamp: datetime
    user: str
    role: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    detail: str
    tool_name: Optional[str]
    input_summary: str
    output_summary: str

    model_config = {"from_attributes": True}


class AuditQuery(BaseModel):
    user: Optional[str] = None
    action: Optional[str] = None
    resource_type: Optional[str] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    limit: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)


# ── Chat ─────────────────────────────────────────────────────────────────
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    product_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    tool_calls: list[dict] = []
    context: dict = {}
