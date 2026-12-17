"""Shared test fixtures for the portfolio rebalancing agent test suite."""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock

import pytest

# Ensure backend is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


# ---------------------------------------------------------------------------
# Portfolio fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_holdings() -> List[Dict[str, Any]]:
    """A balanced 60/40 portfolio."""
    return [
        {"symbol": "SPY", "security_name": "S&P 500 ETF", "asset_class": "equity", "sector": "broad_market", "quantity": 200, "current_price": 450.0, "market_value": 90000, "cost_basis": 80000, "issuer": "SPY", "country": "US"},
        {"symbol": "QQQ", "security_name": "Nasdaq 100 ETF", "asset_class": "equity", "sector": "technology", "quantity": 100, "current_price": 380.0, "market_value": 38000, "cost_basis": 35000, "issuer": "QQQ", "country": "US"},
        {"symbol": "EFA", "security_name": "Intl Developed ETF", "asset_class": "equity", "sector": "international", "quantity": 300, "current_price": 75.0, "market_value": 22500, "cost_basis": 24000, "issuer": "EFA", "country": "US"},
        {"symbol": "AGG", "security_name": "US Aggregate Bond ETF", "asset_class": "fixed_income", "sector": "aggregate", "quantity": 500, "current_price": 100.0, "market_value": 50000, "cost_basis": 52000, "issuer": "AGG", "country": "US"},
        {"symbol": "TLT", "security_name": "20+ Year Treasury ETF", "asset_class": "fixed_income", "sector": "treasury", "quantity": 200, "current_price": 95.0, "market_value": 19000, "cost_basis": 22000, "issuer": "TLT", "country": "US"},
        {"symbol": "GLD", "security_name": "Gold ETF", "asset_class": "commodities", "sector": "precious_metals", "quantity": 50, "current_price": 185.0, "market_value": 9250, "cost_basis": 8000, "issuer": "GLD", "country": "US"},
        {"symbol": "VNQ", "security_name": "Real Estate ETF", "asset_class": "real_estate", "sector": "reit", "quantity": 100, "current_price": 82.0, "market_value": 8200, "cost_basis": 9000, "issuer": "VNQ", "country": "US"},
    ]


@pytest.fixture
def sample_total_value() -> float:
    return 236950.0


@pytest.fixture
def sample_target_allocations() -> List[Dict[str, Any]]:
    return [
        {"asset_class": "equity", "target_weight_pct": 60.0, "lower_band_pct": 55.0, "upper_band_pct": 65.0},
        {"asset_class": "fixed_income", "target_weight_pct": 30.0, "lower_band_pct": 25.0, "upper_band_pct": 35.0},
        {"asset_class": "commodities", "target_weight_pct": 5.0, "lower_band_pct": 2.0, "upper_band_pct": 8.0},
        {"asset_class": "real_estate", "target_weight_pct": 5.0, "lower_band_pct": 2.0, "upper_band_pct": 8.0},
    ]


@pytest.fixture
def sample_tax_lots():
    """Tax lots for testing."""
    from app.services.tax_optimizer import TaxLotInfo
    return [
        TaxLotInfo(id="lot1", symbol="SPY", acquisition_date=date(2023, 1, 15), quantity=100, cost_per_share=400.0, total_cost=40000, current_price=450.0, current_value=45000, unrealized_gain_loss=5000, is_long_term=True),
        TaxLotInfo(id="lot2", symbol="SPY", acquisition_date=date(2024, 6, 1), quantity=100, cost_per_share=480.0, total_cost=48000, current_price=450.0, current_value=45000, unrealized_gain_loss=-3000, is_long_term=False),
        TaxLotInfo(id="lot3", symbol="QQQ", acquisition_date=date(2023, 3, 10), quantity=50, cost_per_share=340.0, total_cost=17000, current_price=380.0, current_value=19000, unrealized_gain_loss=2000, is_long_term=True),
        TaxLotInfo(id="lot4", symbol="QQQ", acquisition_date=date(2024, 8, 15), quantity=50, cost_per_share=420.0, total_cost=21000, current_price=380.0, current_value=19000, unrealized_gain_loss=-2000, is_long_term=False),
        TaxLotInfo(id="lot5", symbol="EFA", acquisition_date=date(2024, 2, 1), quantity=300, cost_per_share=80.0, total_cost=24000, current_price=75.0, current_value=22500, unrealized_gain_loss=-1500, is_long_term=False),
        TaxLotInfo(id="lot6", symbol="AGG", acquisition_date=date(2022, 5, 1), quantity=500, cost_per_share=104.0, total_cost=52000, current_price=100.0, current_value=50000, unrealized_gain_loss=-2000, is_long_term=True),
        TaxLotInfo(id="lot7", symbol="TLT", acquisition_date=date(2023, 9, 1), quantity=200, cost_per_share=110.0, total_cost=22000, current_price=95.0, current_value=19000, unrealized_gain_loss=-3000, is_long_term=True),
        TaxLotInfo(id="lot8", symbol="GLD", acquisition_date=date(2023, 6, 1), quantity=50, cost_per_share=160.0, total_cost=8000, current_price=185.0, current_value=9250, unrealized_gain_loss=1250, is_long_term=True),
    ]


@pytest.fixture
def sample_portfolio_prices() -> List[float]:
    """252 days of synthetic portfolio prices."""
    import random
    random.seed(42)
    prices = [100000.0]
    for _ in range(252):
        ret = random.gauss(0.0003, 0.01)
        prices.append(prices[-1] * (1 + ret))
    return prices


@pytest.fixture
def sample_benchmark_prices() -> List[float]:
    """252 days of synthetic benchmark prices."""
    import random
    random.seed(99)
    prices = [100000.0]
    for _ in range(252):
        ret = random.gauss(0.0003, 0.009)
        prices.append(prices[-1] * (1 + ret))
    return prices


@pytest.fixture
def retirement_portfolio_holdings() -> List[Dict[str, Any]]:
    """60/40 retirement portfolio that drifted to ~68% equity after rally."""
    return [
        {"symbol": "VTI", "security_name": "Vanguard Total Stock", "asset_class": "equity", "sector": "broad_market", "market_value": 680000, "current_price": 230.0, "quantity": 2956, "issuer": "Vanguard"},
        {"symbol": "AGG", "security_name": "Aggregate Bond", "asset_class": "fixed_income", "sector": "aggregate", "market_value": 320000, "current_price": 100.0, "quantity": 3200, "issuer": "iShares"},
    ]


@pytest.fixture
def esg_portfolio_holdings() -> List[Dict[str, Any]]:
    """ESG portfolio with some violating securities."""
    return [
        {"symbol": "AAPL", "security_name": "Apple Inc", "asset_class": "equity", "sector": "technology", "market_value": 50000, "current_price": 175.0, "quantity": 285, "issuer": "Apple"},
        {"symbol": "XOM", "security_name": "Exxon Mobil", "asset_class": "equity", "sector": "energy", "market_value": 30000, "current_price": 100.0, "quantity": 300, "issuer": "Exxon"},
        {"symbol": "PM", "security_name": "Philip Morris", "asset_class": "equity", "sector": "consumer", "market_value": 20000, "current_price": 95.0, "quantity": 210, "issuer": "Philip Morris"},
        {"symbol": "LMT", "security_name": "Lockheed Martin", "asset_class": "equity", "sector": "defense", "market_value": 15000, "current_price": 450.0, "quantity": 33, "issuer": "Lockheed"},
        {"symbol": "AGG", "security_name": "Aggregate Bond", "asset_class": "fixed_income", "sector": "aggregate", "market_value": 85000, "current_price": 100.0, "quantity": 850, "issuer": "iShares"},
    ]
