"""Tests for scenario modeling -- 18 tests."""

import pytest
from app.tools.model_scenario import (
    handle_model_scenario,
    _model_rate_shock,
    _model_sector_rotation,
    _model_market_drawdown,
    _model_custom,
)


def _holdings():
    return [
        {"symbol": "SPY", "asset_class": "equity", "sector": "broad", "market_value": 60000, "current_price": 450.0},
        {"symbol": "AGG", "asset_class": "fixed_income", "sector": "bonds", "market_value": 30000, "current_price": 100.0, "duration": 5.0},
        {"symbol": "GLD", "asset_class": "commodities", "sector": "metals", "market_value": 5000, "current_price": 185.0},
        {"symbol": "VNQ", "asset_class": "real_estate", "sector": "reit", "market_value": 5000, "current_price": 82.0},
    ]


class TestRateShock:
    def test_positive_rate_shock_hurts_bonds(self):
        result = _model_rate_shock(_holdings(), 100000, {"rate_change_bps": 100})
        bond_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "AGG")
        assert bond_impact["change_pct"] < 0

    def test_negative_rate_shock_helps_bonds(self):
        result = _model_rate_shock(_holdings(), 100000, {"rate_change_bps": -100})
        bond_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "AGG")
        assert bond_impact["change_pct"] > 0

    def test_zero_rate_change(self):
        result = _model_rate_shock(_holdings(), 100000, {"rate_change_bps": 0})
        assert result["projected_change_pct"] == pytest.approx(0, abs=0.5)

    def test_large_rate_shock(self):
        result = _model_rate_shock(_holdings(), 100000, {"rate_change_bps": 300})
        assert result["projected_value"] < 100000

    def test_impact_by_holding_count(self):
        result = _model_rate_shock(_holdings(), 100000, {"rate_change_bps": 100})
        assert len(result["impact_by_holding"]) == 4


class TestSectorRotation:
    def test_positive_sector_impact(self):
        result = _model_sector_rotation(_holdings(), 100000, {"sector_impacts": {"broad": 0.10}})
        equity_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "SPY")
        assert equity_impact["change_pct"] == 10.0

    def test_negative_sector_impact(self):
        result = _model_sector_rotation(_holdings(), 100000, {"sector_impacts": {"bonds": -0.05}})
        bond_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "AGG")
        assert bond_impact["change_pct"] == -5.0

    def test_default_zero_impact(self):
        result = _model_sector_rotation(_holdings(), 100000, {"sector_impacts": {}})
        assert result["projected_change_pct"] == pytest.approx(0, abs=0.1)

    def test_mixed_impacts(self):
        result = _model_sector_rotation(_holdings(), 100000, {"sector_impacts": {"broad": 0.05, "bonds": -0.03}})
        assert result["projected_value"] != 100000


class TestMarketDrawdown:
    def test_equity_most_affected(self):
        result = _model_market_drawdown(_holdings(), 100000, {"drawdown_pct": 20})
        equity_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "SPY")
        bond_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "AGG")
        assert abs(equity_impact["change_pct"]) > abs(bond_impact["change_pct"])

    def test_bonds_may_appreciate(self):
        result = _model_market_drawdown(_holdings(), 100000, {"drawdown_pct": 20})
        bond_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "AGG")
        assert bond_impact["change_pct"] > 0  # negative beta means bonds go up

    def test_total_value_decreases(self):
        result = _model_market_drawdown(_holdings(), 100000, {"drawdown_pct": 30})
        assert result["projected_value"] < 100000

    def test_custom_betas(self):
        result = _model_market_drawdown(_holdings(), 100000, {
            "drawdown_pct": 10,
            "asset_class_betas": {"equity": 1.2, "fixed_income": 0.0, "commodities": 0.5, "real_estate": 0.8},
        })
        equity_impact = next(h for h in result["impact_by_holding"] if h["symbol"] == "SPY")
        assert equity_impact["change_pct"] == pytest.approx(-12.0, abs=0.1)


class TestCustomScenario:
    def test_symbol_shocks(self):
        result = _model_custom(_holdings(), 100000, {"symbol_shocks": {"SPY": 0.05, "AGG": -0.02}})
        spy = next(h for h in result["impact_by_holding"] if h["symbol"] == "SPY")
        assert spy["change_pct"] == 5.0

    def test_class_shocks(self):
        result = _model_custom(_holdings(), 100000, {"class_shocks": {"equity": 0.10}})
        spy = next(h for h in result["impact_by_holding"] if h["symbol"] == "SPY")
        assert spy["change_pct"] == 10.0


class TestHandleModelScenario:
    @pytest.mark.asyncio
    async def test_rate_shock_handler(self):
        result = await handle_model_scenario({
            "portfolio_id": "p1", "scenario_type": "rate_shock",
            "parameters": {"rate_change_bps": 50}, "holdings": _holdings(), "total_value": 100000,
        })
        assert result["portfolio_id"] == "p1"
        assert result["scenario_type"] == "rate_shock"
        assert "projected_value" in result

    @pytest.mark.asyncio
    async def test_unknown_scenario_type(self):
        result = await handle_model_scenario({
            "portfolio_id": "p1", "scenario_type": "alien_invasion",
            "parameters": {}, "holdings": _holdings(), "total_value": 100000,
        })
        assert result["projected_change_pct"] == 0.0
