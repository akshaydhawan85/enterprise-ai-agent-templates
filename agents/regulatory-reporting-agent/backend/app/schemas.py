"""Pydantic schemas for request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field

from .models import (
    AuditAction,
    FilingStatus,
    ReportStatus,
    ReportType,
    ScheduleFrequency,
    StressScenario,
    UserRole,
    ValidationCategory,
    ValidationSeverity,
)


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
    role: UserRole = UserRole.REGULATORY_ANALYST
    institution_id: Optional[uuid.UUID] = None


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    institution_id: Optional[uuid.UUID] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Institution
# ---------------------------------------------------------------------------

class InstitutionCreate(BaseModel):
    name: str
    rssd_id: Optional[str] = None
    lei: Optional[str] = None
    charter_type: Optional[str] = None
    total_assets: Optional[float] = None
    is_gsib: bool = False
    primary_regulator: Optional[str] = None


class InstitutionOut(BaseModel):
    id: uuid.UUID
    name: str
    rssd_id: Optional[str] = None
    lei: Optional[str] = None
    charter_type: Optional[str] = None
    total_assets: Optional[float] = None
    is_gsib: bool
    primary_regulator: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

class ReportCreate(BaseModel):
    report_type: ReportType
    institution_id: uuid.UUID
    reporting_period_start: datetime
    reporting_period_end: datetime
    data: Optional[dict[str, Any]] = None


class ReportUpdate(BaseModel):
    status: Optional[ReportStatus] = None
    data: Optional[dict[str, Any]] = None
    schedules: Optional[dict[str, Any]] = None
    narrative: Optional[str] = None


class ReportOut(BaseModel):
    id: uuid.UUID
    institution_id: uuid.UUID
    report_type: ReportType
    reporting_period_start: datetime
    reporting_period_end: datetime
    status: ReportStatus
    version: int
    data: Optional[dict[str, Any]] = None
    schedules: Optional[dict[str, Any]] = None
    derived_fields: Optional[dict[str, Any]] = None
    quality_score: Optional[float] = None
    narrative: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ReportGenerateRequest(BaseModel):
    report_type: ReportType
    institution_id: uuid.UUID
    reporting_period_end: datetime
    include_narrative: bool = True
    data_sources: Optional[dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Filing
# ---------------------------------------------------------------------------

class FilingCreate(BaseModel):
    report_id: uuid.UUID
    institution_id: uuid.UUID
    filing_type: str


class FilingUpdate(BaseModel):
    status: Optional[FilingStatus] = None
    amendment_reason: Optional[str] = None


class FilingOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    institution_id: uuid.UUID
    filing_type: str
    status: FilingStatus
    submission_id: Optional[str] = None
    submitted_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    rejected_reason: Optional[str] = None
    amendment_number: int
    amendment_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

class ValidationRuleResult(BaseModel):
    rule_id: str
    rule_name: str
    category: ValidationCategory
    severity: ValidationSeverity
    passed: bool
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    message: Optional[str] = None
    schedule_name: Optional[str] = None
    field_path: Optional[str] = None


class ValidationRunRequest(BaseModel):
    report_id: uuid.UUID
    categories: Optional[list[ValidationCategory]] = None


class ValidationRunResponse(BaseModel):
    report_id: uuid.UUID
    total_rules: int
    passed: int
    failed: int
    warnings: int
    quality_score: float
    results: list[ValidationRuleResult]


# ---------------------------------------------------------------------------
# Capital
# ---------------------------------------------------------------------------

class CapitalInput(BaseModel):
    common_stock: float = 0.0
    retained_earnings: float = 0.0
    aoci: float = 0.0
    goodwill: float = 0.0
    intangible_assets: float = 0.0
    deferred_tax_assets: float = 0.0
    preferred_stock_at1: float = 0.0
    subordinated_debt_at1: float = 0.0
    subordinated_debt_t2: float = 0.0
    loan_loss_reserves: float = 0.0
    total_rwa: float = 1.0
    total_exposure: float = 1.0
    government_bonds: float = 0.0
    bank_exposures: float = 0.0
    mortgage_exposures: float = 0.0
    corporate_exposures: float = 0.0
    subprime_exposures: float = 0.0
    other_assets: float = 0.0
    is_gsib: bool = False
    gsib_surcharge_pct: float = 0.0
    countercyclical_buffer_pct: float = 0.0
    stress_capital_buffer_pct: float = 2.5


class CapitalRatiosOut(BaseModel):
    cet1: float
    cet1_ratio: float
    additional_tier1: float
    tier1: float
    tier1_ratio: float
    tier2: float
    total_capital: float
    total_capital_ratio: float
    leverage_ratio: float
    rwa: float
    total_exposure: float
    cet1_minimum: float
    tier1_minimum: float
    total_capital_minimum: float
    capital_conservation_buffer: float
    countercyclical_buffer: float
    gsib_surcharge: float
    stress_capital_buffer: float
    total_buffer_requirement: float
    cet1_surplus_deficit: float
    tier1_surplus_deficit: float
    total_capital_surplus_deficit: float
    meets_minimum_requirements: bool
    meets_buffer_requirements: bool


# ---------------------------------------------------------------------------
# Liquidity
# ---------------------------------------------------------------------------

class LiquidityInput(BaseModel):
    # HQLA
    cash: float = 0.0
    central_bank_reserves: float = 0.0
    government_bonds: float = 0.0
    gse_bonds: float = 0.0
    aa_corporate_bonds: float = 0.0
    bbb_corporate_bonds: float = 0.0
    public_equities: float = 0.0
    rmbs: float = 0.0
    # Outflows
    retail_stable_deposits: float = 0.0
    retail_less_stable_deposits: float = 0.0
    wholesale_operational: float = 0.0
    wholesale_non_operational: float = 0.0
    committed_facilities_drawdown: float = 0.0
    other_outflows: float = 0.0
    # Inflows
    maturing_secured_lending: float = 0.0
    maturing_unsecured_receivables: float = 0.0
    other_inflows: float = 0.0
    # NSFR
    capital_nsfr: float = 0.0
    stable_retail_deposits_nsfr: float = 0.0
    less_stable_retail_deposits_nsfr: float = 0.0
    wholesale_funding_gt1yr: float = 0.0
    wholesale_funding_lt1yr: float = 0.0
    gov_bonds_lt1yr: float = 0.0
    unencumbered_equities: float = 0.0
    residential_mortgages: float = 0.0
    corporate_loans: float = 0.0
    other_assets_nsfr: float = 0.0
    off_balance_sheet_nsfr: float = 0.0


class LCROutput(BaseModel):
    hqla_level1: float
    hqla_level2a: float
    hqla_level2b: float
    hqla_level2_total: float
    hqla_level2_cap_applied: bool
    hqla_level2b_cap_applied: bool
    total_hqla: float
    total_outflows: float
    total_inflows: float
    inflow_cap_applied: bool
    net_cash_outflows: float
    lcr_ratio: float
    meets_minimum: bool


class NSFROutput(BaseModel):
    available_stable_funding: float
    required_stable_funding: float
    nsfr_ratio: float
    meets_minimum: bool
    asf_components: dict[str, float]
    rsf_components: dict[str, float]


class LiquidityOutput(BaseModel):
    lcr: LCROutput
    nsfr: NSFROutput


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

class CalendarDeadline(BaseModel):
    report_type: ReportType
    regulator: str
    frequency: ScheduleFrequency
    deadline: datetime
    days_remaining: int
    is_overdue: bool
    grace_period_days: int
    penalty_description: Optional[str] = None


class CalendarResponse(BaseModel):
    upcoming: list[CalendarDeadline]
    overdue: list[CalendarDeadline]
    total_upcoming: int
    total_overdue: int


# ---------------------------------------------------------------------------
# Stress Test
# ---------------------------------------------------------------------------

class StressTestRequest(BaseModel):
    report_id: uuid.UUID
    scenario: StressScenario
    custom_parameters: Optional[dict[str, Any]] = None
    projection_quarters: int = 9


class QuarterProjection(BaseModel):
    quarter: int
    gdp_growth: float
    unemployment: float
    losses: float
    ppnr: float
    cet1_ratio: float
    tier1_ratio: float
    total_capital_ratio: float


class StressTestResponse(BaseModel):
    scenario: StressScenario
    starting_capital: dict[str, float]
    ending_capital: dict[str, float]
    total_losses: float
    total_ppnr: float
    min_cet1_ratio: float
    min_tier1_ratio: float
    min_total_capital_ratio: float
    passes_minimum: bool
    quarter_projections: list[QuarterProjection]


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
    message: str
    conversation_id: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------

class AuditLogOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    action: AuditAction
    resource_type: str
    resource_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    model_config = {"from_attributes": True}


class AuditLogQuery(BaseModel):
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    action: Optional[AuditAction] = None
    user_id: Optional[uuid.UUID] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = 100
    offset: int = 0


# ---------------------------------------------------------------------------
# Period Comparison
# ---------------------------------------------------------------------------

class PeriodComparisonRequest(BaseModel):
    report_id_current: uuid.UUID
    report_id_prior: uuid.UUID


class VarianceItem(BaseModel):
    field: str
    schedule: str
    current_value: float
    prior_value: float
    absolute_change: float
    percentage_change: Optional[float] = None
    requires_explanation: bool = False


class PeriodComparisonResponse(BaseModel):
    current_period: str
    prior_period: str
    variances: list[VarianceItem]
    material_variances: int
    total_fields_compared: int
