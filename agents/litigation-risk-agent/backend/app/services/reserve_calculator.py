"""Litigation reserve estimation per ASC 450 (US GAAP) / IAS 37 (IFRS).

Calculates accrual amounts, classifies probability of loss, generates
disclosure language, and tracks quarterly reserve changes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ReserveComponents:
    """Breakdown of reserve components."""
    damages_component: float
    defense_cost_component: float
    interest_component: float
    total: float


# Probability thresholds per accounting standards
ASC_450_THRESHOLDS = {
    "probable": 0.75,        # > 75% likely
    "reasonably_possible": 0.25,  # 25-75%
    "remote": 0.0,           # < 25%
}

IAS_37_THRESHOLDS = {
    "probable": 0.50,        # > 50% (more-likely-than-not)
    "possible": 0.10,        # 10-50%
    "remote": 0.0,           # < 10%
}


def classify_probability(
    probability: float,
    standard: str = "ASC 450",
) -> str:
    """Classify probability of loss per accounting standard.

    ASC 450: probable (>75%), reasonably possible (25-75%), remote (<25%)
    IAS 37: probable (>50%), possible (10-50%), remote (<10%)

    Returns:
        Classification string.
    """
    if probability < 0.0 or probability > 1.0:
        raise ValueError(f"Probability must be between 0 and 1, got {probability}")

    if standard == "IAS 37":
        if probability > IAS_37_THRESHOLDS["probable"]:
            return "probable"
        elif probability > IAS_37_THRESHOLDS["possible"]:
            return "possible"
        else:
            return "remote"
    else:  # ASC 450 default
        if probability >= ASC_450_THRESHOLDS["probable"]:
            return "probable"
        elif probability >= ASC_450_THRESHOLDS["reasonably_possible"]:
            return "reasonably_possible"
        else:
            return "remote"


def calculate_reserve_components(
    damages_low: float,
    damages_mid: float,
    damages_high: float,
    remaining_defense_costs: float,
    prejudgment_interest_rate: float = 0.0,
    time_to_resolution_years: float = 2.0,
    probability_of_loss: float = 0.5,
    standard: str = "ASC 450",
) -> ReserveComponents:
    """Calculate reserve component amounts.

    ASC 450 accrual rules:
    - If range exists, accrue at low end (unless better estimate available)
    - Include defense costs if they can be reasonably estimated
    - Include prejudgment interest if applicable

    IAS 37:
    - Accrue at best estimate (midpoint or expected value)
    """
    # Damages component
    if standard == "IAS 37":
        # IAS 37 uses best estimate (expected value)
        damages_component = damages_mid * probability_of_loss
    else:
        # ASC 450: accrue at low end of range if no single best estimate
        # The "low end" of the probable range, not the overall low
        damages_component = damages_low * probability_of_loss

    # Defense cost component (always included if estimable)
    defense_cost_component = remaining_defense_costs

    # Interest component
    if prejudgment_interest_rate > 0 and time_to_resolution_years > 0:
        # Simple interest on midpoint damages
        interest_base = damages_mid * probability_of_loss
        interest_component = interest_base * prejudgment_interest_rate * time_to_resolution_years
    else:
        interest_component = 0.0

    total = damages_component + defense_cost_component + interest_component

    return ReserveComponents(
        damages_component=round(damages_component, 2),
        defense_cost_component=round(defense_cost_component, 2),
        interest_component=round(interest_component, 2),
        total=round(total, 2),
    )


def calculate_reserve_range(
    damages_low: float,
    damages_mid: float,
    damages_high: float,
    remaining_defense_costs: float,
    probability_of_loss: float = 0.5,
    prejudgment_interest_rate: float = 0.0,
    time_to_resolution_years: float = 2.0,
    standard: str = "ASC 450",
) -> dict[str, float]:
    """Calculate low/mid/high reserve range.

    Returns:
        Dictionary with reserve_low, reserve_mid, reserve_high.
    """
    classification = classify_probability(probability_of_loss, standard)

    if classification == "remote":
        return {
            "reserve_low": 0.0,
            "reserve_mid": 0.0,
            "reserve_high": 0.0,
            "accrued_amount": 0.0,
        }

    # Calculate for each tier
    interest_factor = 1.0 + (prejudgment_interest_rate * time_to_resolution_years)

    reserve_low = (damages_low * probability_of_loss * interest_factor) + remaining_defense_costs * 0.8
    reserve_mid = (damages_mid * probability_of_loss * interest_factor) + remaining_defense_costs
    reserve_high = (damages_high * probability_of_loss * interest_factor) + remaining_defense_costs * 1.2

    # Accrued amount depends on standard
    if classification == "probable":
        if standard == "IAS 37":
            accrued = reserve_mid  # Best estimate
        else:
            accrued = reserve_low  # Low end of range per ASC 450
    elif classification in ("reasonably_possible", "possible"):
        accrued = 0.0  # Disclose only, don't accrue
    else:
        accrued = 0.0

    return {
        "reserve_low": round(reserve_low, 2),
        "reserve_mid": round(reserve_mid, 2),
        "reserve_high": round(reserve_high, 2),
        "accrued_amount": round(accrued, 2),
    }


def determine_disclosure_requirements(
    classification: str,
    standard: str = "ASC 450",
) -> dict[str, bool]:
    """Determine financial statement disclosure requirements.

    ASC 450:
    - Probable + estimable: accrue and disclose
    - Probable + not estimable: disclose
    - Reasonably possible: disclose
    - Remote: no disclosure (except guarantees)

    IAS 37:
    - Probable: recognize provision and disclose
    - Possible: disclose contingent liability
    - Remote: no disclosure
    """
    if standard == "IAS 37":
        return {
            "accrue": classification == "probable",
            "disclose_in_notes": classification in ("probable", "possible"),
            "disclose_amount": classification == "probable",
            "disclose_range": classification in ("probable", "possible"),
            "no_action": classification == "remote",
        }
    else:
        return {
            "accrue": classification == "probable",
            "disclose_in_notes": classification in ("probable", "reasonably_possible"),
            "disclose_amount": classification == "probable",
            "disclose_range": classification in ("probable", "reasonably_possible"),
            "no_action": classification == "remote",
        }


def generate_disclosure_text(
    case_title: str,
    classification: str,
    reserve_low: float,
    reserve_high: float,
    accrued_amount: float,
    case_type: str,
    standard: str = "ASC 450",
) -> str:
    """Generate financial statement disclosure language.

    Creates appropriate disclosure text based on the classification
    and accounting standard.
    """
    if classification == "remote":
        return ""

    if standard == "IAS 37":
        if classification == "probable":
            return (
                f"The Company is a defendant in {case_title}, a {case_type} matter. "
                f"The Company has assessed the probability of an outflow of resources as probable "
                f"and has recognized a provision of ${accrued_amount:,.0f}. "
                f"The range of possible outcomes is estimated at ${reserve_low:,.0f} to ${reserve_high:,.0f}. "
                f"The provision represents management's best estimate of the expenditure required to settle "
                f"the present obligation at the reporting date."
            )
        else:
            return (
                f"The Company is a defendant in {case_title}, a {case_type} matter. "
                f"It is possible, but not probable, that an outflow of resources will be required. "
                f"If an outflow were to occur, the range of possible loss is estimated at "
                f"${reserve_low:,.0f} to ${reserve_high:,.0f}. No provision has been recognized."
            )
    else:
        if classification == "probable":
            return (
                f"The Company is a defendant in {case_title}, a {case_type} matter. "
                f"The Company believes that a loss is probable and has accrued a liability of "
                f"${accrued_amount:,.0f}. The estimated range of possible loss is ${reserve_low:,.0f} "
                f"to ${reserve_high:,.0f}. The accrued amount represents the low end of the "
                f"estimated range of loss in accordance with ASC 450-20-30-1."
            )
        else:
            return (
                f"The Company is a defendant in {case_title}, a {case_type} matter. "
                f"The Company believes that a loss is reasonably possible but not probable. "
                f"The estimated range of possible loss is ${reserve_low:,.0f} to ${reserve_high:,.0f}. "
                f"No accrual has been recorded as the likelihood of loss does not meet "
                f"the probable threshold under ASC 450."
            )


def calculate_quarterly_change(
    current_reserve: float,
    prior_reserve: float,
) -> dict[str, Any]:
    """Calculate quarterly reserve change and generate explanation.

    Returns:
        Dictionary with change amount, percentage, and classification.
    """
    change = current_reserve - prior_reserve
    if prior_reserve > 0:
        pct_change = (change / prior_reserve) * 100.0
    else:
        pct_change = 100.0 if current_reserve > 0 else 0.0

    if abs(change) < 0.01:
        classification = "unchanged"
        reason = "No material change in reserve estimate."
    elif change > 0:
        if pct_change > 50:
            classification = "significant_increase"
            reason = "Significant increase due to adverse case developments."
        elif pct_change > 10:
            classification = "moderate_increase"
            reason = "Moderate increase reflecting updated risk assessment."
        else:
            classification = "minor_increase"
            reason = "Minor increase based on routine reassessment."
    else:
        if abs(pct_change) > 50:
            classification = "significant_decrease"
            reason = "Significant decrease due to favorable case developments."
        elif abs(pct_change) > 10:
            classification = "moderate_decrease"
            reason = "Moderate decrease reflecting improved defense position."
        else:
            classification = "minor_decrease"
            reason = "Minor decrease based on routine reassessment."

    return {
        "change_amount": round(change, 2),
        "change_percentage": round(pct_change, 2),
        "classification": classification,
        "reason": reason,
    }


def compute_aggregate_reserve(
    case_reserves: list[dict[str, Any]],
    correlation_factor: float = 0.1,
) -> dict[str, Any]:
    """Compute aggregate portfolio reserve with correlation adjustment.

    When cases are correlated (e.g., same claim type, jurisdiction, or plaintiff firm),
    the aggregate reserve should be adjusted upward to account for correlated losses.

    Args:
        case_reserves: List of individual case reserve dicts.
        correlation_factor: Inter-case correlation (0 = independent, 1 = perfectly correlated).

    Returns:
        Aggregate reserve metrics.
    """
    if not case_reserves:
        return {
            "total_accrued": 0.0,
            "total_reserve_low": 0.0,
            "total_reserve_mid": 0.0,
            "total_reserve_high": 0.0,
            "correlation_adjustment": 0.0,
            "adjusted_total": 0.0,
            "num_cases": 0,
        }

    total_accrued = sum(cr.get("accrued_amount", 0) for cr in case_reserves)
    total_low = sum(cr.get("reserve_low", 0) for cr in case_reserves)
    total_mid = sum(cr.get("reserve_mid", 0) for cr in case_reserves)
    total_high = sum(cr.get("reserve_high", 0) for cr in case_reserves)

    n = len(case_reserves)

    # Correlation adjustment: increases reserve for correlated risks
    # Based on portfolio variance formula with pairwise correlation
    if n > 1 and correlation_factor > 0:
        # Variance of portfolio = sum(var_i) + 2 * sum_pairs(corr * std_i * std_j)
        # Approximate: adjustment factor = sqrt(n + n*(n-1)*corr) / sqrt(n)
        # This simplifies to sqrt(1 + (n-1)*corr)
        adjustment_factor = math.sqrt(1 + (n - 1) * correlation_factor)
        correlation_adjustment = total_mid * (adjustment_factor - 1.0)
    else:
        correlation_adjustment = 0.0

    adjusted_total = total_mid + correlation_adjustment

    return {
        "total_accrued": round(total_accrued, 2),
        "total_reserve_low": round(total_low, 2),
        "total_reserve_mid": round(total_mid, 2),
        "total_reserve_high": round(total_high, 2),
        "correlation_adjustment": round(correlation_adjustment, 2),
        "adjusted_total": round(adjusted_total, 2),
        "num_cases": n,
    }


def compute_full_reserve(
    case_title: str,
    case_type: str,
    damages_low: float,
    damages_mid: float,
    damages_high: float,
    remaining_defense_costs: float,
    probability_of_loss: float,
    quarter: str,
    prior_reserve: float = 0.0,
    prejudgment_interest_rate: float = 0.0,
    time_to_resolution_years: float = 2.0,
    standard: str = "ASC 450",
) -> dict[str, Any]:
    """Main entry point: compute full reserve analysis for a case.

    Returns comprehensive reserve calculation with classification,
    components, disclosure text, and quarterly change analysis.
    """
    classification = classify_probability(probability_of_loss, standard)

    reserve_range = calculate_reserve_range(
        damages_low=damages_low,
        damages_mid=damages_mid,
        damages_high=damages_high,
        remaining_defense_costs=remaining_defense_costs,
        probability_of_loss=probability_of_loss,
        prejudgment_interest_rate=prejudgment_interest_rate,
        time_to_resolution_years=time_to_resolution_years,
        standard=standard,
    )

    components = calculate_reserve_components(
        damages_low=damages_low,
        damages_mid=damages_mid,
        damages_high=damages_high,
        remaining_defense_costs=remaining_defense_costs,
        prejudgment_interest_rate=prejudgment_interest_rate,
        time_to_resolution_years=time_to_resolution_years,
        probability_of_loss=probability_of_loss,
        standard=standard,
    )

    disclosure_reqs = determine_disclosure_requirements(classification, standard)

    disclosure_text = generate_disclosure_text(
        case_title=case_title,
        classification=classification,
        reserve_low=reserve_range["reserve_low"],
        reserve_high=reserve_range["reserve_high"],
        accrued_amount=reserve_range["accrued_amount"],
        case_type=case_type,
        standard=standard,
    )

    quarterly_change = calculate_quarterly_change(
        current_reserve=reserve_range["accrued_amount"],
        prior_reserve=prior_reserve,
    )

    return {
        "classification": classification,
        "reserve_low": reserve_range["reserve_low"],
        "reserve_mid": reserve_range["reserve_mid"],
        "reserve_high": reserve_range["reserve_high"],
        "accrued_amount": reserve_range["accrued_amount"],
        "components": {
            "damages": components.damages_component,
            "defense_costs": components.defense_cost_component,
            "interest": components.interest_component,
        },
        "disclosure_required": disclosure_reqs["disclose_in_notes"],
        "disclosure_text": disclosure_text,
        "quarterly_change": quarterly_change,
        "standard": standard,
        "quarter": quarter,
    }
