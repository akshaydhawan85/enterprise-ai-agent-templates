"""
Credit Underwriting Agent — Pydantic Models and Enums
All data transfer objects for the credit underwriting system.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# -- Enums -------------------------------------------------------------------

class LoanType(str, Enum):
    TERM_LOAN = "term_loan"
    REVOLVING_CREDIT = "revolving_credit"
    COMMERCIAL_MORTGAGE = "commercial_mortgage"
    EQUIPMENT_FINANCE = "equipment_finance"
    CONSTRUCTION = "construction"
    SBA = "sba"
    BRIDGE_LOAN = "bridge_loan"
    LETTERS_OF_CREDIT = "letters_of_credit"


class RiskRating(str, Enum):
    EXCELLENT = "excellent"       # 85-100: minimal risk
    GOOD = "good"                 # 70-84: low risk
    ACCEPTABLE = "acceptable"     # 55-69: moderate risk
    WATCHLIST = "watchlist"       # 40-54: elevated risk
    SUBSTANDARD = "substandard"   # 25-39: high risk
    DOUBTFUL = "doubtful"         # 10-24: very high risk
    LOSS = "loss"                 # 0-9: expected loss


class DecisionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    CONDITIONALLY_APPROVED = "conditionally_approved"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"


class ApplicationStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    ANALYSIS_COMPLETE = "analysis_complete"
    DECISION_PENDING = "decision_pending"
    APPROVED = "approved"
    DECLINED = "declined"
    CLOSED = "closed"


class ApprovalLevel(str, Enum):
    AUTO = "auto"               # < $1M
    VP = "vp"                   # $1M - $10M
    SVP = "svp"                 # $10M - $50M
    COMMITTEE = "committee"     # > $50M


class CovenantType(str, Enum):
    FINANCIAL = "financial"
    REPORTING = "reporting"
    AFFIRMATIVE = "affirmative"
    NEGATIVE = "negative"


# -- Financial Statement Models -----------------------------------------------

class IncomeStatement(BaseModel):
    """Annual income statement data."""
    period_end: date
    revenue: float = Field(description="Total revenue / net sales")
    cost_of_goods_sold: float = Field(default=0.0, description="COGS")
    gross_profit: float = Field(default=0.0)
    operating_expenses: float = Field(default=0.0)
    ebitda: float = Field(default=0.0, description="Earnings before interest, taxes, depreciation, amortization")
    depreciation_amortization: float = Field(default=0.0)
    ebit: float = Field(default=0.0, description="Operating income / EBIT")
    interest_expense: float = Field(default=0.0)
    pre_tax_income: float = Field(default=0.0)
    tax_expense: float = Field(default=0.0)
    net_income: float = Field(default=0.0)


class BalanceSheet(BaseModel):
    """Balance sheet data at a point in time."""
    as_of_date: date
    cash_and_equivalents: float = Field(default=0.0)
    accounts_receivable: float = Field(default=0.0)
    inventory: float = Field(default=0.0)
    other_current_assets: float = Field(default=0.0)
    total_current_assets: float = Field(default=0.0)
    property_plant_equipment: float = Field(default=0.0)
    intangible_assets: float = Field(default=0.0)
    other_long_term_assets: float = Field(default=0.0)
    total_assets: float = Field(default=0.0)
    accounts_payable: float = Field(default=0.0)
    short_term_debt: float = Field(default=0.0)
    current_portion_ltdp: float = Field(default=0.0)
    other_current_liabilities: float = Field(default=0.0)
    total_current_liabilities: float = Field(default=0.0)
    long_term_debt: float = Field(default=0.0)
    other_long_term_liabilities: float = Field(default=0.0)
    total_liabilities: float = Field(default=0.0)
    total_equity: float = Field(default=0.0)
    total_liabilities_and_equity: float = Field(default=0.0)


class CashFlowStatement(BaseModel):
    """Cash flow statement data."""
    period_end: date
    net_income: float = Field(default=0.0)
    depreciation_amortization: float = Field(default=0.0)
    changes_in_working_capital: float = Field(default=0.0)
    operating_cash_flow: float = Field(default=0.0)
    capital_expenditures: float = Field(default=0.0)
    acquisitions: float = Field(default=0.0)
    investing_cash_flow: float = Field(default=0.0)
    debt_issued: float = Field(default=0.0)
    debt_repaid: float = Field(default=0.0)
    dividends_paid: float = Field(default=0.0)
    financing_cash_flow: float = Field(default=0.0)
    net_change_in_cash: float = Field(default=0.0)
    free_cash_flow: float = Field(default=0.0)


class FinancialStatement(BaseModel):
    """Complete financial statements for a single period."""
    fiscal_year: int
    income_statement: IncomeStatement
    balance_sheet: BalanceSheet
    cash_flow: CashFlowStatement


# -- Credit Bureau Models ----------------------------------------------------

class CreditReport(BaseModel):
    """Credit bureau report data."""
    bureau: str = Field(description="experian, equifax, transunion")
    report_date: date = Field(default_factory=date.today)
    business_name: str
    duns_number: Optional[str] = None
    credit_score: int = Field(ge=0, le=100, description="Business credit score 0-100")
    payment_index: int = Field(default=80, ge=0, le=100, description="Payment behavior score")
    years_in_business: int = Field(default=0)
    annual_revenue: float = Field(default=0.0)
    number_of_employees: int = Field(default=0)
    trade_lines: int = Field(default=0, description="Number of trade references")
    delinquencies_30: int = Field(default=0)
    delinquencies_60: int = Field(default=0)
    delinquencies_90_plus: int = Field(default=0)
    bankruptcies: int = Field(default=0)
    liens: int = Field(default=0)
    judgments: int = Field(default=0)
    collections: int = Field(default=0)
    inquiries_12m: int = Field(default=0, description="Credit inquiries in last 12 months")
    total_outstanding_debt: float = Field(default=0.0)
    available_credit: float = Field(default=0.0)
    utilization_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    payment_history_summary: str = Field(default="")
    risk_indicators: list[str] = Field(default_factory=list)


# -- Financial Ratios -------------------------------------------------------

class FinancialRatios(BaseModel):
    """Computed financial ratios for a single period."""
    fiscal_year: int
    # Liquidity
    current_ratio: float = Field(default=0.0, description="Current Assets / Current Liabilities")
    quick_ratio: float = Field(default=0.0, description="(Current Assets - Inventory) / Current Liabilities")
    working_capital: float = Field(default=0.0, description="Current Assets - Current Liabilities")
    # Leverage
    debt_to_equity: float = Field(default=0.0, description="Total Debt / Total Equity")
    leverage_ratio: float = Field(default=0.0, description="Total Liabilities / Total Equity")
    debt_to_assets: float = Field(default=0.0, description="Total Liabilities / Total Assets")
    # Coverage
    interest_coverage: float = Field(default=0.0, description="EBIT / Interest Expense")
    dscr: float = Field(default=0.0, description="Debt Service Coverage Ratio: EBITDA / Total Debt Service")
    # Efficiency
    dso: float = Field(default=0.0, description="Days Sales Outstanding: (AR / Revenue) * 365")
    inventory_turnover: float = Field(default=0.0, description="COGS / Average Inventory")
    asset_turnover: float = Field(default=0.0, description="Revenue / Total Assets")
    # Profitability
    gross_margin: float = Field(default=0.0, description="Gross Profit / Revenue")
    operating_margin: float = Field(default=0.0, description="EBIT / Revenue")
    net_margin: float = Field(default=0.0, description="Net Income / Revenue")
    roe: float = Field(default=0.0, description="Return on Equity: Net Income / Total Equity")
    roa: float = Field(default=0.0, description="Return on Assets: Net Income / Total Assets")
    ebitda_margin: float = Field(default=0.0, description="EBITDA / Revenue")


class RatioTrend(BaseModel):
    """Year-over-year ratio comparison with trend indicators."""
    ratio_name: str
    current_value: float
    prior_value: Optional[float] = None
    change_pct: Optional[float] = None
    trend: str = Field(default="stable", description="improving, stable, deteriorating")
    assessment: str = Field(default="", description="Brief narrative assessment")


# -- Scorecard ---------------------------------------------------------------

class ScorecardFactor(BaseModel):
    """A single factor in the 5C's credit scorecard."""
    factor: str = Field(description="character, capacity, capital, collateral, conditions")
    score: int = Field(ge=0, le=100)
    weight: float = Field(ge=0.0, le=1.0)
    weighted_score: float = Field(default=0.0)
    sub_factors: list[dict[str, Any]] = Field(default_factory=list)
    narrative: str = Field(default="")


class CreditScorecard(BaseModel):
    """5C's credit scorecard: Character, Capacity, Capital, Collateral, Conditions."""
    overall_score: int = Field(ge=0, le=100)
    risk_rating: RiskRating
    factors: list[ScorecardFactor] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    mitigants: list[str] = Field(default_factory=list)
    recommended_action: str = Field(default="")


# -- Stress Test -------------------------------------------------------------

class StressScenario(BaseModel):
    """A single stress test scenario result."""
    scenario_name: str
    scenario_type: str = Field(description="revenue_decline or rate_shock")
    parameter: float = Field(description="e.g., -0.20 for 20% decline, 200 for +200bps")
    stressed_revenue: Optional[float] = None
    stressed_ebitda: Optional[float] = None
    stressed_dscr: float = Field(default=0.0)
    stressed_interest_expense: Optional[float] = None
    passes_minimum_dscr: bool = Field(default=False)
    impact_summary: str = Field(default="")


class StressTestResult(BaseModel):
    """Complete stress test results."""
    application_id: str
    base_case_dscr: float
    scenarios: list[StressScenario] = Field(default_factory=list)
    worst_case_dscr: float = Field(default=0.0)
    passes_all_scenarios: bool = Field(default=False)
    overall_assessment: str = Field(default="")


# -- Covenants ---------------------------------------------------------------

class Covenant(BaseModel):
    """A loan covenant requirement."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    covenant_type: CovenantType
    name: str
    description: str
    threshold_value: Optional[float] = None
    threshold_operator: str = Field(default=">=", description=">=, <=, >, <, ==")
    frequency: str = Field(default="quarterly", description="monthly, quarterly, annual")
    cure_period_days: int = Field(default=30)
    is_mandatory: bool = Field(default=True)


class CovenantPackage(BaseModel):
    """Complete covenant package for a loan."""
    application_id: str
    risk_rating: RiskRating
    covenants: list[Covenant] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    notes: list[str] = Field(default_factory=list)


# -- Industry Benchmark ------------------------------------------------------

class IndustryBenchmark(BaseModel):
    """Industry median financial ratios."""
    sic_code: str
    naics_code: Optional[str] = None
    industry_name: str
    sample_size: int = Field(default=0)
    median_current_ratio: float = Field(default=0.0)
    median_quick_ratio: float = Field(default=0.0)
    median_debt_to_equity: float = Field(default=0.0)
    median_interest_coverage: float = Field(default=0.0)
    median_dscr: float = Field(default=0.0)
    median_gross_margin: float = Field(default=0.0)
    median_operating_margin: float = Field(default=0.0)
    median_net_margin: float = Field(default=0.0)
    median_roe: float = Field(default=0.0)
    median_roa: float = Field(default=0.0)
    median_dso: float = Field(default=0.0)
    median_asset_turnover: float = Field(default=0.0)
    default_rate_pct: float = Field(default=0.0, description="Historical annual default rate")


class BenchmarkComparison(BaseModel):
    """Comparison of a borrower's ratios to industry medians."""
    ratio_name: str
    borrower_value: float
    industry_median: float
    percentile_estimate: int = Field(ge=0, le=100)
    assessment: str = Field(default="", description="above_median, at_median, below_median, significantly_below")


# -- Concentration -----------------------------------------------------------

class ConcentrationEntry(BaseModel):
    """A single concentration metric."""
    category: str = Field(description="industry, geography, borrower")
    name: str
    exposure_amount: float
    exposure_pct: float = Field(ge=0.0, le=100.0)
    limit_pct: float
    within_limit: bool = Field(default=True)
    breach_amount: Optional[float] = None


class PortfolioConcentration(BaseModel):
    """Portfolio concentration report."""
    total_portfolio_exposure: float
    report_date: date = Field(default_factory=date.today)
    industry_concentrations: list[ConcentrationEntry] = Field(default_factory=list)
    geography_concentrations: list[ConcentrationEntry] = Field(default_factory=list)
    borrower_concentrations: list[ConcentrationEntry] = Field(default_factory=list)
    breaches: list[ConcentrationEntry] = Field(default_factory=list)
    overall_assessment: str = Field(default="")


# -- Core Application Models -------------------------------------------------

class Borrower(BaseModel):
    """Borrower / applicant entity."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    legal_name: str = Field(..., min_length=2, max_length=300)
    dba_name: Optional[str] = None
    ein: Optional[str] = Field(None, description="Employer Identification Number")
    duns_number: Optional[str] = None
    sic_code: Optional[str] = None
    naics_code: Optional[str] = None
    industry: Optional[str] = None
    state: Optional[str] = None
    country: str = Field(default="US")
    years_in_business: Optional[int] = None
    annual_revenue: Optional[float] = None
    number_of_employees: Optional[int] = None
    management_experience_years: Optional[int] = None
    public_company: bool = Field(default=False)
    guarantor_name: Optional[str] = None
    guarantor_net_worth: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class LoanApplication(BaseModel):
    """Loan application submitted for underwriting."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    borrower: Borrower
    loan_type: LoanType
    requested_amount: float = Field(gt=0)
    proposed_rate: Optional[float] = Field(None, description="Annual interest rate as decimal, e.g. 0.065")
    proposed_term_months: Optional[int] = None
    purpose: str = Field(default="", description="Loan purpose description")
    collateral_type: Optional[str] = None
    collateral_value: Optional[float] = None
    ltv_ratio: Optional[float] = Field(None, description="Loan-to-value ratio")
    status: ApplicationStatus = ApplicationStatus.DRAFT
    assigned_analyst: Optional[str] = None
    financial_statements: list[FinancialStatement] = Field(default_factory=list)
    credit_reports: list[CreditReport] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None


# -- Analysis ---------------------------------------------------------------

class UnderwritingAnalysis(BaseModel):
    """Complete underwriting analysis results."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    application_id: str
    financial_ratios: list[FinancialRatios] = Field(default_factory=list)
    ratio_trends: list[RatioTrend] = Field(default_factory=list)
    scorecard: Optional[CreditScorecard] = None
    stress_test: Optional[StressTestResult] = None
    industry_comparison: list[BenchmarkComparison] = Field(default_factory=list)
    covenant_package: Optional[CovenantPackage] = None
    credit_report_summary: Optional[dict[str, Any]] = None
    agent_narrative: Optional[str] = None
    risk_rating: Optional[RiskRating] = None
    recommended_decision: Optional[str] = None
    approval_level: Optional[ApprovalLevel] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None


# -- Decision ---------------------------------------------------------------

class CreditDecision(BaseModel):
    """Credit decision on a loan application."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    application_id: str
    analysis_id: Optional[str] = None
    status: DecisionStatus = DecisionStatus.PENDING
    risk_rating: Optional[RiskRating] = None
    approved_amount: Optional[float] = None
    approved_rate: Optional[float] = None
    approved_term_months: Optional[int] = None
    conditions: list[str] = Field(default_factory=list, description="Conditions for approval")
    decline_reasons: list[str] = Field(default_factory=list)
    approval_level: Optional[ApprovalLevel] = None
    decided_by: Optional[str] = None
    approved_by: Optional[str] = None
    committee_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    decided_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None


# -- Audit ------------------------------------------------------------------

class AuditEntry(BaseModel):
    """Immutable hash-chained audit log entry."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    entity_type: str = Field(description="application, analysis, decision, covenant, borrower")
    entity_id: str
    action: str = Field(description="created, updated, status_changed, approved, declined, analyzed")
    actor: str
    previous_state: Optional[dict[str, Any]] = None
    new_state: Optional[dict[str, Any]] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    previous_hash: Optional[str] = None
    entry_hash: Optional[str] = None


# -- Request/Response Models -------------------------------------------------

class ApplicationCreateRequest(BaseModel):
    """Request to create a loan application."""
    legal_name: str = Field(..., min_length=2, max_length=300)
    dba_name: Optional[str] = None
    ein: Optional[str] = None
    duns_number: Optional[str] = None
    sic_code: Optional[str] = None
    naics_code: Optional[str] = None
    industry: Optional[str] = None
    state: Optional[str] = None
    country: str = "US"
    years_in_business: Optional[int] = None
    annual_revenue: Optional[float] = None
    number_of_employees: Optional[int] = None
    management_experience_years: Optional[int] = None
    guarantor_name: Optional[str] = None
    guarantor_net_worth: Optional[float] = None
    loan_type: LoanType
    requested_amount: float = Field(gt=0)
    proposed_rate: Optional[float] = None
    proposed_term_months: Optional[int] = None
    purpose: str = ""
    collateral_type: Optional[str] = None
    collateral_value: Optional[float] = None


class DecisionCreateRequest(BaseModel):
    """Request to create a credit decision."""
    application_id: str
    status: DecisionStatus
    risk_rating: Optional[RiskRating] = None
    approved_amount: Optional[float] = None
    approved_rate: Optional[float] = None
    approved_term_months: Optional[int] = None
    conditions: list[str] = Field(default_factory=list)
    decline_reasons: list[str] = Field(default_factory=list)
    decided_by: str = "system"


class DecisionApproveRequest(BaseModel):
    """Request to approve a credit decision (credit committee)."""
    approved_by: str
    committee_notes: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    database: str
    redis: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
