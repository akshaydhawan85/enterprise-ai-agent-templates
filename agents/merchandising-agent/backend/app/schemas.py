"""Pydantic schemas for request / response validation."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: str = "planner"


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------

class CategoryCreate(BaseModel):
    name: str
    department: str
    category_role: str = "routine"
    target_margin_pct: float = 30.0
    target_turns: float = 12.0
    fair_share_pct: Optional[float] = None


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    department: str
    category_role: str
    target_margin_pct: float
    target_turns: float
    fair_share_pct: Optional[float]
    created_at: datetime

    model_config = {"from_attributes": True}


class CategoryScorecard(BaseModel):
    category_id: uuid.UUID
    category_name: str
    total_sales: float
    total_units: int
    gross_margin_pct: float
    inventory_turns: float
    gmroi: float
    market_share_pct: float
    penetration_pct: float
    avg_basket_size: float
    fair_share_index: float
    role: str
    top_brands: list[dict[str, Any]]
    trend_direction: str


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------

class ProductCreate(BaseModel):
    sku: str
    upc: Optional[str] = None
    name: str
    brand: str
    category_id: uuid.UUID
    sub_category: Optional[str] = None
    segment: Optional[str] = None
    size: Optional[str] = None
    unit_cost: float
    retail_price: float
    margin_pct: float
    lifecycle_stage: str = "maturity"
    weekly_velocity: float = 0.0
    is_kvi: bool = False
    is_private_label: bool = False
    shelf_height_inches: float = 10.0
    shelf_width_inches: float = 3.0
    shelf_depth_inches: float = 6.0


class ProductOut(BaseModel):
    id: uuid.UUID
    sku: str
    upc: Optional[str]
    name: str
    brand: str
    category_id: uuid.UUID
    sub_category: Optional[str]
    segment: Optional[str]
    retail_price: float
    margin_pct: float
    lifecycle_stage: str
    weekly_velocity: float
    is_kvi: bool
    is_private_label: bool
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Assortment
# ---------------------------------------------------------------------------

class AssortmentPlanCreate(BaseModel):
    name: str
    category_id: uuid.UUID
    cluster_id: Optional[uuid.UUID] = None
    effective_date: date
    end_date: Optional[date] = None
    target_sales: float = 0.0
    target_margin_pct: float = 0.0
    localization_notes: Optional[str] = None


class AssortmentPlanOut(BaseModel):
    id: uuid.UUID
    name: str
    category_id: uuid.UUID
    cluster_id: Optional[uuid.UUID]
    effective_date: date
    end_date: Optional[date]
    total_skus: int
    breadth: int
    depth: float
    target_sales: float
    target_margin_pct: float
    sku_list: Optional[dict]
    new_items: Optional[dict]
    deletions: Optional[dict]
    localization_notes: Optional[str]
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AssortmentRecommendationRequest(BaseModel):
    category_id: uuid.UUID
    cluster_id: Optional[uuid.UUID] = None
    max_skus: int = 100
    min_margin_pct: float = 20.0
    include_new_items: bool = True
    localization_preferences: Optional[list[str]] = None


class AssortmentRecommendation(BaseModel):
    recommended_skus: list[dict[str, Any]]
    deletions: list[dict[str, Any]]
    new_item_candidates: list[dict[str, Any]]
    total_projected_sales: float
    projected_margin_pct: float
    breadth: int
    depth: float
    space_to_sales_index: float
    rationale: str


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------

class PriceOptimizationRequest(BaseModel):
    product_id: uuid.UUID
    price_zone: str = "standard"
    competitor_prices: Optional[list[dict[str, float]]] = None
    target_margin_pct: Optional[float] = None
    include_promo: bool = False


class PriceOptimizationResult(BaseModel):
    product_id: uuid.UUID
    sku: str
    current_price: float
    optimized_price: float
    expected_revenue_change_pct: float
    expected_volume_change_pct: float
    price_elasticity: float
    competitive_index: float
    price_tier: str
    promo_recommendation: Optional[dict[str, Any]]
    rationale: str


class ElasticityResult(BaseModel):
    product_id: uuid.UUID
    sku: str
    own_elasticity: float
    cross_elasticities: list[dict[str, Any]]
    elasticity_category: str
    confidence: float
    data_points: int


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

class MarkdownScheduleRequest(BaseModel):
    product_id: uuid.UUID
    current_inventory_units: int
    original_price: float
    season_exit_date: date
    target_sell_through_pct: float = 80.0
    max_markdown_pct: float = 75.0


class MarkdownScheduleResult(BaseModel):
    product_id: uuid.UUID
    sku: str
    schedule: list[dict[str, Any]]
    projected_sell_through_pct: float
    projected_revenue: float
    total_markdown_cost: float
    weeks_of_supply: float
    gmroi: float
    aging_analysis: dict[str, float]
    rationale: str


class MarkdownOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    original_price: float
    current_price: float
    markdown_pct: float
    markdown_number: int
    start_date: date
    end_date: Optional[date]
    sell_through_pct: float
    target_sell_through_pct: float
    weeks_of_supply: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Planogram
# ---------------------------------------------------------------------------

class PlanogramOptimizeRequest(BaseModel):
    store_id: uuid.UUID
    category_id: uuid.UUID
    fixture_type: str = "gondola"
    total_linear_feet: float = 4.0
    num_shelves: int = 5
    blocking_strategy: str = "vertical"


class PlanogramResult(BaseModel):
    planogram_id: uuid.UUID
    store_id: uuid.UUID
    category_id: uuid.UUID
    product_placements: list[dict[str, Any]]
    adjacency_rules: list[dict[str, Any]]
    total_linear_feet: float
    sales_per_linear_foot: float
    profit_per_cubic_foot: float
    space_to_sales_index: float
    days_of_supply_avg: float
    rationale: str


# ---------------------------------------------------------------------------
# Trend
# ---------------------------------------------------------------------------

class TrendResult(BaseModel):
    trends: list[dict[str, Any]]
    lifecycle_updates: list[dict[str, Any]]
    cannibalization_alerts: list[dict[str, Any]]
    summary: str


# ---------------------------------------------------------------------------
# Basket Analysis
# ---------------------------------------------------------------------------

class BasketAnalysisResult(BaseModel):
    category_id: uuid.UUID
    association_rules: list[dict[str, Any]]
    cross_shop_metrics: dict[str, Any]
    top_basket_companions: list[dict[str, Any]]
    summary: str


# ---------------------------------------------------------------------------
# Performance / Analytics
# ---------------------------------------------------------------------------

class PerformanceQuery(BaseModel):
    category_id: Optional[uuid.UUID] = None
    department: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    cluster_id: Optional[uuid.UUID] = None


class PerformanceSummary(BaseModel):
    total_sales: float
    total_units: int
    gross_margin_pct: float
    avg_selling_price: float
    inventory_turns: float
    gmroi: float
    categories: list[CategoryScorecard]
    period: dict[str, str]


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    action: str
    entity_type: str
    entity_id: str
    details: Optional[dict]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Agent / Chat
# ---------------------------------------------------------------------------

class AgentMessage(BaseModel):
    role: str
    content: str


class AgentRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    context: Optional[dict[str, Any]] = None


class AgentResponse(BaseModel):
    reply: str
    conversation_id: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
