"""Pydantic schemas for request/response validation."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field

from app.models import (
    ContractStatus,
    POStatus,
    ProposalStatus,
    RFPStatus,
    RiskLevel,
    SpendCategory,
    UserRole,
    VendorClassification,
)


# ── Auth ────────────────────────────────────────────────────────────────────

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
    full_name: str
    role: UserRole = UserRole.REQUISITIONER
    department: Optional[str] = None


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: UserRole
    department: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ── Vendor ──────────────────────────────────────────────────────────────────

class VendorCreate(BaseModel):
    name: str
    legal_entity: Optional[str] = None
    tax_id: Optional[str] = None
    duns_number: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    annual_revenue: Optional[float] = None
    employee_count: Optional[int] = None
    year_established: Optional[int] = None
    iso_9001_certified: bool = False
    iso_14001_certified: bool = False
    as9100_certified: bool = False
    iatf_16949_certified: bool = False
    categories: Optional[str] = None


class VendorUpdate(BaseModel):
    name: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    primary_contact_email: Optional[str] = None
    quality_score: Optional[float] = None
    defect_rate_ppm: Optional[float] = None
    returns_rate: Optional[float] = None
    on_time_delivery_rate: Optional[float] = None
    avg_lead_time_days: Optional[float] = None
    altman_z_score: Optional[float] = None
    esg_score: Optional[float] = None
    diversity_certified: Optional[bool] = None
    classification: Optional[VendorClassification] = None
    is_active: Optional[bool] = None


class VendorResponse(BaseModel):
    id: str
    name: str
    legal_entity: Optional[str]
    country: Optional[str]
    city: Optional[str]
    industry: Optional[str]
    annual_revenue: Optional[float]
    quality_score: float
    on_time_delivery_rate: float
    altman_z_score: Optional[float]
    esg_score: float
    classification: Optional[VendorClassification]
    composite_score: float
    risk_level: Optional[RiskLevel]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class VendorEvaluationRequest(BaseModel):
    vendor_id: str
    quality_weight: float = 0.30
    cost_weight: float = 0.25
    delivery_weight: float = 0.20
    risk_weight: float = 0.15
    esg_weight: float = 0.10


class VendorEvaluationResponse(BaseModel):
    vendor_id: str
    vendor_name: str
    quality_score: float
    cost_score: float
    delivery_score: float
    risk_score: float
    esg_score: float
    composite_score: float
    classification: VendorClassification
    strengths: list[str]
    improvement_areas: list[str]
    recommendation: str


# ── RFP ─────────────────────────────────────────────────────────────────────

class RFPCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category: SpendCategory
    business_unit: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    currency: str = "USD"
    mandatory_requirements: Optional[list[str]] = None
    desirable_requirements: Optional[list[str]] = None
    evaluation_criteria: Optional[dict[str, float]] = None
    technical_specifications: Optional[str] = None
    response_deadline: Optional[datetime] = None


class RFPResponse(BaseModel):
    id: str
    title: str
    description: Optional[str]
    category: SpendCategory
    business_unit: Optional[str]
    budget_min: Optional[float]
    budget_max: Optional[float]
    status: RFPStatus
    response_deadline: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ProposalCreate(BaseModel):
    rfp_id: str
    vendor_id: str
    total_price: float
    unit_price: Optional[float] = None
    currency: str = "USD"
    payment_terms: Optional[str] = None
    delivery_timeline_days: Optional[int] = None
    warranty_months: Optional[int] = None
    volume_discounts: Optional[dict[str, float]] = None


class ProposalResponse(BaseModel):
    id: str
    rfp_id: str
    vendor_id: str
    total_price: float
    unit_price: Optional[float]
    technical_score: Optional[float]
    commercial_score: Optional[float]
    compliance_score: Optional[float]
    overall_score: Optional[float]
    status: ProposalStatus
    strengths: Optional[list[str]]
    weaknesses: Optional[list[str]]
    ai_recommendation: Optional[str]
    submitted_at: datetime

    class Config:
        from_attributes = True


class ProposalComparisonRequest(BaseModel):
    rfp_id: str
    proposal_ids: list[str]


class ProposalComparisonResponse(BaseModel):
    rfp_id: str
    proposals: list[dict[str, Any]]
    ranking: list[dict[str, Any]]
    recommendation: str
    rationale: str


# ── Purchase Order ──────────────────────────────────────────────────────────

class LineItem(BaseModel):
    description: str
    quantity: float
    unit_price: float
    total: float


class POCreate(BaseModel):
    vendor_id: str
    contract_id: Optional[str] = None
    line_items: list[LineItem]
    currency: str = "USD"
    payment_terms: Optional[str] = None
    delivery_date: Optional[datetime] = None
    shipping_method: Optional[str] = None
    incoterms: Optional[str] = None
    category: Optional[SpendCategory] = None
    business_unit: Optional[str] = None
    cost_center: Optional[str] = None
    project_code: Optional[str] = None


class POResponse(BaseModel):
    id: str
    po_number: str
    vendor_id: str
    line_items: Any
    subtotal: float
    tax_amount: float
    shipping_cost: float
    total_amount: float
    status: POStatus
    category: Optional[SpendCategory]
    business_unit: Optional[str]
    is_blanket_order: bool
    created_at: datetime

    class Config:
        from_attributes = True


class POOptimizationRequest(BaseModel):
    po_ids: Optional[list[str]] = None
    vendor_id: Optional[str] = None
    date_range_days: int = 30


class POOptimizationResponse(BaseModel):
    consolidation_opportunities: list[dict[str, Any]]
    blanket_order_recommendations: list[dict[str, Any]]
    payment_term_optimizations: list[dict[str, Any]]
    volume_discount_opportunities: list[dict[str, Any]]
    estimated_savings: float
    summary: str


# ── Spend Analytics ─────────────────────────────────────────────────────────

class SpendRecordCreate(BaseModel):
    vendor_id: str
    po_id: Optional[str] = None
    invoice_number: Optional[str] = None
    amount: float
    currency: str = "USD"
    category: SpendCategory
    subcategory: Optional[str] = None
    unspsc_code: Optional[str] = None
    business_unit: Optional[str] = None
    cost_center: Optional[str] = None
    geography: Optional[str] = None
    is_contracted: bool = False
    is_preferred_vendor: bool = False
    transaction_date: datetime
    fiscal_year: Optional[int] = None
    fiscal_quarter: Optional[int] = None
    budget_amount: Optional[float] = None


class SpendAnalyticsRequest(BaseModel):
    fiscal_year: Optional[int] = None
    category: Optional[SpendCategory] = None
    business_unit: Optional[str] = None
    vendor_id: Optional[str] = None


class SpendAnalyticsResponse(BaseModel):
    total_spend: float
    spend_by_category: dict[str, float]
    spend_by_vendor: dict[str, float]
    spend_by_business_unit: dict[str, float]
    maverick_spend: float
    maverick_spend_pct: float
    tail_spend: float
    tail_spend_pct: float
    spend_under_management: float
    spend_under_management_pct: float
    savings_opportunities: list[dict[str, Any]]
    year_over_year: Optional[dict[str, Any]] = None


class PriceBenchmarkRequest(BaseModel):
    category: SpendCategory
    item_description: str
    current_price: float
    quantity: float
    unit: str = "each"
    geography: str = "US"


class PriceBenchmarkResponse(BaseModel):
    item_description: str
    current_price: float
    market_25th_percentile: float
    market_median: float
    market_75th_percentile: float
    should_cost: float
    price_position: str  # "below_market", "at_market", "above_market"
    savings_potential: float
    cost_breakdown: dict[str, float]
    recommendation: str


class RiskAssessmentRequest(BaseModel):
    vendor_id: str


class RiskAssessmentResponse(BaseModel):
    vendor_id: str
    vendor_name: str
    financial_risk: dict[str, Any]
    geopolitical_risk: dict[str, Any]
    concentration_risk: dict[str, Any]
    operational_risk: dict[str, Any]
    esg_risk: dict[str, Any]
    composite_risk_score: float
    risk_level: RiskLevel
    mitigation_recommendations: list[str]


class TCORequest(BaseModel):
    item_description: str
    acquisition_costs: dict[str, float]
    annual_operating_costs: dict[str, float]
    disposal_costs: dict[str, float]
    useful_life_years: int
    discount_rate: float = 0.08


class TCOResponse(BaseModel):
    item_description: str
    acquisition_total: float
    annual_operating_total: float
    disposal_total: float
    total_nominal_cost: float
    total_npv: float
    annualized_cost: float
    cost_breakdown: dict[str, Any]
    comparison_notes: Optional[str] = None


# ── Contract ────────────────────────────────────────────────────────────────

class ContractCreate(BaseModel):
    vendor_id: str
    title: str
    description: Optional[str] = None
    contract_type: Optional[str] = None
    category: Optional[SpendCategory] = None
    total_value: Optional[float] = None
    annual_value: Optional[float] = None
    currency: str = "USD"
    payment_terms: Optional[str] = None
    effective_date: datetime
    expiration_date: datetime
    auto_renewal: bool = False


class ContractResponse(BaseModel):
    id: str
    contract_number: str
    vendor_id: str
    title: str
    contract_type: Optional[str]
    category: Optional[SpendCategory]
    total_value: Optional[float]
    status: ContractStatus
    effective_date: datetime
    expiration_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True


# ── Audit ───────────────────────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id: str
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ── Agent Chat ──────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    conversation_history: list[ChatMessage] = []
    context: Optional[dict[str, Any]] = None


class ChatResponse(BaseModel):
    reply: str
    tool_calls: list[dict[str, Any]] = []
    data: Optional[dict[str, Any]] = None
