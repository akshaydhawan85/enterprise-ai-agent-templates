"""Damages quantification engine for litigation risk assessment.

Calculates three-tier damages ranges (low/mid/high) across compensatory,
punitive, and statutory categories with probability-weighted expected values.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class DamagesComponent:
    """Individual damages component with range estimates."""
    category: str  # compensatory, punitive, statutory
    subcategory: str  # lost_profits, reliance, etc.
    description: str
    low: float
    mid: float
    high: float
    methodology: str
    confidence: float = 0.5
    assumptions: list[str] = field(default_factory=list)


# State-specific punitive damages caps
PUNITIVE_CAPS = {
    "default": {"multiplier": 4.0, "absolute_cap": None},
    "AL": {"multiplier": 3.0, "absolute_cap": 1_500_000},
    "AR": {"multiplier": 3.0, "absolute_cap": 250_000},
    "CO": {"multiplier": None, "absolute_cap": None},  # No cap for certain claims
    "CT": {"multiplier": 2.0, "absolute_cap": None},
    "FL": {"multiplier": 3.0, "absolute_cap": 500_000},
    "GA": {"multiplier": None, "absolute_cap": 250_000},
    "IN": {"multiplier": 3.0, "absolute_cap": 50_000},
    "KS": {"multiplier": None, "absolute_cap": 5_000_000},
    "MS": {"multiplier": None, "absolute_cap": 20_000_000},
    "MT": {"multiplier": 3.0, "absolute_cap": 10_000_000},
    "NJ": {"multiplier": 5.0, "absolute_cap": 350_000},
    "ND": {"multiplier": 2.0, "absolute_cap": 250_000},
    "OH": {"multiplier": 2.0, "absolute_cap": 350_000},
    "OK": {"multiplier": None, "absolute_cap": 500_000},
    "TX": {"multiplier": 2.0, "absolute_cap": 200_000},
    "VA": {"multiplier": None, "absolute_cap": 350_000},
}

# Statutory per-violation penalties
STATUTORY_PENALTIES = {
    "TCPA": {"min_per_violation": 500, "max_per_violation": 1_500, "willful_multiplier": 3.0},
    "FCRA": {"min_per_violation": 100, "max_per_violation": 1_000, "willful_multiplier": 1.0},
    "CAN_SPAM": {"min_per_violation": 0, "max_per_violation": 46_517, "willful_multiplier": 1.0},
    "FDCPA": {"min_per_violation": 0, "max_per_violation": 1_000, "class_max": 500_000},
    "FLSA": {"min_per_violation": 0, "max_per_violation": 0, "liquidated_damages": True},
    "ADA": {"min_per_violation": 0, "max_per_violation": 75_000, "cap_by_employer_size": True},
    "Title_VII": {"min_per_violation": 0, "max_per_violation": 300_000, "cap_by_employer_size": True},
}

# Treble damages statutes
TREBLE_DAMAGE_STATUTES = {
    "antitrust": 3.0,
    "RICO": 3.0,
    "patent_willful": 3.0,
    "lanham_act": 3.0,
    "FCA": 3.0,
}

# Employer size caps for Title VII / ADA
EMPLOYER_SIZE_CAPS = {
    (15, 100): 50_000,
    (101, 200): 100_000,
    (201, 500): 200_000,
    (501, float("inf")): 300_000,
}


def estimate_compensatory_damages(
    claimed_amount: float,
    claim_types: list[str],
    fact_strength: float = 5.0,
    documentation_quality: float = 5.0,
    num_plaintiffs: int = 1,
) -> list[DamagesComponent]:
    """Estimate compensatory damages components.

    Args:
        claimed_amount: Total amount claimed by plaintiff(s).
        claim_types: List of claim type strings.
        fact_strength: Strength of factual evidence (1-10).
        documentation_quality: Quality of damages documentation (1-10).
        num_plaintiffs: Number of plaintiffs.

    Returns:
        List of DamagesComponent objects.
    """
    components = []

    if claimed_amount <= 0:
        claimed_amount = 1_000_000  # Default assumption

    # Adjustment factors based on evidence quality
    strength_factor = fact_strength / 10.0
    doc_factor = documentation_quality / 10.0
    combined_factor = (strength_factor + doc_factor) / 2.0

    # Lost profits / direct damages
    lost_profits_mid = claimed_amount * 0.6 * combined_factor
    lost_profits_low = lost_profits_mid * 0.4
    lost_profits_high = lost_profits_mid * 1.8

    components.append(DamagesComponent(
        category="compensatory",
        subcategory="lost_profits",
        description="Lost profits based on but-for analysis with discount rate applied",
        low=round(lost_profits_low, 2),
        mid=round(lost_profits_mid, 2),
        high=round(lost_profits_high, 2),
        methodology="But-for analysis: projected revenue minus costs, discounted to present value",
        confidence=combined_factor,
        assumptions=[
            f"Based on claimed amount of ${claimed_amount:,.0f}",
            f"Fact strength factor: {strength_factor:.1%}",
            f"Documentation quality factor: {doc_factor:.1%}",
        ],
    ))

    # Consequential damages (foreseeable downstream losses)
    if any(ct in claim_types for ct in ["contract", "tort", "product_liability"]):
        consequential_mid = claimed_amount * 0.2 * combined_factor
        consequential_low = consequential_mid * 0.3
        consequential_high = consequential_mid * 2.0

        components.append(DamagesComponent(
            category="compensatory",
            subcategory="consequential",
            description="Foreseeable downstream losses caused by the breach or tortious conduct",
            low=round(consequential_low, 2),
            mid=round(consequential_mid, 2),
            high=round(consequential_high, 2),
            methodology="Foreseeability-limited consequential damages per Hadley v. Baxendale",
            confidence=combined_factor * 0.8,
            assumptions=["Consequential damages must be foreseeable at time of contracting"],
        ))

    # Reliance / out-of-pocket damages
    reliance_mid = claimed_amount * 0.15 * combined_factor
    reliance_low = reliance_mid * 0.5
    reliance_high = reliance_mid * 1.5

    components.append(DamagesComponent(
        category="compensatory",
        subcategory="reliance",
        description="Out-of-pocket expenditures made in reliance on defendant's conduct",
        low=round(reliance_low, 2),
        mid=round(reliance_mid, 2),
        high=round(reliance_high, 2),
        methodology="Direct cost accounting of expenditures made in reliance",
        confidence=doc_factor,
        assumptions=["Includes documented expenditures only"],
    ))

    # Per-plaintiff multiplier for class actions
    if num_plaintiffs > 1:
        for comp in components:
            # Not a pure linear multiplier; class actions have economies of scale in damages
            multiplier = num_plaintiffs ** 0.85  # Sub-linear scaling
            comp.low *= multiplier
            comp.mid *= multiplier
            comp.high *= multiplier
            comp.low = round(comp.low, 2)
            comp.mid = round(comp.mid, 2)
            comp.high = round(comp.high, 2)
            comp.assumptions.append(f"Adjusted for {num_plaintiffs} plaintiffs (sub-linear scaling)")

    return components


def estimate_punitive_damages(
    compensatory_mid: float,
    jurisdiction_state: Optional[str] = None,
    conduct_egregiousness: float = 5.0,
    defendant_wealth: float = 5.0,
    repeat_offender: bool = False,
) -> DamagesComponent:
    """Estimate punitive damages using BMW v. Gore guideposts.

    Three guideposts:
    1. Degree of reprehensibility of the defendant's conduct
    2. Ratio of punitive to compensatory damages
    3. Comparison with civil penalties for comparable conduct

    Args:
        compensatory_mid: Midpoint compensatory damages estimate.
        jurisdiction_state: Two-letter state code.
        conduct_egregiousness: How egregious the conduct (1-10).
        defendant_wealth: Relative defendant wealth (1-10).
        repeat_offender: Whether defendant is a repeat offender.

    Returns:
        DamagesComponent for punitive damages.
    """
    if compensatory_mid <= 0:
        return DamagesComponent(
            category="punitive",
            subcategory="punitive_damages",
            description="No punitive damages: compensatory base is zero",
            low=0, mid=0, high=0,
            methodology="N/A",
        )

    # Base multiplier from egregiousness (1-10 -> 0.5x to 5x)
    base_multiplier = 0.5 + (conduct_egregiousness / 10.0) * 4.5

    # Repeat offender enhancement
    if repeat_offender:
        base_multiplier *= 1.3

    # Defendant wealth factor (wealthier defendants -> higher punitive awards)
    wealth_factor = 0.7 + (defendant_wealth / 10.0) * 0.6

    effective_multiplier = base_multiplier * wealth_factor

    # Apply state-specific caps
    state_cap = PUNITIVE_CAPS.get(jurisdiction_state, PUNITIVE_CAPS["default"])
    cap_multiplier = state_cap.get("multiplier")
    absolute_cap = state_cap.get("absolute_cap")

    # BMW v. Gore: single-digit multiplier is generally acceptable
    # State Farm v. Campbell: 4:1 ratio is close to constitutional limit
    constitutional_limit = 9.0 * compensatory_mid  # Single digit ratio

    punitive_mid = compensatory_mid * effective_multiplier

    if cap_multiplier and punitive_mid > compensatory_mid * cap_multiplier:
        punitive_mid = compensatory_mid * cap_multiplier

    if absolute_cap and punitive_mid > absolute_cap:
        punitive_mid = absolute_cap

    punitive_mid = min(punitive_mid, constitutional_limit)

    # Low and high based on uncertainty
    egregiousness_uncertainty = 1.0 - (conduct_egregiousness / 20.0)  # Higher egregiousness = more certainty
    punitive_low = punitive_mid * (0.2 + egregiousness_uncertainty * 0.2)
    punitive_high = punitive_mid * (1.5 + egregiousness_uncertainty * 0.8)

    # Re-apply caps to high estimate
    if cap_multiplier:
        punitive_high = min(punitive_high, compensatory_mid * cap_multiplier)
    if absolute_cap:
        punitive_high = min(punitive_high, absolute_cap)
    punitive_high = min(punitive_high, constitutional_limit)

    assumptions = [
        f"Conduct egregiousness: {conduct_egregiousness}/10",
        f"Effective multiplier: {effective_multiplier:.1f}x",
        f"Jurisdiction: {jurisdiction_state or 'default'}",
    ]
    if repeat_offender:
        assumptions.append("Repeat offender enhancement applied (1.3x)")
    if cap_multiplier:
        assumptions.append(f"State cap: {cap_multiplier}x compensatory")
    if absolute_cap:
        assumptions.append(f"State absolute cap: ${absolute_cap:,.0f}")

    return DamagesComponent(
        category="punitive",
        subcategory="punitive_damages",
        description="Punitive damages per BMW v. Gore guideposts analysis",
        low=round(max(0, punitive_low), 2),
        mid=round(max(0, punitive_mid), 2),
        high=round(max(0, punitive_high), 2),
        methodology="BMW v. Gore three guideposts with State Farm v. Campbell ratio constraint",
        confidence=conduct_egregiousness / 10.0,
        assumptions=assumptions,
    )


def estimate_statutory_damages(
    statute: str,
    num_violations: int = 1,
    willful: bool = False,
    employer_size: Optional[int] = None,
    is_class_action: bool = False,
) -> DamagesComponent:
    """Estimate statutory per-violation damages.

    Args:
        statute: Statute key (TCPA, FCRA, etc.).
        num_violations: Number of violations.
        willful: Whether violation was willful/knowing.
        employer_size: Number of employees (for employment statutes).
        is_class_action: Whether this is a class action.

    Returns:
        DamagesComponent for statutory damages.
    """
    penalty_info = STATUTORY_PENALTIES.get(statute)
    if not penalty_info:
        return DamagesComponent(
            category="statutory",
            subcategory=statute,
            description=f"No statutory penalty data for {statute}",
            low=0, mid=0, high=0,
            methodology="N/A",
        )

    min_per = penalty_info["min_per_violation"]
    max_per = penalty_info["max_per_violation"]

    # Apply employer size cap for employment statutes
    if penalty_info.get("cap_by_employer_size") and employer_size:
        for (low_size, high_size), cap in EMPLOYER_SIZE_CAPS.items():
            if low_size <= employer_size <= high_size:
                max_per = min(max_per, cap)
                break

    # Apply willful multiplier
    willful_mult = penalty_info.get("willful_multiplier", 1.0)
    if willful and willful_mult > 1.0:
        min_per *= willful_mult
        max_per *= willful_mult

    # Liquidated damages (e.g., FLSA)
    if penalty_info.get("liquidated_damages"):
        # For FLSA, liquidated damages equal back pay (effectively doubling)
        return DamagesComponent(
            category="statutory",
            subcategory=statute,
            description=f"Liquidated damages under {statute}",
            low=0,
            mid=0,
            high=0,
            methodology="Liquidated damages equal to back pay (calculate separately)",
            assumptions=["Liquidated damages are equal to back pay amount"],
        )

    # Calculate range
    total_low = min_per * num_violations
    total_high = max_per * num_violations
    total_mid = (total_low + total_high) / 2.0

    # Class action cap (e.g., FDCPA)
    class_max = penalty_info.get("class_max")
    if is_class_action and class_max:
        total_low = min(total_low, class_max * 0.5)
        total_mid = min(total_mid, class_max * 0.75)
        total_high = min(total_high, class_max)

    assumptions = [
        f"Statute: {statute}",
        f"Violations: {num_violations:,}",
        f"Per-violation range: ${min_per:,.0f} - ${max_per:,.0f}",
    ]
    if willful:
        assumptions.append(f"Willful multiplier: {willful_mult}x")
    if is_class_action and class_max:
        assumptions.append(f"Class action cap: ${class_max:,.0f}")

    return DamagesComponent(
        category="statutory",
        subcategory=statute,
        description=f"Statutory damages under {statute}",
        low=round(total_low, 2),
        mid=round(total_mid, 2),
        high=round(total_high, 2),
        methodology=f"Per-violation statutory penalties under {statute}",
        confidence=0.8,
        assumptions=assumptions,
    )


def estimate_treble_damages(
    base_damages_mid: float,
    statute_type: str,
    willfulness_score: float = 5.0,
) -> DamagesComponent:
    """Estimate treble/enhanced damages for applicable statutes.

    Args:
        base_damages_mid: Base compensatory damages midpoint.
        statute_type: Type of statute (antitrust, RICO, patent_willful, etc.).
        willfulness_score: How willful the conduct was (1-10).

    Returns:
        DamagesComponent for treble damages enhancement.
    """
    multiplier = TREBLE_DAMAGE_STATUTES.get(statute_type, 1.0)
    if multiplier <= 1.0:
        return DamagesComponent(
            category="statutory",
            subcategory="treble_enhancement",
            description="No treble damages applicable",
            low=0, mid=0, high=0,
            methodology="N/A",
        )

    # Probability of trebling based on willfulness
    treble_probability = willfulness_score / 10.0
    enhancement = base_damages_mid * (multiplier - 1.0)

    # Expected enhancement
    mid = enhancement * treble_probability
    low = enhancement * max(0.0, treble_probability - 0.3)
    high = enhancement * min(1.0, treble_probability + 0.2)

    return DamagesComponent(
        category="statutory",
        subcategory="treble_enhancement",
        description=f"Treble damages enhancement under {statute_type} ({multiplier}x)",
        low=round(low, 2),
        mid=round(mid, 2),
        high=round(high, 2),
        methodology=f"{multiplier}x enhancement with probability adjustment for willfulness",
        confidence=treble_probability,
        assumptions=[
            f"Base multiplier: {multiplier}x",
            f"Willfulness score: {willfulness_score}/10",
            f"Trebling probability: {treble_probability:.0%}",
        ],
    )


def calculate_fee_shifting(
    estimated_fees: float,
    fee_shifting_applicable: bool = False,
    prevailing_probability: float = 0.5,
) -> DamagesComponent:
    """Calculate potential attorneys' fees exposure from fee-shifting statutes.

    Args:
        estimated_fees: Estimated plaintiff's attorneys' fees.
        fee_shifting_applicable: Whether fee-shifting statute applies.
        prevailing_probability: Probability plaintiff prevails.

    Returns:
        DamagesComponent for fee shifting.
    """
    if not fee_shifting_applicable or estimated_fees <= 0:
        return DamagesComponent(
            category="compensatory",
            subcategory="fee_shifting",
            description="No fee-shifting exposure",
            low=0, mid=0, high=0,
            methodology="N/A",
        )

    fee_mid = estimated_fees * prevailing_probability
    fee_low = estimated_fees * max(0, prevailing_probability - 0.2)
    fee_high = estimated_fees * min(1.0, prevailing_probability + 0.2) * 1.2  # Lodestar enhancement

    return DamagesComponent(
        category="compensatory",
        subcategory="fee_shifting",
        description="Attorneys' fees under fee-shifting statute",
        low=round(fee_low, 2),
        mid=round(fee_mid, 2),
        high=round(fee_high, 2),
        methodology="Lodestar method with probability of prevailing adjustment",
        confidence=prevailing_probability,
        assumptions=[
            f"Estimated plaintiff's fees: ${estimated_fees:,.0f}",
            f"Prevailing probability: {prevailing_probability:.0%}",
        ],
    )


def compute_expected_value(
    total_low: float,
    total_mid: float,
    total_high: float,
    liability_probability: float,
) -> float:
    """Compute probability-weighted expected value.

    Args:
        total_low: Low-end total damages.
        total_mid: Mid-range total damages.
        total_high: High-end total damages.
        liability_probability: Probability of liability finding.

    Returns:
        Expected value of damages exposure.
    """
    # Triangular distribution expected value approximation
    expected_damages = (total_low + total_mid + total_high) / 3.0
    expected_value = expected_damages * liability_probability
    return round(expected_value, 2)


def estimate_full_damages(
    claimed_amount: float,
    claim_types: list[str],
    jurisdiction_state: Optional[str] = None,
    fact_strength: float = 5.0,
    documentation_quality: float = 5.0,
    conduct_egregiousness: float = 5.0,
    num_plaintiffs: int = 1,
    num_violations: int = 0,
    willful: bool = False,
    employer_size: Optional[int] = None,
    is_class_action: bool = False,
    liability_probability: float = 0.5,
    fee_shifting_applicable: bool = False,
    estimated_plaintiff_fees: float = 0.0,
) -> dict[str, Any]:
    """Main entry point: compute full damages analysis.

    Returns:
        Dictionary with all damages components, totals, and expected value.
    """
    all_components: list[DamagesComponent] = []

    # Compensatory damages
    comp_components = estimate_compensatory_damages(
        claimed_amount=claimed_amount,
        claim_types=claim_types,
        fact_strength=fact_strength,
        documentation_quality=documentation_quality,
        num_plaintiffs=num_plaintiffs,
    )
    all_components.extend(comp_components)

    # Punitive damages
    comp_mid_total = sum(c.mid for c in comp_components)
    punitive = estimate_punitive_damages(
        compensatory_mid=comp_mid_total,
        jurisdiction_state=jurisdiction_state,
        conduct_egregiousness=conduct_egregiousness,
    )
    if punitive.mid > 0:
        all_components.append(punitive)

    # Statutory damages
    for ct in claim_types:
        statute_key = ct.upper().replace(" ", "_")
        if statute_key in STATUTORY_PENALTIES:
            statutory = estimate_statutory_damages(
                statute=statute_key,
                num_violations=max(1, num_violations),
                willful=willful,
                employer_size=employer_size,
                is_class_action=is_class_action,
            )
            if statutory.mid > 0:
                all_components.append(statutory)

    # Treble damages check
    for ct in claim_types:
        if ct in TREBLE_DAMAGE_STATUTES:
            treble = estimate_treble_damages(
                base_damages_mid=comp_mid_total,
                statute_type=ct,
                willfulness_score=conduct_egregiousness,
            )
            if treble.mid > 0:
                all_components.append(treble)

    # Fee shifting
    if fee_shifting_applicable and estimated_plaintiff_fees > 0:
        fees = calculate_fee_shifting(
            estimated_fees=estimated_plaintiff_fees,
            fee_shifting_applicable=True,
            prevailing_probability=liability_probability,
        )
        if fees.mid > 0:
            all_components.append(fees)

    # Aggregate totals by category
    comp_low = sum(c.low for c in all_components if c.category == "compensatory")
    comp_mid = sum(c.mid for c in all_components if c.category == "compensatory")
    comp_high = sum(c.high for c in all_components if c.category == "compensatory")

    pun_low = sum(c.low for c in all_components if c.category == "punitive")
    pun_mid = sum(c.mid for c in all_components if c.category == "punitive")
    pun_high = sum(c.high for c in all_components if c.category == "punitive")

    stat_low = sum(c.low for c in all_components if c.category == "statutory")
    stat_mid = sum(c.mid for c in all_components if c.category == "statutory")
    stat_high = sum(c.high for c in all_components if c.category == "statutory")

    total_low = comp_low + pun_low + stat_low
    total_mid = comp_mid + pun_mid + stat_mid
    total_high = comp_high + pun_high + stat_high

    expected_value = compute_expected_value(total_low, total_mid, total_high, liability_probability)

    # Collect all assumptions
    all_assumptions = []
    for c in all_components:
        all_assumptions.extend(c.assumptions)
    all_assumptions = list(set(all_assumptions))

    return {
        "compensatory": {"low": round(comp_low, 2), "mid": round(comp_mid, 2), "high": round(comp_high, 2)},
        "punitive": {"low": round(pun_low, 2), "mid": round(pun_mid, 2), "high": round(pun_high, 2)},
        "statutory": {"low": round(stat_low, 2), "mid": round(stat_mid, 2), "high": round(stat_high, 2)},
        "total": {"low": round(total_low, 2), "mid": round(total_mid, 2), "high": round(total_high, 2)},
        "liability_probability": liability_probability,
        "expected_value": expected_value,
        "components": [
            {
                "category": c.category,
                "subcategory": c.subcategory,
                "description": c.description,
                "low": c.low,
                "mid": c.mid,
                "high": c.high,
                "methodology": c.methodology,
            }
            for c in all_components
        ],
        "assumptions": all_assumptions,
    }
