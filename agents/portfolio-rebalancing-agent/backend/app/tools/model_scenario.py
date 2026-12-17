"""Tool handler: What-if scenario modeling."""

from __future__ import annotations

import math
from typing import Any, Dict, List


async def handle_model_scenario(params: Dict[str, Any]) -> Dict[str, Any]:
    """Model the impact of market scenarios on a portfolio.

    Supported scenario_types:
      - rate_shock: impact of interest rate changes on fixed income
      - sector_rotation: reweight sectors
      - market_drawdown: apply uniform or tiered drawdown
      - custom: apply user-specified return shocks per holding
    """
    portfolio_id = params.get("portfolio_id", "unknown")
    scenario_type = params.get("scenario_type", "custom")
    scenario_params = params.get("parameters", {})
    holdings = params.get("holdings", [])
    total_value = params.get("total_value", 0.0)

    if scenario_type == "rate_shock":
        result = _model_rate_shock(holdings, total_value, scenario_params)
    elif scenario_type == "sector_rotation":
        result = _model_sector_rotation(holdings, total_value, scenario_params)
    elif scenario_type == "market_drawdown":
        result = _model_market_drawdown(holdings, total_value, scenario_params)
    elif scenario_type == "custom":
        result = _model_custom(holdings, total_value, scenario_params)
    else:
        result = {
            "projected_value": total_value,
            "projected_change_pct": 0.0,
            "impact_by_holding": [],
        }

    return {
        "portfolio_id": portfolio_id,
        "scenario_type": scenario_type,
        "parameters": scenario_params,
        "current_value": total_value,
        **result,
    }


def _model_rate_shock(
    holdings: List[Dict[str, Any]], total_value: float, params: Dict[str, Any]
) -> Dict[str, Any]:
    """Model the effect of an interest rate change on the portfolio.

    Uses modified duration approximation: ΔP/P ≈ -D × Δy
    where D is duration and Δy is rate change in percentage points.
    """
    rate_change_bps = params.get("rate_change_bps", 100)
    rate_change = rate_change_bps / 10000

    default_durations = {
        "fixed_income": 5.0,
        "equity": 0.0,
        "cash": 0.0,
        "alternatives": 1.0,
        "real_estate": 3.0,
        "commodities": 0.0,
    }
    equity_rate_sensitivity = params.get("equity_rate_sensitivity", -0.05)

    impact_by_holding: List[Dict[str, Any]] = []
    projected_value = 0.0

    for h in holdings:
        mv = h.get("market_value", 0)
        ac = h.get("asset_class", "equity")
        duration = h.get("duration", default_durations.get(ac, 0))
        symbol = h.get("symbol", "UNKNOWN")

        if ac == "fixed_income":
            price_change_pct = -duration * rate_change
        elif ac == "equity":
            price_change_pct = equity_rate_sensitivity * (rate_change_bps / 100)
        else:
            price_change_pct = -duration * rate_change * 0.5

        new_value = mv * (1 + price_change_pct)
        projected_value += new_value

        impact_by_holding.append({
            "symbol": symbol,
            "asset_class": ac,
            "current_value": round(mv, 2),
            "projected_value": round(new_value, 2),
            "change_pct": round(price_change_pct * 100, 2),
            "change_amount": round(new_value - mv, 2),
        })

    change_pct = (projected_value - total_value) / total_value * 100 if total_value > 0 else 0

    return {
        "projected_value": round(projected_value, 2),
        "projected_change_pct": round(change_pct, 2),
        "impact_by_holding": impact_by_holding,
    }


def _model_sector_rotation(
    holdings: List[Dict[str, Any]], total_value: float, params: Dict[str, Any]
) -> Dict[str, Any]:
    """Model sector rotation impacts.

    params.sector_impacts: {"technology": 0.05, "energy": -0.10, ...}
    """
    sector_impacts = params.get("sector_impacts", {})
    default_impact = params.get("default_impact", 0.0)

    impact_by_holding: List[Dict[str, Any]] = []
    projected_value = 0.0

    for h in holdings:
        mv = h.get("market_value", 0)
        sector = h.get("sector", "unknown")
        symbol = h.get("symbol", "UNKNOWN")
        impact = sector_impacts.get(sector, default_impact)
        new_value = mv * (1 + impact)
        projected_value += new_value

        impact_by_holding.append({
            "symbol": symbol,
            "sector": sector,
            "current_value": round(mv, 2),
            "projected_value": round(new_value, 2),
            "change_pct": round(impact * 100, 2),
            "change_amount": round(new_value - mv, 2),
        })

    change_pct = (projected_value - total_value) / total_value * 100 if total_value > 0 else 0

    return {
        "projected_value": round(projected_value, 2),
        "projected_change_pct": round(change_pct, 2),
        "impact_by_holding": impact_by_holding,
    }


def _model_market_drawdown(
    holdings: List[Dict[str, Any]], total_value: float, params: Dict[str, Any]
) -> Dict[str, Any]:
    """Model a market drawdown.

    Uses asset-class betas for tiered drawdown impact.
    """
    drawdown_pct = params.get("drawdown_pct", 20) / 100

    asset_class_betas = params.get("asset_class_betas", {
        "equity": 1.0,
        "fixed_income": -0.2,
        "cash": 0.0,
        "alternatives": 0.5,
        "real_estate": 0.7,
        "commodities": 0.3,
    })

    impact_by_holding: List[Dict[str, Any]] = []
    projected_value = 0.0

    for h in holdings:
        mv = h.get("market_value", 0)
        ac = h.get("asset_class", "equity")
        beta = h.get("beta", asset_class_betas.get(ac, 0.5))
        symbol = h.get("symbol", "UNKNOWN")
        holding_drawdown = drawdown_pct * beta
        new_value = mv * (1 - holding_drawdown)
        projected_value += new_value

        impact_by_holding.append({
            "symbol": symbol,
            "asset_class": ac,
            "beta": beta,
            "current_value": round(mv, 2),
            "projected_value": round(new_value, 2),
            "change_pct": round(-holding_drawdown * 100, 2),
            "change_amount": round(new_value - mv, 2),
        })

    change_pct = (projected_value - total_value) / total_value * 100 if total_value > 0 else 0

    return {
        "projected_value": round(projected_value, 2),
        "projected_change_pct": round(change_pct, 2),
        "impact_by_holding": impact_by_holding,
    }


def _model_custom(
    holdings: List[Dict[str, Any]], total_value: float, params: Dict[str, Any]
) -> Dict[str, Any]:
    """Apply custom return shocks per symbol or asset class."""
    symbol_shocks = params.get("symbol_shocks", {})
    class_shocks = params.get("class_shocks", {})
    default_shock = params.get("default_shock", 0.0)

    impact_by_holding: List[Dict[str, Any]] = []
    projected_value = 0.0

    for h in holdings:
        mv = h.get("market_value", 0)
        symbol = h.get("symbol", "UNKNOWN")
        ac = h.get("asset_class", "equity")

        shock = symbol_shocks.get(symbol, class_shocks.get(ac, default_shock))
        new_value = mv * (1 + shock)
        projected_value += new_value

        impact_by_holding.append({
            "symbol": symbol,
            "current_value": round(mv, 2),
            "projected_value": round(new_value, 2),
            "change_pct": round(shock * 100, 2),
            "change_amount": round(new_value - mv, 2),
        })

    change_pct = (projected_value - total_value) / total_value * 100 if total_value > 0 else 0

    return {
        "projected_value": round(projected_value, 2),
        "projected_change_pct": round(change_pct, 2),
        "impact_by_holding": impact_by_holding,
    }
