"""
Credit Underwriting Agent — Test Fixtures
Shared fixtures for all test modules: database cleanup, sample data factories,
mock Bedrock client, and async HTTP test client.
"""

from __future__ import annotations

import sys
import os
import uuid
from datetime import date, datetime
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Ensure project root is on sys.path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from integrations.underwriting_db import db
from models.schemas import (
    ApplicationStatus,
    BalanceSheet,
    Borrower,
    CashFlowStatement,
    CreditReport,
    DecisionStatus,
    FinancialStatement,
    IncomeStatement,
    LoanApplication,
    LoanType,
    RiskRating,
)

# ---------------------------------------------------------------------------
# Pytest-asyncio configuration
# ---------------------------------------------------------------------------

pytest_plugins = []


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')")
    config.addinivalue_line("markers", "integration: marks integration tests")


# ---------------------------------------------------------------------------
# Auto-cleanup: reset in-memory DB before every test
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def clean_db():
    """Reset the in-memory database before each test."""
    db.borrowers.clear()
    db.applications.clear()
    db.analyses.clear()
    db.decisions.clear()
    db.covenant_packages.clear()
    db.audit_entries.clear()
    yield
    # Post-test cleanup
    db.borrowers.clear()
    db.applications.clear()
    db.analyses.clear()
    db.decisions.clear()
    db.covenant_packages.clear()
    db.audit_entries.clear()


# ---------------------------------------------------------------------------
# Sample Borrower factory
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_borrower() -> Borrower:
    """A healthy mid-market manufacturing borrower."""
    return Borrower(
        legal_name="Acme Manufacturing",
        dba_name="Acme Mfg",
        ein="12-3456789",
        duns_number="DUN-00000078",
        sic_code="3500",
        naics_code="333",
        industry="Industrial Machinery & Equipment",
        state="OH",
        country="US",
        years_in_business=25,
        annual_revenue=45_000_000,
        number_of_employees=220,
        management_experience_years=15,
        guarantor_name="John Smith",
        guarantor_net_worth=3_000_000,
    )


@pytest.fixture
def distressed_borrower() -> Borrower:
    """A financially distressed construction borrower."""
    return Borrower(
        legal_name="Cornerstone Builders",
        sic_code="1500",
        naics_code="236",
        industry="construction",
        state="FL",
        country="US",
        years_in_business=5,
        annual_revenue=6_000_000,
        number_of_employees=30,
        management_experience_years=3,
    )


# ---------------------------------------------------------------------------
# Sample LoanApplication factory
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_application(sample_borrower: Borrower) -> LoanApplication:
    """A standard term loan application for $5M."""
    return LoanApplication(
        borrower=sample_borrower,
        loan_type=LoanType.TERM_LOAN,
        requested_amount=5_000_000,
        proposed_rate=0.065,
        proposed_term_months=60,
        purpose="Equipment purchase for plant expansion",
        collateral_type="equipment",
        collateral_value=6_500_000,
        status=ApplicationStatus.SUBMITTED,
        submitted_at=datetime.utcnow(),
    )


@pytest.fixture
def large_application(sample_borrower: Borrower) -> LoanApplication:
    """A large $25M commercial mortgage requiring SVP approval."""
    return LoanApplication(
        borrower=sample_borrower,
        loan_type=LoanType.COMMERCIAL_MORTGAGE,
        requested_amount=25_000_000,
        proposed_rate=0.055,
        proposed_term_months=240,
        purpose="Headquarters acquisition",
        collateral_type="real_estate_commercial",
        collateral_value=35_000_000,
        status=ApplicationStatus.SUBMITTED,
        submitted_at=datetime.utcnow(),
    )


@pytest.fixture
def small_application(sample_borrower: Borrower) -> LoanApplication:
    """A small $500K loan eligible for auto-approval."""
    return LoanApplication(
        borrower=sample_borrower,
        loan_type=LoanType.REVOLVING_CREDIT,
        requested_amount=500_000,
        proposed_rate=0.075,
        proposed_term_months=12,
        purpose="Working capital",
        status=ApplicationStatus.SUBMITTED,
        submitted_at=datetime.utcnow(),
    )


@pytest.fixture
def distressed_application(distressed_borrower: Borrower) -> LoanApplication:
    """A high-risk application from a distressed borrower."""
    return LoanApplication(
        borrower=distressed_borrower,
        loan_type=LoanType.CONSTRUCTION,
        requested_amount=2_000_000,
        proposed_rate=0.085,
        proposed_term_months=36,
        purpose="Speculative real estate development",
        status=ApplicationStatus.SUBMITTED,
        submitted_at=datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Sample Financial Statement factory
# ---------------------------------------------------------------------------

def _make_financial_statement(year: int, revenue: float, healthy: bool = True) -> FinancialStatement:
    """Build a single FinancialStatement with configurable health profile."""
    cogs = revenue * (0.65 if healthy else 0.75)
    gross_profit = revenue - cogs
    opex = revenue * (0.18 if healthy else 0.20)
    da = revenue * 0.06
    ebitda = gross_profit - opex + da
    ebit = ebitda - da
    interest = revenue * 0.02 if healthy else revenue * 0.06
    pre_tax = ebit - interest
    tax = max(0, pre_tax * 0.25)
    net_income = pre_tax - tax

    cash = revenue * 0.07
    ar = revenue * 0.15
    inventory = cogs * 0.10
    total_ca = cash + ar + inventory + revenue * 0.02
    ppe = revenue * 0.40
    total_assets = total_ca + ppe + revenue * 0.07
    ap = cogs * 0.08
    std = revenue * 0.02
    cpltd = revenue * 0.03
    total_cl = ap + std + cpltd + revenue * 0.04
    ltd = revenue * 0.20 if healthy else revenue * 0.50
    total_liabilities = total_cl + ltd + revenue * 0.02
    equity = total_assets - total_liabilities

    return FinancialStatement(
        fiscal_year=year,
        income_statement=IncomeStatement(
            period_end=date(year, 12, 31),
            revenue=revenue,
            cost_of_goods_sold=cogs,
            gross_profit=gross_profit,
            operating_expenses=opex,
            ebitda=ebitda,
            depreciation_amortization=da,
            ebit=ebit,
            interest_expense=interest,
            pre_tax_income=pre_tax,
            tax_expense=tax,
            net_income=net_income,
        ),
        balance_sheet=BalanceSheet(
            as_of_date=date(year, 12, 31),
            cash_and_equivalents=cash,
            accounts_receivable=ar,
            inventory=inventory,
            other_current_assets=revenue * 0.02,
            total_current_assets=total_ca,
            property_plant_equipment=ppe,
            intangible_assets=revenue * 0.05,
            other_long_term_assets=revenue * 0.02,
            total_assets=total_assets,
            accounts_payable=ap,
            short_term_debt=std,
            current_portion_ltdp=cpltd,
            other_current_liabilities=revenue * 0.04,
            total_current_liabilities=total_cl,
            long_term_debt=ltd,
            other_long_term_liabilities=revenue * 0.02,
            total_liabilities=total_liabilities,
            total_equity=equity,
            total_liabilities_and_equity=total_assets,
        ),
        cash_flow=CashFlowStatement(
            period_end=date(year, 12, 31),
            net_income=net_income,
            depreciation_amortization=da,
            changes_in_working_capital=-revenue * 0.01,
            operating_cash_flow=net_income + da - revenue * 0.01,
            capital_expenditures=-revenue * 0.06,
            acquisitions=0,
            investing_cash_flow=-revenue * 0.06,
            debt_issued=0,
            debt_repaid=-cpltd,
            dividends_paid=-revenue * 0.02,
            financing_cash_flow=-cpltd - revenue * 0.02,
            net_change_in_cash=0,
            free_cash_flow=net_income + da - revenue * 0.01 - revenue * 0.06,
        ),
    )


@pytest.fixture
def healthy_statements() -> list[FinancialStatement]:
    """Three years of healthy financial statements."""
    return [
        _make_financial_statement(2023, 45_000_000, healthy=True),
        _make_financial_statement(2022, 42_000_000, healthy=True),
        _make_financial_statement(2021, 38_000_000, healthy=True),
    ]


@pytest.fixture
def distressed_statements() -> list[FinancialStatement]:
    """Three years of distressed financial statements."""
    return [
        _make_financial_statement(2023, 6_000_000, healthy=False),
        _make_financial_statement(2022, 7_500_000, healthy=False),
        _make_financial_statement(2021, 8_200_000, healthy=False),
    ]


@pytest.fixture
def single_statement() -> FinancialStatement:
    """One year of healthy financials for simple tests."""
    return _make_financial_statement(2023, 45_000_000, healthy=True)


# ---------------------------------------------------------------------------
# Sample Credit Report factory
# ---------------------------------------------------------------------------

@pytest.fixture
def good_credit_report() -> CreditReport:
    """A strong credit report."""
    return CreditReport(
        bureau="experian",
        report_date=date.today(),
        business_name="Acme Manufacturing",
        credit_score=78,
        payment_index=85,
        years_in_business=25,
        annual_revenue=45_000_000,
        number_of_employees=220,
        trade_lines=18,
        delinquencies_30=1,
        delinquencies_60=0,
        delinquencies_90_plus=0,
        bankruptcies=0,
        liens=0,
        judgments=0,
        collections=0,
        inquiries_12m=2,
        total_outstanding_debt=12_000_000,
        available_credit=5_000_000,
        utilization_pct=58.0,
        risk_indicators=[],
    )


@pytest.fixture
def poor_credit_report() -> CreditReport:
    """A distressed credit report."""
    return CreditReport(
        bureau="experian",
        report_date=date.today(),
        business_name="Cornerstone Builders",
        credit_score=42,
        payment_index=55,
        years_in_business=5,
        annual_revenue=6_000_000,
        number_of_employees=30,
        trade_lines=6,
        delinquencies_30=5,
        delinquencies_60=3,
        delinquencies_90_plus=2,
        bankruptcies=0,
        liens=2,
        judgments=1,
        collections=1,
        inquiries_12m=8,
        total_outstanding_debt=4_500_000,
        available_credit=500_000,
        utilization_pct=88.0,
        risk_indicators=["Frequent late payments", "Active liens", "Judgment on record"],
    )


# ---------------------------------------------------------------------------
# Application with financial data pre-loaded
# ---------------------------------------------------------------------------

@pytest.fixture
def funded_application(
    sample_application: LoanApplication,
    healthy_statements: list[FinancialStatement],
    good_credit_report: CreditReport,
) -> LoanApplication:
    """An application with financial statements and credit reports loaded."""
    sample_application.financial_statements = healthy_statements
    sample_application.credit_reports = [good_credit_report]
    sample_application.ltv_ratio = (
        sample_application.requested_amount / sample_application.collateral_value
        if sample_application.collateral_value
        else None
    )
    return sample_application


@pytest.fixture
def distressed_funded_application(
    distressed_application: LoanApplication,
    distressed_statements: list[FinancialStatement],
    poor_credit_report: CreditReport,
) -> LoanApplication:
    """A distressed application with financial data loaded."""
    distressed_application.financial_statements = distressed_statements
    distressed_application.credit_reports = [poor_credit_report]
    return distressed_application


# ---------------------------------------------------------------------------
# Mock Bedrock client
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_bedrock():
    """Patch the Bedrock client so orchestrator falls back to mock mode."""
    with patch("agent.orchestrator.boto3") as mock_boto:
        mock_boto.client.side_effect = Exception("Mock: Bedrock unavailable")
        yield mock_boto


# ---------------------------------------------------------------------------
# Async HTTP test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """HTTPX async client bound to the FastAPI app."""
    from main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
