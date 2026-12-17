"""Tool: Total Cost of Ownership calculation with NPV analysis.

TCO components:
  - Acquisition costs: purchase price, shipping, customs, installation, training
  - Operating costs: maintenance, consumables, energy, labor, downtime
  - Disposal costs: decommissioning, environmental remediation, residual value (negative)
  - Hidden costs: quality issues, delivery failures, administrative burden
  - NPV calculation: discount future costs to present value
"""
from __future__ import annotations

from typing import Any

TOOL_DEFINITION = {
    "name": "calculate_tco",
    "description": (
        "Calculate Total Cost of Ownership for an asset or purchase over its lifecycle. "
        "Includes acquisition, operating, and disposal costs with NPV discounting. "
        "Useful for comparing vendor proposals on a true cost basis."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "item_description": {"type": "string", "description": "Description of the item/asset"},
            "acquisition_costs": {
                "type": "object",
                "description": "One-time acquisition costs: {purchase_price, shipping, customs, installation, training, ...}",
            },
            "annual_operating_costs": {
                "type": "object",
                "description": "Annual operating costs: {maintenance, consumables, energy, labor, downtime, ...}",
            },
            "disposal_costs": {
                "type": "object",
                "description": "End-of-life costs: {decommissioning, remediation, residual_value (negative if asset has value)}",
            },
            "hidden_costs": {
                "type": "object",
                "description": "Hidden/indirect costs: {quality_rework, expediting, admin_overhead, ...}",
            },
            "useful_life_years": {"type": "integer", "description": "Expected useful life in years"},
            "discount_rate": {"type": "number", "description": "Discount rate for NPV (default 0.08 = 8%)"},
        },
        "required": ["item_description", "acquisition_costs", "annual_operating_costs", "useful_life_years"],
    },
}


def _npv_factor(rate: float, year: int) -> float:
    """Calculate NPV discount factor for a given year."""
    return 1.0 / ((1.0 + rate) ** year)


def _calculate_tco(
    acquisition_costs: dict[str, float],
    annual_operating_costs: dict[str, float],
    disposal_costs: dict[str, float],
    hidden_costs: dict[str, float],
    useful_life_years: int,
    discount_rate: float,
) -> dict[str, Any]:
    """Core TCO calculation with NPV."""
    # Acquisition (year 0)
    acq_total = sum(acquisition_costs.values())
    acq_npv = acq_total  # Year 0, no discounting

    # Operating (years 1 through useful_life)
    annual_ops = sum(annual_operating_costs.values())
    annual_hidden = sum(hidden_costs.values())
    total_annual = annual_ops + annual_hidden

    ops_nominal = total_annual * useful_life_years
    ops_npv = sum(total_annual * _npv_factor(discount_rate, y) for y in range(1, useful_life_years + 1))

    # Disposal (final year)
    disp_total = sum(disposal_costs.values())
    disp_npv = disp_total * _npv_factor(discount_rate, useful_life_years)

    # Totals
    total_nominal = acq_total + ops_nominal + disp_total
    total_npv = acq_npv + ops_npv + disp_npv

    # Annualized cost (spread NPV evenly)
    if useful_life_years > 0:
        # Annuity factor
        if discount_rate > 0:
            annuity_factor = (1 - _npv_factor(discount_rate, useful_life_years)) / discount_rate
            annualized = total_npv / annuity_factor
        else:
            annualized = total_npv / useful_life_years
    else:
        annualized = total_npv

    # Year-by-year breakdown
    yearly = []
    for year in range(useful_life_years + 1):
        if year == 0:
            year_cost = acq_total
            year_npv = acq_total
        elif year == useful_life_years:
            year_cost = total_annual + disp_total
            year_npv = (total_annual + disp_total) * _npv_factor(discount_rate, year)
        else:
            year_cost = total_annual
            year_npv = total_annual * _npv_factor(discount_rate, year)

        yearly.append({
            "year": year,
            "nominal_cost": round(year_cost, 2),
            "npv_cost": round(year_npv, 2),
        })

    return {
        "acquisition_total": round(acq_total, 2),
        "acquisition_breakdown": acquisition_costs,
        "annual_operating_total": round(annual_ops, 2),
        "annual_hidden_costs": round(annual_hidden, 2),
        "total_annual_cost": round(total_annual, 2),
        "operating_lifetime_nominal": round(ops_nominal, 2),
        "operating_lifetime_npv": round(ops_npv, 2),
        "disposal_total": round(disp_total, 2),
        "disposal_npv": round(disp_npv, 2),
        "total_nominal_cost": round(total_nominal, 2),
        "total_npv": round(total_npv, 2),
        "annualized_cost": round(annualized, 2),
        "useful_life_years": useful_life_years,
        "discount_rate": discount_rate,
        "yearly_breakdown": yearly,
    }


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute TCO calculation tool."""
    acquisition = params.get("acquisition_costs", {})
    operating = params.get("annual_operating_costs", {})
    disposal = params.get("disposal_costs", {})
    hidden = params.get("hidden_costs", {})
    life_years = params.get("useful_life_years", 5)
    discount_rate = params.get("discount_rate", 0.08)

    result = _calculate_tco(
        acquisition_costs=acquisition,
        annual_operating_costs=operating,
        disposal_costs=disposal,
        hidden_costs=hidden,
        useful_life_years=life_years,
        discount_rate=discount_rate,
    )

    result["item_description"] = params.get("item_description", "")

    return result
