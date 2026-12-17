"""Settlement strategy analysis: BATNA/ZOPA, Nash bargaining, decision trees.

Provides comprehensive settlement range calculation and strategy advice
for litigation risk assessment.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class LitigationCostProjection:
    """Projected litigation costs by phase."""
    phase: str
    cost_low: float
    cost_mid: float
    cost_high: float
    duration_months: int
    description: str = ""


# Default cost templates by case complexity
COST_TEMPLATES = {
    "simple": [
        LitigationCostProjection("pre_filing", 25_000, 50_000, 100_000, 3, "Pre-suit investigation and demand"),
        LitigationCostProjection("pleadings", 30_000, 60_000, 120_000, 4, "Complaint, answer, motions to dismiss"),
        LitigationCostProjection("discovery", 75_000, 150_000, 300_000, 8, "Document review, depositions, interrogatories"),
        LitigationCostProjection("pre_trial", 40_000, 80_000, 150_000, 3, "Summary judgment, expert reports, Daubert"),
        LitigationCostProjection("trial", 50_000, 100_000, 200_000, 1, "Trial preparation and trial"),
        LitigationCostProjection("appeal", 30_000, 60_000, 120_000, 12, "Post-trial motions and appeal"),
    ],
    "complex": [
        LitigationCostProjection("pre_filing", 50_000, 100_000, 250_000, 4, "Pre-suit investigation, regulatory review"),
        LitigationCostProjection("pleadings", 75_000, 150_000, 350_000, 6, "Complex pleadings, multiple motions"),
        LitigationCostProjection("discovery", 250_000, 500_000, 1_500_000, 14, "e-Discovery, expert discovery, 30+ depositions"),
        LitigationCostProjection("pre_trial", 100_000, 200_000, 500_000, 4, "Daubert battles, class certification, summary judgment"),
        LitigationCostProjection("trial", 150_000, 300_000, 750_000, 2, "Multi-week trial with experts"),
        LitigationCostProjection("appeal", 75_000, 150_000, 350_000, 18, "Appellate briefing and oral argument"),
    ],
    "mega": [
        LitigationCostProjection("pre_filing", 100_000, 250_000, 500_000, 6, "Major investigation, document preservation"),
        LitigationCostProjection("pleadings", 200_000, 400_000, 800_000, 8, "MDL proceedings, bellwether selection"),
        LitigationCostProjection("discovery", 1_000_000, 2_500_000, 5_000_000, 24, "Massive e-discovery, 100+ depositions"),
        LitigationCostProjection("pre_trial", 300_000, 600_000, 1_500_000, 6, "Bellwether trials, science days"),
        LitigationCostProjection("trial", 500_000, 1_000_000, 2_500_000, 3, "Multi-week trial with extensive experts"),
        LitigationCostProjection("appeal", 200_000, 400_000, 800_000, 24, "Complex appellate proceedings"),
    ],
}


def determine_complexity(
    claimed_damages: float,
    num_plaintiffs: int,
    is_class_action: bool,
    claim_types: list[str],
) -> str:
    """Determine case complexity tier for cost projection.

    Returns:
        "simple", "complex", or "mega"
    """
    if is_class_action or num_plaintiffs > 100:
        return "mega"
    if claimed_damages > 50_000_000 or num_plaintiffs > 10:
        return "mega"
    if claimed_damages > 5_000_000 or any(ct in ["antitrust", "securities", "patent"] for ct in claim_types):
        return "complex"
    return "simple"


def project_litigation_costs(
    complexity: str = "complex",
    current_stage: str = "pleadings",
    custom_costs: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Project remaining litigation costs from current stage forward.

    Args:
        complexity: Case complexity tier.
        current_stage: Current litigation stage.
        custom_costs: Optional custom cost overrides by phase.

    Returns:
        Dictionary with phase-by-phase and total cost projections.
    """
    template = COST_TEMPLATES.get(complexity, COST_TEMPLATES["complex"])
    stages = [p.phase for p in template]

    # Find current stage index
    try:
        start_idx = stages.index(current_stage)
    except ValueError:
        start_idx = 0

    # Only project costs for remaining phases
    remaining = template[start_idx:]
    phases = []
    total_low, total_mid, total_high = 0.0, 0.0, 0.0
    total_months = 0

    for phase in remaining:
        cost_low = phase.cost_low
        cost_mid = phase.cost_mid
        cost_high = phase.cost_high

        if custom_costs and phase.phase in custom_costs:
            cost_mid = custom_costs[phase.phase]
            cost_low = cost_mid * 0.5
            cost_high = cost_mid * 2.0

        phases.append({
            "phase": phase.phase,
            "cost_low": round(cost_low, 2),
            "cost_mid": round(cost_mid, 2),
            "cost_high": round(cost_high, 2),
            "duration_months": phase.duration_months,
            "description": phase.description,
        })
        total_low += cost_low
        total_mid += cost_mid
        total_high += cost_high
        total_months += phase.duration_months

    return {
        "complexity": complexity,
        "current_stage": current_stage,
        "phases": phases,
        "total_low": round(total_low, 2),
        "total_mid": round(total_mid, 2),
        "total_high": round(total_high, 2),
        "total_duration_months": total_months,
    }


def calculate_batna(
    expected_judgment: float,
    probability_of_winning: float,
    remaining_litigation_costs: float,
    time_to_resolution_months: int,
    discount_rate: float = 0.05,
    is_defendant: bool = True,
) -> float:
    """Calculate Best Alternative to Negotiated Agreement.

    For defendant: BATNA = expected loss if no settlement
    For plaintiff: BATNA = expected gain if no settlement

    Args:
        expected_judgment: Expected judgment amount if case goes to trial.
        probability_of_winning: Probability the calculating party wins at trial.
        remaining_litigation_costs: Remaining costs to complete litigation.
        time_to_resolution_months: Months until expected resolution.
        discount_rate: Annual discount rate for time value of money.
        is_defendant: Whether calculating for defendant (True) or plaintiff (False).

    Returns:
        BATNA value (positive = exposure for defendant, expected recovery for plaintiff).
    """
    # Discount future judgment to present value
    years = time_to_resolution_months / 12.0
    discount_factor = 1.0 / ((1.0 + discount_rate) ** years)
    present_value_judgment = expected_judgment * discount_factor

    if is_defendant:
        # Defendant's BATNA = expected loss = (prob of losing × judgment) + litigation costs
        prob_losing = 1.0 - probability_of_winning
        batna = (prob_losing * present_value_judgment) + remaining_litigation_costs
    else:
        # Plaintiff's BATNA = expected gain = (prob of winning × judgment) - litigation costs
        batna = (probability_of_winning * present_value_judgment) - remaining_litigation_costs

    return round(batna, 2)


def calculate_zopa(
    defendant_batna: float,
    plaintiff_batna: float,
) -> dict[str, Any]:
    """Calculate Zone of Possible Agreement.

    ZOPA exists when defendant's maximum willingness to pay exceeds
    plaintiff's minimum willingness to accept.

    Args:
        defendant_batna: Defendant's BATNA (max they'd pay).
        plaintiff_batna: Plaintiff's BATNA (min they'd accept).

    Returns:
        Dictionary with ZOPA boundaries and whether it exists.
    """
    zopa_exists = defendant_batna > plaintiff_batna

    if zopa_exists:
        zopa_low = plaintiff_batna
        zopa_high = defendant_batna
        zopa_size = zopa_high - zopa_low
    else:
        # No ZOPA: parties too far apart
        zopa_low = 0.0
        zopa_high = 0.0
        zopa_size = 0.0

    return {
        "zopa_exists": zopa_exists,
        "zopa_low": round(zopa_low, 2),
        "zopa_high": round(zopa_high, 2),
        "zopa_size": round(zopa_size, 2),
        "defendant_batna": round(defendant_batna, 2),
        "plaintiff_batna": round(plaintiff_batna, 2),
        "gap": round(plaintiff_batna - defendant_batna, 2) if not zopa_exists else 0.0,
    }


def nash_bargaining_solution(
    defendant_batna: float,
    plaintiff_batna: float,
    defendant_bargaining_power: float = 0.5,
) -> float:
    """Calculate Nash Bargaining Solution: fair split point.

    The Nash Bargaining Solution maximizes the product of both parties'
    gains relative to their BATNAs.

    Args:
        defendant_batna: Defendant's BATNA (their disagreement payoff).
        plaintiff_batna: Plaintiff's BATNA (their disagreement payoff).
        defendant_bargaining_power: Defendant's relative bargaining power (0-1).

    Returns:
        Nash bargaining solution point (settlement amount).
    """
    if defendant_batna <= plaintiff_batna:
        # No ZOPA; Nash point is midpoint of BATNAs
        return round((defendant_batna + plaintiff_batna) / 2.0, 2)

    # Nash solution: plaintiff_batna + defendant_power * (defendant_batna - plaintiff_batna)
    plaintiff_power = 1.0 - defendant_bargaining_power
    nash_point = plaintiff_batna + plaintiff_power * (defendant_batna - plaintiff_batna)
    return round(nash_point, 2)


def build_decision_tree(
    expected_judgment: float,
    probability_of_liability: float,
    defense_costs_to_trial: float,
    plaintiff_costs_to_trial: float,
    probability_of_appeal: float = 0.3,
    appeal_reversal_rate: float = 0.15,
    appeal_costs: float = 100_000,
    settlement_amount: Optional[float] = None,
) -> dict[str, Any]:
    """Build a litigation decision tree with probability nodes.

    Creates a tree with three main branches:
    1. Settle now
    2. Go to trial
    3. Trial + potential appeal

    Returns:
        Decision tree structure with expected values at each node.
    """
    # Branch 1: Settle now
    settle_value = settlement_amount or (expected_judgment * probability_of_liability * 0.7)
    settle_node = {
        "node": "settle_now",
        "type": "decision",
        "cost": round(settle_value, 2),
        "probability": 1.0,
        "expected_value": round(settle_value, 2),
        "description": "Settle at recommended amount",
    }

    # Branch 2: Go to trial (defendant perspective: what they might pay)
    trial_win = {
        "node": "trial_defendant_wins",
        "type": "outcome",
        "cost": round(defense_costs_to_trial, 2),
        "probability": round(1.0 - probability_of_liability, 3),
        "expected_value": round((1.0 - probability_of_liability) * defense_costs_to_trial, 2),
        "description": "Defense verdict: pay only litigation costs",
    }
    trial_lose = {
        "node": "trial_plaintiff_wins",
        "type": "outcome",
        "cost": round(expected_judgment + defense_costs_to_trial, 2),
        "probability": round(probability_of_liability, 3),
        "expected_value": round(probability_of_liability * (expected_judgment + defense_costs_to_trial), 2),
        "description": "Plaintiff verdict: judgment + litigation costs",
    }
    trial_ev = trial_win["expected_value"] + trial_lose["expected_value"]

    trial_node = {
        "node": "go_to_trial",
        "type": "chance",
        "expected_value": round(trial_ev, 2),
        "children": [trial_win, trial_lose],
        "description": "Proceed to trial",
    }

    # Branch 3: Trial + Appeal
    appeal_affirm = {
        "node": "appeal_affirmed",
        "type": "outcome",
        "probability": round(1.0 - appeal_reversal_rate, 3),
        "cost": round(expected_judgment + defense_costs_to_trial + appeal_costs, 2),
    }
    appeal_reverse = {
        "node": "appeal_reversed",
        "type": "outcome",
        "probability": round(appeal_reversal_rate, 3),
        "cost": round(defense_costs_to_trial + appeal_costs, 2),
    }

    # Expected value of appeal (only relevant if we lost at trial)
    appeal_ev = (
        probability_of_liability * probability_of_appeal * (
            appeal_affirm["probability"] * appeal_affirm["cost"] +
            appeal_reverse["probability"] * appeal_reverse["cost"]
        ) +
        probability_of_liability * (1.0 - probability_of_appeal) * (expected_judgment + defense_costs_to_trial) +
        (1.0 - probability_of_liability) * defense_costs_to_trial
    )

    appeal_node = {
        "node": "trial_with_appeal",
        "type": "chance",
        "expected_value": round(appeal_ev, 2),
        "children": [appeal_affirm, appeal_reverse],
        "description": "Trial with potential appeal",
    }

    # Overall tree
    optimal = min(
        [("settle", settle_node["expected_value"]),
         ("trial", trial_node["expected_value"]),
         ("trial_with_appeal", appeal_node["expected_value"])],
        key=lambda x: x[1],
    )

    return {
        "branches": [settle_node, trial_node, appeal_node],
        "optimal_strategy": optimal[0],
        "optimal_expected_value": round(optimal[1], 2),
        "settlement_advantage": round(trial_node["expected_value"] - settle_node["expected_value"], 2),
    }


def generate_scenarios(
    expected_judgment: float,
    probability_of_liability: float,
    defense_costs: float,
    settlement_range_low: float,
    settlement_range_high: float,
) -> list[dict[str, Any]]:
    """Generate scenario comparison for different strategies.

    Compares: early settlement, late settlement, trial win, trial loss.
    """
    scenarios = [
        {
            "name": "Early Settlement",
            "description": "Settle immediately within recommended range",
            "total_cost": round(settlement_range_low + defense_costs * 0.2, 2),
            "probability": 0.85,  # High likelihood of achieving
            "time_months": 3,
            "risk_level": "low",
            "pros": ["Certainty of outcome", "Low transaction costs", "No precedent risk"],
            "cons": ["Paying without proving liability", "May encourage future claims"],
        },
        {
            "name": "Late Settlement (Post-Discovery)",
            "description": "Settle after discovery reveals case strength",
            "total_cost": round((settlement_range_low + settlement_range_high) / 2 + defense_costs * 0.6, 2),
            "probability": 0.70,
            "time_months": 18,
            "risk_level": "moderate",
            "pros": ["Better information for negotiation", "Possible stronger position"],
            "cons": ["Higher litigation costs", "Discovery risks", "Longer duration"],
        },
        {
            "name": "Trial - Favorable Verdict",
            "description": "Win at trial with defense verdict",
            "total_cost": round(defense_costs, 2),
            "probability": round(1.0 - probability_of_liability, 2),
            "time_months": 30,
            "risk_level": "moderate",
            "pros": ["No damages payment", "Favorable precedent", "Deterrent effect"],
            "cons": ["Full litigation costs", "Risk of adverse verdict", "Business disruption"],
        },
        {
            "name": "Trial - Adverse Verdict",
            "description": "Lose at trial with plaintiff verdict",
            "total_cost": round(expected_judgment + defense_costs, 2),
            "probability": round(probability_of_liability, 2),
            "time_months": 30,
            "risk_level": "critical",
            "pros": ["Exhausted all defenses"],
            "cons": ["Maximum financial exposure", "Bad precedent", "Reputational damage"],
        },
    ]
    return scenarios


def compute_settlement_analysis(
    expected_judgment: float,
    probability_of_liability: float,
    defense_costs: float,
    plaintiff_costs: float,
    time_to_trial_months: int = 24,
    discount_rate: float = 0.05,
    defendant_bargaining_power: float = 0.5,
    current_stage: str = "pleadings",
    complexity: str = "complex",
) -> dict[str, Any]:
    """Main entry point: compute full settlement analysis.

    Returns:
        Dictionary with BATNA, ZOPA, Nash point, decision tree, scenarios, and recommendation.
    """
    # Calculate BATNAs
    defendant_batna = calculate_batna(
        expected_judgment=expected_judgment,
        probability_of_winning=1.0 - probability_of_liability,
        remaining_litigation_costs=defense_costs,
        time_to_resolution_months=time_to_trial_months,
        discount_rate=discount_rate,
        is_defendant=True,
    )

    plaintiff_batna = calculate_batna(
        expected_judgment=expected_judgment,
        probability_of_winning=probability_of_liability,
        remaining_litigation_costs=plaintiff_costs,
        time_to_resolution_months=time_to_trial_months,
        discount_rate=discount_rate,
        is_defendant=False,
    )

    # Calculate ZOPA
    zopa = calculate_zopa(defendant_batna, plaintiff_batna)

    # Nash bargaining solution
    nash = nash_bargaining_solution(defendant_batna, plaintiff_batna, defendant_bargaining_power)

    # Recommended settlement range
    if zopa["zopa_exists"]:
        rec_low = zopa["zopa_low"] + (zopa["zopa_size"] * 0.25)
        rec_high = zopa["zopa_low"] + (zopa["zopa_size"] * 0.75)
    else:
        # No ZOPA: recommend based on Nash point
        rec_low = nash * 0.85
        rec_high = nash * 1.15

    # Decision tree
    settlement_amount = (rec_low + rec_high) / 2.0
    decision_tree = build_decision_tree(
        expected_judgment=expected_judgment,
        probability_of_liability=probability_of_liability,
        defense_costs_to_trial=defense_costs,
        plaintiff_costs_to_trial=plaintiff_costs,
        settlement_amount=settlement_amount,
    )

    # Cost projection
    cost_projection = project_litigation_costs(complexity, current_stage)

    # Scenarios
    scenarios = generate_scenarios(
        expected_judgment=expected_judgment,
        probability_of_liability=probability_of_liability,
        defense_costs=defense_costs,
        settlement_range_low=rec_low,
        settlement_range_high=rec_high,
    )

    # Generate recommendation
    if zopa["zopa_exists"] and probability_of_liability > 0.5:
        recommendation = (
            f"Settlement recommended in range ${rec_low:,.0f} - ${rec_high:,.0f}. "
            f"ZOPA exists with size ${zopa['zopa_size']:,.0f}. "
            f"Nash bargaining point: ${nash:,.0f}. "
            f"Settlement saves estimated ${decision_tree['settlement_advantage']:,.0f} vs. trial path."
        )
        confidence = 0.8
    elif zopa["zopa_exists"]:
        recommendation = (
            f"Settlement possible in range ${rec_low:,.0f} - ${rec_high:,.0f}. "
            f"Moderate liability risk ({probability_of_liability:.0%}) suggests exploring negotiation. "
            f"Decision tree favors: {decision_tree['optimal_strategy']}."
        )
        confidence = 0.6
    else:
        recommendation = (
            f"No ZOPA currently exists (gap: ${abs(zopa['gap']):,.0f}). "
            f"Parties are too far apart for productive settlement discussions. "
            f"Consider further discovery to change case dynamics, or mediation to bridge the gap."
        )
        confidence = 0.4

    return {
        "defendant_batna": defendant_batna,
        "plaintiff_batna": plaintiff_batna,
        "zopa": zopa,
        "nash_point": nash,
        "recommended_range": {"low": round(rec_low, 2), "high": round(rec_high, 2)},
        "decision_tree": decision_tree,
        "cost_projection": cost_projection,
        "scenarios": scenarios,
        "recommendation": recommendation,
        "confidence": confidence,
    }
