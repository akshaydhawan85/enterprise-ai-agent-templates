"""Tool: Run regulatory stress test scenarios (CCAR/DFAST).

Implements capital trajectory projections under baseline, adverse,
and severely adverse macroeconomic scenarios over a 9-quarter horizon.
"""

from __future__ import annotations

from typing import Any, Optional

from ..services.capital_calculator import CapitalCalculator, CapitalComponents

_calculator = CapitalCalculator()

# Federal Reserve scenario parameters
SCENARIO_PARAMETERS = {
    "baseline": {
        "gdp_growth": [2.0, 2.1, 2.0, 2.0, 1.9, 2.0, 2.0, 2.1, 2.0],
        "unemployment": [4.0, 3.9, 3.9, 3.8, 3.8, 3.8, 3.7, 3.7, 3.7],
        "housing_price_change": [3.0, 3.0, 2.5, 2.5, 2.5, 2.0, 2.0, 2.0, 2.0],
        "equity_price_change": [5.0, 4.0, 4.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0],
        "10yr_treasury": [4.0, 4.0, 4.0, 3.9, 3.9, 3.8, 3.8, 3.8, 3.8],
        "credit_spread_bps": [150, 150, 145, 145, 140, 140, 140, 135, 135],
        "loss_rate_mult": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
        "ppnr_mult": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
    },
    "adverse": {
        "gdp_growth": [-1.0, -2.0, -1.5, -0.5, 0.5, 1.0, 1.5, 2.0, 2.0],
        "unemployment": [5.0, 6.0, 7.0, 7.5, 7.5, 7.0, 6.5, 6.0, 5.5],
        "housing_price_change": [-5.0, -8.0, -10.0, -5.0, -2.0, 0.0, 1.0, 2.0, 2.0],
        "equity_price_change": [-15.0, -10.0, -5.0, 0.0, 2.0, 3.0, 4.0, 5.0, 5.0],
        "10yr_treasury": [3.0, 2.5, 2.0, 2.0, 2.5, 3.0, 3.0, 3.5, 3.5],
        "credit_spread_bps": [250, 350, 400, 350, 300, 250, 220, 200, 180],
        "loss_rate_mult": [1.5, 2.0, 2.5, 2.0, 1.5, 1.2, 1.0, 1.0, 1.0],
        "ppnr_mult": [0.9, 0.8, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, 1.0],
    },
    "severely_adverse": {
        "gdp_growth": [-3.0, -5.0, -4.0, -2.0, -0.5, 0.5, 1.0, 1.5, 2.0],
        "unemployment": [6.0, 8.0, 10.0, 10.0, 9.5, 9.0, 8.5, 8.0, 7.5],
        "housing_price_change": [-10.0, -15.0, -20.0, -10.0, -5.0, 0.0, 2.0, 3.0, 3.0],
        "equity_price_change": [-30.0, -20.0, -10.0, -5.0, 0.0, 5.0, 5.0, 5.0, 5.0],
        "10yr_treasury": [2.0, 1.5, 1.0, 1.0, 1.5, 2.0, 2.5, 3.0, 3.0],
        "credit_spread_bps": [400, 550, 650, 500, 400, 350, 300, 250, 200],
        "loss_rate_mult": [2.5, 3.5, 4.5, 3.5, 2.5, 2.0, 1.5, 1.2, 1.0],
        "ppnr_mult": [0.7, 0.6, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95],
    },
}


def estimate_quarterly_losses(
    total_loans: float,
    base_loss_rate: float,
    loss_mult: float,
) -> float:
    """Estimate credit losses for one quarter.

    Uses PD x LGD x EAD simplified as base_loss_rate * multiplier * exposure.
    """
    return total_loans * base_loss_rate * loss_mult


def estimate_quarterly_ppnr(
    base_ppnr: float,
    ppnr_mult: float,
) -> float:
    """Estimate pre-provision net revenue for one quarter."""
    return base_ppnr * ppnr_mult


async def handle_run_stress_test(
    capital_data: dict[str, Any],
    scenario: str = "severely_adverse",
    projection_quarters: int = 9,
    custom_parameters: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Run a regulatory stress test scenario.

    Args:
        capital_data: Starting capital position and balance sheet data including
            total_loans, base_annual_loss_rate, annual_ppnr, and all capital components.
        scenario: baseline, adverse, severely_adverse, or custom.
        projection_quarters: Number of quarters to project (default: 9).
        custom_parameters: Custom scenario parameters if scenario is "custom".

    Returns:
        Quarter-by-quarter projections, min ratios, and pass/fail determination.
    """
    if scenario == "custom" and custom_parameters:
        params = custom_parameters
    else:
        params = SCENARIO_PARAMETERS.get(scenario, SCENARIO_PARAMETERS["severely_adverse"])

    total_loans = capital_data.get("total_loans", capital_data.get("loans_and_leases", 0.0))
    base_annual_loss_rate = capital_data.get("base_annual_loss_rate", 0.005)  # 50 bps annual
    base_quarterly_loss_rate = base_annual_loss_rate / 4
    annual_ppnr = capital_data.get("annual_ppnr", 0.0)
    base_quarterly_ppnr = annual_ppnr / 4

    # Starting capital
    starting_result = _calculator.calculate_from_dict(capital_data)
    starting_capital = {
        "cet1": starting_result.cet1,
        "tier1": starting_result.tier1,
        "total_capital": starting_result.total_capital,
        "cet1_ratio": starting_result.cet1_ratio,
        "tier1_ratio": starting_result.tier1_ratio,
        "total_capital_ratio": starting_result.total_capital_ratio,
        "rwa": starting_result.rwa,
    }

    quarter_projections = []
    current = starting_result
    total_losses = 0.0
    total_ppnr = 0.0
    # Minimums are over the projected quarters, as in DFAST; seeding them with the starting
    # ratio pinned every scenario's minimum to the same starting value
    min_cet1 = float("inf")
    min_tier1 = float("inf")
    min_total_cap = float("inf")

    loss_mults = params.get("loss_rate_mult", [1.0] * projection_quarters)
    ppnr_mults = params.get("ppnr_mult", [1.0] * projection_quarters)
    gdp = params.get("gdp_growth", [0.0] * projection_quarters)
    unemployment = params.get("unemployment", [0.0] * projection_quarters)

    for q in range(projection_quarters):
        idx = min(q, len(loss_mults) - 1)
        loss_mult = loss_mults[idx]
        ppnr_mult = ppnr_mults[min(q, len(ppnr_mults) - 1)]

        q_losses = estimate_quarterly_losses(total_loans, base_quarterly_loss_rate, loss_mult)
        q_ppnr = estimate_quarterly_ppnr(base_quarterly_ppnr, ppnr_mult)

        total_losses += q_losses
        total_ppnr += q_ppnr

        # Project capital forward
        current = _calculator.project_capital(current, q_losses, q_ppnr)

        min_cet1 = min(min_cet1, current.cet1_ratio)
        min_tier1 = min(min_tier1, current.tier1_ratio)
        min_total_cap = min(min_total_cap, current.total_capital_ratio)

        quarter_projections.append({
            "quarter": q + 1,
            "gdp_growth": gdp[min(q, len(gdp) - 1)],
            "unemployment": unemployment[min(q, len(unemployment) - 1)],
            "losses": round(q_losses, 2),
            "ppnr": round(q_ppnr, 2),
            "cet1_ratio": round(current.cet1_ratio, 6),
            "tier1_ratio": round(current.tier1_ratio, 6),
            "total_capital_ratio": round(current.total_capital_ratio, 6),
        })

    if not quarter_projections:  # nothing projected: the starting ratios are the minimums
        min_cet1 = starting_result.cet1_ratio
        min_tier1 = starting_result.tier1_ratio
        min_total_cap = starting_result.total_capital_ratio

    ending_capital = {
        "cet1": current.cet1,
        "tier1": current.tier1,
        "total_capital": current.total_capital,
        "cet1_ratio": current.cet1_ratio,
        "tier1_ratio": current.tier1_ratio,
        "total_capital_ratio": current.total_capital_ratio,
        "rwa": current.rwa,
    }

    # CET1 must not fall below 4.5% under severely adverse
    passes = min_cet1 >= 0.045

    return {
        "status": "success",
        "stress_test": {
            "scenario": scenario,
            "projection_quarters": projection_quarters,
            "starting_capital": starting_capital,
            "ending_capital": ending_capital,
            "total_losses": round(total_losses, 2),
            "total_ppnr": round(total_ppnr, 2),
            "min_cet1_ratio": round(min_cet1, 6),
            "min_tier1_ratio": round(min_tier1, 6),
            "min_total_capital_ratio": round(min_total_cap, 6),
            "passes_minimum": passes,
            "quarter_projections": quarter_projections,
        },
    }


def register(registry: Any) -> None:
    """Register this tool with the registry."""
    registry.register(
        name="run_stress_test",
        description=(
            "Run a CCAR/DFAST regulatory stress test scenario. Projects capital ratios "
            "over 9 quarters under baseline, adverse, or severely adverse economic scenarios. "
            "Estimates credit losses (PD x LGD x EAD), pre-provision net revenue (PPNR), "
            "and determines if capital remains above the 4.5% CET1 floor."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "capital_data": {
                    "type": "object",
                    "description": "Starting capital position: common_stock, retained_earnings, total_rwa, total_loans, base_annual_loss_rate, annual_ppnr, and all capital components.",
                },
                "scenario": {
                    "type": "string",
                    "enum": ["baseline", "adverse", "severely_adverse", "custom"],
                    "description": "Stress scenario to run.",
                    "default": "severely_adverse",
                },
                "projection_quarters": {
                    "type": "integer",
                    "description": "Number of quarters to project (default: 9).",
                    "default": 9,
                },
                "custom_parameters": {
                    "type": "object",
                    "description": "Custom scenario parameters if scenario is 'custom'.",
                },
            },
            "required": ["capital_data"],
        },
        handler=handle_run_stress_test,
    )
