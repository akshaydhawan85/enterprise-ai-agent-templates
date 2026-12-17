"""MCP tool handlers that bridge to the backend services."""

from __future__ import annotations

import sys
import os
from typing import Any

# Add the backend to the path so we can reuse services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.risk_scorer import score_case_risk, calibrate_score_for_case_type
from app.services.damages_estimator import estimate_full_damages
from app.services.settlement_advisor import compute_settlement_analysis
from app.services.precedent_analyzer import search_precedents, compute_outcome_statistics, analyze_trends
from app.services.reserve_calculator import compute_full_reserve
from app.tools.model_scenarios import run_monte_carlo, compute_tornado_sensitivity
from app.tools.assess_liability import CASE_TYPE_DEFAULTS


async def handle_assess_risk(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle assess_litigation_risk tool call."""
    case_type = arguments.get("case_type", "contract")
    factors = dict(CASE_TYPE_DEFAULTS.get(case_type, CASE_TYPE_DEFAULTS["contract"]))

    risk_result = score_case_risk(factors)
    calibrated = calibrate_score_for_case_type(
        risk_result["overall_score"], case_type, factors
    )

    return {
        "overall_score": calibrated,
        "risk_level": risk_result["risk_level"],
        "confidence": risk_result["confidence"],
        "categories": risk_result["categories"],
        "recommendations": risk_result["recommendations"],
        "case_type": case_type,
        "jurisdiction": arguments.get("jurisdiction"),
    }


async def handle_estimate_damages(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle estimate_litigation_damages tool call."""
    return estimate_full_damages(
        claimed_amount=arguments["claimed_amount"],
        claim_types=arguments["claim_types"],
        jurisdiction_state=arguments.get("jurisdiction_state"),
        num_plaintiffs=arguments.get("num_plaintiffs", 1),
        liability_probability=arguments.get("liability_probability", 0.5),
    )


async def handle_calculate_settlement(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle calculate_settlement_range tool call."""
    return compute_settlement_analysis(
        expected_judgment=arguments["expected_judgment"],
        probability_of_liability=arguments["probability_of_liability"],
        defense_costs=arguments["defense_costs"],
        plaintiff_costs=arguments.get("defense_costs", 500000) * 0.6,
        time_to_trial_months=arguments.get("time_to_trial_months", 24),
    )


async def handle_search_precedents(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle search_case_precedents tool call."""
    precedents = search_precedents(
        case_type=arguments["case_type"],
        claim_types=arguments["claim_types"],
        fact_tags=arguments.get("fact_tags", []),
        jurisdiction=arguments.get("jurisdiction"),
    )
    outcome_stats = compute_outcome_statistics(
        case_type=arguments["case_type"],
        claim_types=arguments["claim_types"],
    )
    trends = analyze_trends(
        case_type=arguments["case_type"],
        claim_types=arguments["claim_types"],
    )
    return {
        "precedents": precedents,
        "outcome_statistics": outcome_stats,
        "trend_analysis": trends,
    }


async def handle_estimate_reserves(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle estimate_litigation_reserves tool call."""
    return compute_full_reserve(
        case_title=arguments["case_title"],
        case_type=arguments.get("case_type", "contract"),
        damages_low=arguments["damages_low"],
        damages_mid=arguments["damages_mid"],
        damages_high=arguments["damages_high"],
        remaining_defense_costs=arguments.get("remaining_defense_costs", 200000),
        probability_of_loss=arguments["probability_of_loss"],
        quarter=arguments.get("quarter", "2024Q4"),
        standard=arguments.get("standard", "ASC 450"),
    )


async def handle_run_monte_carlo(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle run_monte_carlo_simulation tool call."""
    result = run_monte_carlo(
        liability_probability=arguments["liability_probability"],
        damages_mean=arguments["damages_mean"],
        damages_std=arguments["damages_std"],
        num_simulations=arguments.get("num_simulations", 10000),
        seed=arguments.get("seed"),
    )

    # Add tornado sensitivity
    base_params = {
        "liability_probability": arguments["liability_probability"],
        "damages_mean": arguments["damages_mean"],
        "damages_std": arguments["damages_std"],
        "duration_mean_months": 24.0,
    }
    param_ranges = {
        "liability_probability": (
            max(0.05, arguments["liability_probability"] - 0.2),
            min(0.95, arguments["liability_probability"] + 0.2),
        ),
        "damages_mean": (arguments["damages_mean"] * 0.5, arguments["damages_mean"] * 1.5),
        "damages_std": (arguments["damages_std"] * 0.5, arguments["damages_std"] * 1.5),
    }
    tornado = compute_tornado_sensitivity(base_params, param_ranges, num_simulations=3000)
    result["tornado_factors"] = tornado

    return result
