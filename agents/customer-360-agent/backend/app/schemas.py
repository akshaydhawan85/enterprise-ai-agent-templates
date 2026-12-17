"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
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
    token_type: str = "bearer"
    expires_in: int
    role: str


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str
    role: str = "analyst"


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------
class CustomerCreate(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    phone: Optional[str] = None
    gender: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: str = "US"
    postal_code: Optional[str] = None
    acquisition_channel: Optional[str] = None
    acquisition_date: Optional[datetime] = None
    external_id: Optional[str] = None
    metadata_: Optional[dict] = Field(default=None, alias="metadata")


class CustomerUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    is_active: Optional[bool] = None
    metadata_: Optional[dict] = Field(default=None, alias="metadata")


class CustomerResponse(BaseModel):
    id: uuid.UUID
    external_id: Optional[str]
    email: str
    first_name: str
    last_name: str
    phone: Optional[str]
    gender: Optional[str]
    date_of_birth: Optional[datetime]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]
    postal_code: Optional[str]
    acquisition_channel: Optional[str]
    acquisition_date: Optional[datetime]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerProfileResponse(BaseModel):
    customer: CustomerResponse
    total_transactions: int
    total_spend: float
    avg_order_value: float
    days_since_last_purchase: Optional[int]
    rfm_scores: Optional[dict]
    clv: Optional[float]
    churn_risk: Optional[float]
    segments: list[str]
    recent_interactions: list[dict]
    recommendations: list[dict]


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------
class TransactionCreate(BaseModel):
    customer_id: uuid.UUID
    transaction_date: datetime
    amount: float
    currency: str = "USD"
    items_count: int = 1
    category: Optional[str] = None
    subcategory: Optional[str] = None
    channel: Optional[str] = None
    store_id: Optional[str] = None
    discount_amount: float = 0.0
    is_return: bool = False


class TransactionResponse(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    transaction_date: datetime
    amount: float
    currency: str
    items_count: int
    category: Optional[str]
    discount_amount: float
    is_return: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Segment
# ---------------------------------------------------------------------------
class SegmentCreate(BaseModel):
    name: str
    segment_type: str
    description: Optional[str] = None
    criteria: Optional[dict] = None


class SegmentResponse(BaseModel):
    id: uuid.UUID
    name: str
    segment_type: str
    description: Optional[str]
    criteria: Optional[dict]
    customer_count: int
    avg_clv: Optional[float]
    avg_churn_risk: Optional[float]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SegmentationRequest(BaseModel):
    segment_type: str = "rfm"
    lookback_days: int = 365
    num_quantiles: int = 5


class SegmentationResponse(BaseModel):
    segments_created: int
    customers_assigned: int
    segment_summary: list[dict]
    run_at: datetime


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------
class PredictionRequest(BaseModel):
    customer_ids: Optional[list[uuid.UUID]] = None
    prediction_type: str = "clv"
    horizon_days: int = 365
    model_version: str = "v1"


class PredictionResponse(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    prediction_type: str
    score: float
    confidence: Optional[float]
    horizon_days: int
    model_version: str
    details: Optional[dict]
    created_at: datetime

    model_config = {"from_attributes": True}


class CLVSummary(BaseModel):
    total_portfolio_clv: float
    avg_clv: float
    median_clv: float
    clv_deciles: list[dict]
    top_customers: list[dict]


class ChurnSummary(BaseModel):
    total_at_risk: int
    avg_churn_score: float
    risk_distribution: dict
    top_at_risk: list[dict]
    churn_drivers: list[dict]


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------
class CampaignCreate(BaseModel):
    name: str
    description: Optional[str] = None
    channel: str
    segment_id: Optional[uuid.UUID] = None
    budget: float = 0.0
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    control_pct: float = 0.1
    offer_type: Optional[str] = None
    offer_value: Optional[float] = None
    frequency_cap_weekly: int = 3
    config: Optional[dict] = None


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    budget: Optional[float] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    offer_type: Optional[str] = None
    offer_value: Optional[float] = None


class CampaignResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str]
    status: str
    channel: str
    segment_id: Optional[uuid.UUID]
    budget: float
    spent: float
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    target_count: int
    control_pct: float
    offer_type: Optional[str]
    offer_value: Optional[float]
    frequency_cap_weekly: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CampaignROIResponse(BaseModel):
    campaign_id: uuid.UUID
    campaign_name: str
    total_sent: int
    total_opened: int
    total_clicked: int
    total_converted: int
    open_rate: float
    click_rate: float
    conversion_rate: float
    treatment_conversion_rate: float
    control_conversion_rate: float
    incremental_lift: float
    total_revenue: float
    campaign_cost: float
    roi_pct: float
    cost_per_acquisition: float


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class AgentRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    context: Optional[dict] = None


class AgentResponse(BaseModel):
    response: str
    conversation_id: str
    tool_calls: list[dict] = []
    data: Optional[Any] = None


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
class AuditLogResponse(BaseModel):
    id: uuid.UUID
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[dict]
    ip_address: Optional[str]
    occurred_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Generic
# ---------------------------------------------------------------------------
class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthResponse(BaseModel):
    status: str
    version: str
    timestamp: datetime
