"""Tool: BATNA/ZOPA settlement range analysis."""

from __future__ import annotations

from typing import Any, Optional

from app.services.settlement_advisor import compute_settlement_analysis


async def calculate_settlement_tool(
    expected_judgment: float,
    probability_of_liability: float,
    defense_costs: float,
    plaintiff_costs: Optional[float] = None,
    time_to_trial_months: int = 24,
    discount_rate: float = 0.05,
    defendant_bargaining_power: float = 0.5,
    current_stage: str = "pleadings",
    complexity: str = "complex",
) -> dict[str, Any]:
    """Calculate settlement range using BATNA/ZOPA analysis with Nash bargaining.

    Returns complete settlement analysis including decision tree and scenarios.
    """
    if plaintiff_costs is None:
        plaintiff_costs = defense_costs * 0.6  # Typical plaintiff contingency offset

    result = compute_settlement_analysis(
        expected_judgment=expected_judgment,
        probability_of_liability=probability_of_liability,
        defense_costs=defense_costs,
        plaintiff_costs=plaintiff_costs,
        time_to_trial_months=time_to_trial_months,
        discount_rate=discount_rate,
        defendant_bargaining_power=defendant_bargaining_power,
        current_stage=current_stage,
        complexity=complexity,
    )

    return result
