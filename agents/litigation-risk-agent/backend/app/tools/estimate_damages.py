"""Tool: Calculate damages ranges (low/mid/high)."""

from __future__ import annotations

from typing import Any, Optional

from app.services.damages_estimator import estimate_full_damages


async def estimate_damages_tool(
    claimed_amount: float,
    claim_types: list[str],
    jurisdiction_state: Optional[str] = None,
    fact_strength: float = 5.0,
    documentation_quality: float = 5.0,
    conduct_egregiousness: float = 5.0,
    num_plaintiffs: int = 1,
    liability_probability: float = 0.5,
    num_violations: int = 0,
    willful: bool = False,
    employer_size: Optional[int] = None,
    is_class_action: bool = False,
    fee_shifting_applicable: bool = False,
    estimated_plaintiff_fees: float = 0.0,
) -> dict[str, Any]:
    """Calculate damages ranges across compensatory, punitive, and statutory categories.

    Returns three-tier estimates (low/mid/high) with probability-weighted expected value.
    """
    result = estimate_full_damages(
        claimed_amount=claimed_amount,
        claim_types=claim_types,
        jurisdiction_state=jurisdiction_state,
        fact_strength=fact_strength,
        documentation_quality=documentation_quality,
        conduct_egregiousness=conduct_egregiousness,
        num_plaintiffs=num_plaintiffs,
        num_violations=num_violations,
        willful=willful,
        employer_size=employer_size,
        is_class_action=is_class_action,
        liability_probability=liability_probability,
        fee_shifting_applicable=fee_shifting_applicable,
        estimated_plaintiff_fees=estimated_plaintiff_fees,
    )

    return result
