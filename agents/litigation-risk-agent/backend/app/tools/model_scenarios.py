"""Tool: Monte Carlo scenario modeling for outcome ranges."""

from __future__ import annotations

import math
import random
from typing import Any, Optional


def run_monte_carlo(
    liability_probability: float,
    damages_mean: float,
    damages_std: float,
    num_simulations: int = 10000,
    duration_mean_months: int = 24,
    duration_std_months: int = 8,
    defense_cost_per_month: float = 25000,
    settlement_factor: float = 0.65,
    include_settlement: bool = True,
    seed: Optional[int] = None,
) -> dict[str, Any]:
    """Run Monte Carlo simulations for litigation outcome modeling.

    Uses probability distributions for key variables:
    - Liability: Bernoulli(p) for win/loss
    - Damages: LogNormal for amount (always positive, right-skewed)
    - Duration: Normal(truncated) for time to resolution

    Args:
        liability_probability: Probability of finding liability (0-1).
        damages_mean: Mean expected damages.
        damages_std: Standard deviation of damages.
        num_simulations: Number of simulations to run.
        duration_mean_months: Mean months to resolution.
        duration_std_months: Std deviation of duration.
        defense_cost_per_month: Monthly defense cost rate.
        settlement_factor: Settlement as fraction of expected judgment.
        include_settlement: Whether to include settlement path.
        seed: Random seed for reproducibility.

    Returns:
        Simulation results with statistics, histogram, and tornado data.
    """
    if seed is not None:
        random.seed(seed)

    # Convert normal params to lognormal params
    # LogNormal: if X ~ LN(mu, sigma), then E[X] = exp(mu + sigma^2/2)
    # Var[X] = (exp(sigma^2) - 1) * exp(2*mu + sigma^2)
    if damages_mean <= 0:
        damages_mean = 1_000_000
    if damages_std <= 0:
        damages_std = damages_mean * 0.5

    cv = damages_std / damages_mean
    sigma_sq = math.log(1 + cv ** 2)
    sigma = math.sqrt(sigma_sq)
    mu = math.log(damages_mean) - sigma_sq / 2

    outcomes = []
    trial_outcomes = []
    settlement_outcomes = []

    for _ in range(num_simulations):
        # Simulate liability determination
        liable = random.random() < liability_probability

        # Simulate damages (lognormal)
        damages = math.exp(random.gauss(mu, sigma))

        # Simulate duration (truncated normal, min 3 months)
        duration = max(3, random.gauss(duration_mean_months, duration_std_months))

        # Defense costs
        defense_costs = duration * defense_cost_per_month

        if liable:
            trial_total = damages + defense_costs
        else:
            trial_total = defense_costs  # Only pay defense costs if we win

        trial_outcomes.append(trial_total)

        if include_settlement:
            # Settlement path: settle at fraction of expected value, plus some defense costs
            settle_time = duration * 0.4  # Settle earlier
            settle_defense = settle_time * defense_cost_per_month
            settle_amount = damages * liability_probability * settlement_factor
            settle_total = settle_amount + settle_defense
            settlement_outcomes.append(settle_total)
            # Use the lower cost path for each simulation
            outcome = min(trial_total, settle_total)
        else:
            outcome = trial_total

        outcomes.append(outcome)

    # Statistics
    outcomes.sort()
    n = len(outcomes)

    expected_value = sum(outcomes) / n
    median = outcomes[n // 2]

    p5 = outcomes[int(n * 0.05)]
    p25 = outcomes[int(n * 0.25)]
    p75 = outcomes[int(n * 0.75)]
    p95 = outcomes[int(n * 0.95)]

    # VaR at 95% confidence (95th percentile of loss)
    var_95 = p95

    # CVaR (Conditional VaR): average of losses exceeding VaR
    tail_start = int(n * 0.95)
    tail_values = outcomes[tail_start:]
    cvar_95 = sum(tail_values) / len(tail_values) if tail_values else var_95

    # Probability of loss exceeding certain thresholds
    prob_loss = sum(1 for o in outcomes if o > 0) / n

    # Histogram
    num_bins = 30
    min_val = outcomes[0]
    max_val = outcomes[-1]
    bin_width = (max_val - min_val) / num_bins if max_val > min_val else 1
    histogram_bins = [min_val + i * bin_width for i in range(num_bins + 1)]
    histogram_counts = [0] * num_bins

    for val in outcomes:
        bin_idx = min(int((val - min_val) / bin_width), num_bins - 1) if bin_width > 0 else 0
        histogram_counts[bin_idx] += 1

    # Scenario comparison
    trial_ev = sum(trial_outcomes) / len(trial_outcomes) if trial_outcomes else 0
    scenarios = [
        {
            "name": "Trial Path",
            "expected_value": round(trial_ev, 2),
            "p5": round(sorted(trial_outcomes)[int(len(trial_outcomes) * 0.05)], 2) if trial_outcomes else 0,
            "p95": round(sorted(trial_outcomes)[int(len(trial_outcomes) * 0.95)], 2) if trial_outcomes else 0,
        },
    ]
    if include_settlement and settlement_outcomes:
        settle_ev = sum(settlement_outcomes) / len(settlement_outcomes)
        scenarios.append({
            "name": "Settlement Path",
            "expected_value": round(settle_ev, 2),
            "p5": round(sorted(settlement_outcomes)[int(len(settlement_outcomes) * 0.05)], 2),
            "p95": round(sorted(settlement_outcomes)[int(len(settlement_outcomes) * 0.95)], 2),
        })

    return {
        "num_simulations": num_simulations,
        "expected_value": round(expected_value, 2),
        "median": round(median, 2),
        "percentile_5": round(p5, 2),
        "percentile_25": round(p25, 2),
        "percentile_75": round(p75, 2),
        "percentile_95": round(p95, 2),
        "var_95": round(var_95, 2),
        "cvar_95": round(cvar_95, 2),
        "probability_of_loss": round(prob_loss, 4),
        "histogram_bins": [round(b, 2) for b in histogram_bins],
        "histogram_counts": histogram_counts,
        "scenario_comparison": scenarios,
    }


def compute_tornado_sensitivity(
    base_params: dict[str, float],
    param_ranges: dict[str, tuple[float, float]],
    num_simulations: int = 5000,
    seed: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Compute tornado chart sensitivity analysis.

    For each parameter, run simulations at the low and high end of its range
    while holding other parameters at their base values.

    Args:
        base_params: Base parameter values.
        param_ranges: Dictionary of parameter name -> (low, high) range.
        num_simulations: Simulations per scenario.
        seed: Random seed.

    Returns:
        Sorted list of factors by impact, suitable for tornado chart.
    """
    # Run base case
    base_result = run_monte_carlo(
        liability_probability=base_params.get("liability_probability", 0.5),
        damages_mean=base_params.get("damages_mean", 1_000_000),
        damages_std=base_params.get("damages_std", 500_000),
        num_simulations=num_simulations,
        duration_mean_months=int(base_params.get("duration_mean_months", 24)),
        include_settlement=False,
        seed=seed,
    )
    base_ev = base_result["expected_value"]

    sensitivities = []
    for param_name, (low_val, high_val) in param_ranges.items():
        # Low scenario
        low_params = dict(base_params)
        low_params[param_name] = low_val
        low_result = run_monte_carlo(
            liability_probability=low_params.get("liability_probability", 0.5),
            damages_mean=low_params.get("damages_mean", 1_000_000),
            damages_std=low_params.get("damages_std", 500_000),
            num_simulations=num_simulations,
            duration_mean_months=int(low_params.get("duration_mean_months", 24)),
            include_settlement=False,
            seed=seed,
        )

        # High scenario
        high_params = dict(base_params)
        high_params[param_name] = high_val
        high_result = run_monte_carlo(
            liability_probability=high_params.get("liability_probability", 0.5),
            damages_mean=high_params.get("damages_mean", 1_000_000),
            damages_std=high_params.get("damages_std", 500_000),
            num_simulations=num_simulations,
            duration_mean_months=int(high_params.get("duration_mean_months", 24)),
            include_settlement=False,
            seed=seed,
        )

        low_ev = low_result["expected_value"]
        high_ev = high_result["expected_value"]
        swing = abs(high_ev - low_ev)

        sensitivities.append({
            "factor": param_name,
            "low_value": low_val,
            "high_value": high_val,
            "low_ev": round(low_ev, 2),
            "high_ev": round(high_ev, 2),
            "base_ev": round(base_ev, 2),
            "swing": round(swing, 2),
        })

    sensitivities.sort(key=lambda x: x["swing"], reverse=True)
    return sensitivities


async def model_scenarios_tool(
    liability_probability: float,
    damages_mean: float,
    damages_std: float,
    num_simulations: int = 10000,
    duration_mean_months: int = 24,
    include_settlement: bool = True,
    seed: Optional[int] = None,
) -> dict[str, Any]:
    """Run Monte Carlo scenario modeling with tornado sensitivity analysis.

    Returns simulation statistics, histogram data, scenario comparison,
    and tornado chart sensitivity data.
    """
    # Run main simulation
    simulation = run_monte_carlo(
        liability_probability=liability_probability,
        damages_mean=damages_mean,
        damages_std=damages_std,
        num_simulations=num_simulations,
        duration_mean_months=duration_mean_months,
        include_settlement=include_settlement,
        seed=seed,
    )

    # Run tornado sensitivity analysis
    base_params = {
        "liability_probability": liability_probability,
        "damages_mean": damages_mean,
        "damages_std": damages_std,
        "duration_mean_months": float(duration_mean_months),
    }
    param_ranges = {
        "liability_probability": (max(0.05, liability_probability - 0.2), min(0.95, liability_probability + 0.2)),
        "damages_mean": (damages_mean * 0.5, damages_mean * 1.5),
        "damages_std": (damages_std * 0.5, damages_std * 1.5),
        "duration_mean_months": (max(6, duration_mean_months - 12), duration_mean_months + 12),
    }

    tornado = compute_tornado_sensitivity(
        base_params=base_params,
        param_ranges=param_ranges,
        num_simulations=min(5000, num_simulations),
        seed=seed,
    )

    simulation["tornado_factors"] = tornado
    return simulation
