"""Tool: Calculate litigation reserves per ASC 450."""

from __future__ import annotations

from typing import Any, Optional

from app.services.reserve_calculator import compute_full_reserve


async def estimate_reserves_tool(
    case_title: str,
    damages_low: float,
    damages_mid: float,
    damages_high: float,
    probability_of_loss: float,
    case_type: str = "contract",
    remaining_defense_costs: float = 200_000,
    quarter: str = "2024Q4",
    prior_reserve: float = 0.0,
    prejudgment_interest_rate: float = 0.0,
    time_to_resolution_years: float = 2.0,
    standard: str = "ASC 450",
) -> dict[str, Any]:
    """Calculate litigation reserves with disclosure language.

    Returns reserve classification, amounts, components, and disclosure text
    per ASC 450 or IAS 37.
    """
    result = compute_full_reserve(
        case_title=case_title,
        case_type=case_type,
        damages_low=damages_low,
        damages_mid=damages_mid,
        damages_high=damages_high,
        remaining_defense_costs=remaining_defense_costs,
        probability_of_loss=probability_of_loss,
        quarter=quarter,
        prior_reserve=prior_reserve,
        prejudgment_interest_rate=prejudgment_interest_rate,
        time_to_resolution_years=time_to_resolution_years,
        standard=standard,
    )

    return result
