"""Shared test fixtures for regulatory reporting agent tests."""

from __future__ import annotations

import sys
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import pytest

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.capital_calculator import CapitalCalculator, CapitalComponents
from app.services.liquidity_analyzer import LiquidityAnalyzer, LCRComponents, NSFRComponents
from app.services.data_validator import DataValidator
from app.services.report_generator import ReportGenerator
from app.services.filing_manager import FilingManager
from app.services.calendar_engine import CalendarEngine


@pytest.fixture
def capital_calculator():
    return CapitalCalculator()


@pytest.fixture
def liquidity_analyzer():
    return LiquidityAnalyzer()


@pytest.fixture
def data_validator():
    return DataValidator()


@pytest.fixture
def report_generator():
    return ReportGenerator()


@pytest.fixture
def filing_manager():
    return FilingManager()


@pytest.fixture
def calendar_engine():
    return CalendarEngine()


@pytest.fixture
def large_bank_data() -> dict[str, Any]:
    """Sample data for a $50B asset bank."""
    return {
        # Balance Sheet
        "cash_and_due": 5_000_000_000,
        "securities": 8_000_000_000,
        "fed_funds_sold": 500_000_000,
        "loans_and_leases": 30_000_000_000,
        "trading_assets": 1_500_000_000,
        "premises_equipment": 800_000_000,
        "other_real_estate": 200_000_000,
        "goodwill": 1_200_000_000,
        "intangible_assets": 300_000_000,
        "other_assets": 2_500_000_000,
        "total_assets": 50_000_000_000,
        # Liabilities
        "total_deposits": 35_000_000_000,
        "fed_funds_purchased": 2_000_000_000,
        "trading_liabilities": 500_000_000,
        "other_borrowed_money": 4_000_000_000,
        "subordinated_debt": 1_500_000_000,
        "other_liabilities": 1_000_000_000,
        "total_liabilities": 44_000_000_000,
        # Equity
        "common_stock": 1_000_000_000,
        "surplus": 2_000_000_000,
        "retained_earnings": 3_500_000_000,
        "aoci": -500_000_000,
        "total_equity": 6_000_000_000,
        # Income
        "interest_income": 2_000_000_000,
        "interest_expense": 800_000_000,
        "net_interest_income": 1_200_000_000,
        "non_interest_income": 350_000_000,
        "non_interest_expense": 900_000_000,
        "provision_for_loan_losses": 150_000_000,
        "income_tax_expense": 100_000_000,
        "net_income": 400_000_000,
        # Capital
        "preferred_stock_at1": 500_000_000,
        "subordinated_debt_at1": 0,
        "subordinated_debt_t2": 1_000_000_000,
        "allowance_loan_losses": 500_000_000,
        "deferred_tax_assets": 200_000_000,
        # Exposures
        "government_bonds_exposure": 8_000_000_000,
        "bank_exposure": 3_000_000_000,
        "mortgage_exposure": 10_000_000_000,
        "corporate_exposure": 20_000_000_000,
        "subprime_exposure": 500_000_000,
        "other_exposure": 3_000_000_000,
        "total_rwa": 30_350_000_000,
        "total_exposure": 55_000_000_000,
        # Loans detail
        "gross_loans": 30_500_000_000,
        "net_loans": 30_000_000_000,
        "non_performing_loans": 300_000_000,
        "construction_loans": 2_000_000_000,
        "residential_1_4_loans": 8_000_000_000,
        "commercial_re_loans": 5_000_000_000,
        "commercial_industrial_loans": 10_000_000_000,
        "credit_card_loans": 2_000_000_000,
        "auto_loans": 1_500_000_000,
        # Off-balance sheet
        "unused_commitments": 5_000_000_000,
        "standby_letters_of_credit": 1_000_000_000,
        "commercial_letters_of_credit": 200_000_000,
        "derivatives_notional": 10_000_000_000,
        "other_off_balance": 500_000_000,
        "total_off_balance_sheet": 16_700_000_000,
        # Ratios
        "average_earning_assets": 42_000_000_000,
        "average_total_assets": 49_000_000_000,
        # Flags
        "is_gsib": True,
        "gsib_surcharge_pct": 2.0,
        "countercyclical_buffer_pct": 0.0,
        "stress_capital_buffer_pct": 2.5,
    }


@pytest.fixture
def prior_period_data(large_bank_data) -> dict[str, Any]:
    """Prior period data with smaller values for trend testing."""
    prior = {k: v * 0.95 if isinstance(v, (int, float)) and v > 0 else v for k, v in large_bank_data.items()}
    prior["total_assets"] = 47_500_000_000
    prior["net_income"] = 380_000_000
    prior["total_equity"] = 5_700_000_000
    prior["total_liabilities"] = 41_800_000_000
    return prior


@pytest.fixture
def liquidity_data() -> dict[str, Any]:
    """Sample liquidity data."""
    return {
        "cash": 2_000_000_000,
        "central_bank_reserves": 3_000_000_000,
        "government_bonds": 5_000_000_000,
        "gse_bonds": 2_000_000_000,
        "aa_corporate_bonds": 1_000_000_000,
        "bbb_corporate_bonds": 500_000_000,
        "public_equities": 300_000_000,
        "rmbs": 200_000_000,
        "retail_stable_deposits": 10_000_000_000,
        "retail_less_stable_deposits": 5_000_000_000,
        "wholesale_operational": 3_000_000_000,
        "wholesale_non_operational": 2_000_000_000,
        "committed_facilities_drawdown": 1_000_000_000,
        "other_outflows": 500_000_000,
        "maturing_secured_lending": 1_000_000_000,
        "maturing_unsecured_receivables": 500_000_000,
        "other_inflows": 200_000_000,
        "capital_nsfr": 6_000_000_000,
        "stable_retail_deposits_nsfr": 15_000_000_000,
        "less_stable_retail_deposits_nsfr": 8_000_000_000,
        "wholesale_funding_gt1yr": 5_000_000_000,
        "wholesale_funding_lt1yr": 3_000_000_000,
        "gov_bonds_lt1yr": 3_000_000_000,
        "unencumbered_equities": 2_000_000_000,
        "residential_mortgages": 10_000_000_000,
        "corporate_loans": 15_000_000_000,
        "other_assets_nsfr": 2_000_000_000,
        "off_balance_sheet_nsfr": 5_000_000_000,
    }


@pytest.fixture
def capital_components() -> CapitalComponents:
    """Standard capital components for testing."""
    return CapitalComponents(
        common_stock=1_000_000_000,
        retained_earnings=3_500_000_000,
        aoci=-500_000_000,
        goodwill_deduction=1_200_000_000,
        intangible_deduction=300_000_000,
        dta_deduction=200_000_000,
        preferred_stock_at1=500_000_000,
        subordinated_debt_at1=0,
        subordinated_debt_t2=1_000_000_000,
        loan_loss_reserves=500_000_000,
        government_bonds=8_000_000_000,
        bank_exposures=3_000_000_000,
        mortgage_exposures=10_000_000_000,
        corporate_exposures=20_000_000_000,
        subprime_exposures=500_000_000,
        other_assets=3_000_000_000,
        total_exposure=55_000_000_000,
        is_gsib=True,
        gsib_surcharge_pct=2.0,
        countercyclical_buffer_pct=0.0,
        stress_capital_buffer_pct=2.5,
    )


@pytest.fixture
def stress_test_capital_data() -> dict[str, Any]:
    """Capital data for stress testing."""
    return {
        "common_stock": 1_000_000_000,
        "retained_earnings": 3_500_000_000,
        "aoci": -500_000_000,
        "goodwill": 1_200_000_000,
        "intangible_assets": 300_000_000,
        "deferred_tax_assets": 200_000_000,
        "preferred_stock_at1": 500_000_000,
        "subordinated_debt_t2": 1_000_000_000,
        "loan_loss_reserves": 500_000_000,
        "total_rwa": 30_000_000_000,
        "total_exposure": 55_000_000_000,
        "total_loans": 30_000_000_000,
        "base_annual_loss_rate": 0.005,
        "annual_ppnr": 1_000_000_000,
    }


@pytest.fixture
def xbrl_data() -> dict[str, Any]:
    """Sample XBRL data for validation testing."""
    return {
        "context": {"id": "current_period"},
        "entity_id": "1234567",
        "period_end": "2026-12-31",
        "taxonomy_namespace": "http://www.ffiec.gov/xbrl/taxonomy/2024",
        "facts": [
            {"concept": "TotalAssets", "context_ref": "current_period", "value": 50000000000},
            {"concept": "TotalLiabilities", "context_ref": "current_period", "value": 44000000000},
        ],
        "valid_dimensions": {"ConsolidatedEntity", "ReportingCurrency"},
        "calculation_linkbase": {
            "TotalAssets": [
                {"concept": "CashAndDue", "weight": 1},
                {"concept": "Securities", "weight": 1},
            ]
        },
        "values": {
            "TotalAssets": 50000000000,
            "CashAndDue": 5000000000,
            "Securities": 8000000000,
        },
    }
