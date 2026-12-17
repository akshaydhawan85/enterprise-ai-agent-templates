"""
Monte Carlo simulation engine for supply chain scenario analysis.

Uses proper statistical distributions:
  - Lead time:  lognormal  (always positive, right-skewed)
  - Demand:     normal     (symmetric around forecast)
  - Supplier reliability:  beta  (bounded 0-1, flexible shape)

Produces confidence intervals for stockout probability, days-of-supply,
cost impact, and delivery delay.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

import numpy as np
from scipy import stats as scipy_stats

from config import settings
from models.schemas import (
    ConfidenceInterval,
    SimulationResult,
    SimulationScenario,
)

logger = logging.getLogger(__name__)


def _confidence_interval(
    samples: np.ndarray,
    confidence: float = 0.95,
) -> ConfidenceInterval:
    """Build a ConfidenceInterval from a 1-D sample array."""
    alpha = 1 - confidence
    lower = float(np.percentile(samples, 100 * alpha / 2))
    upper = float(np.percentile(samples, 100 * (1 - alpha / 2)))
    return ConfidenceInterval(
        mean=float(np.mean(samples)),
        median=float(np.median(samples)),
        std_dev=float(np.std(samples, ddof=1)) if len(samples) > 1 else 0.0,
        lower_bound=lower,
        upper_bound=upper,
        confidence_level=confidence,
        min_value=float(np.min(samples)),
        max_value=float(np.max(samples)),
    )


class SimulationEngine:
    """Monte Carlo simulation for supply chain disruption scenarios."""

    def __init__(self) -> None:
        self.default_iterations = settings.simulation_iterations
        self.confidence_level = settings.simulation_confidence_level

    # ── Distribution parameter helpers ───────────────────────────────

    @staticmethod
    def _lognormal_params(mean: float, std: float) -> tuple[float, float]:
        """
        Convert a desired (arithmetic) mean and std of a lognormal into
        the mu, sigma parameters of the underlying normal.
        """
        variance = std ** 2
        mu = np.log(mean ** 2 / np.sqrt(variance + mean ** 2))
        sigma = np.sqrt(np.log(1 + variance / mean ** 2))
        return float(mu), float(sigma)

    @staticmethod
    def _beta_params(mean: float, std: float) -> tuple[float, float]:
        """
        Convert desired mean (0-1) and std into alpha, beta parameters
        of the Beta distribution.
        """
        mean = np.clip(mean, 0.01, 0.99)
        variance = min(std ** 2, mean * (1 - mean) - 1e-6)
        if variance <= 0:
            variance = 0.001
        common = (mean * (1 - mean) / variance) - 1
        alpha = mean * common
        beta = (1 - mean) * common
        return max(float(alpha), 0.5), max(float(beta), 0.5)

    # ── Core simulation ──────────────────────────────────────────────

    def run(self, scenario: SimulationScenario) -> SimulationResult:
        """
        Execute a Monte Carlo simulation.

        Parameters come from the scenario; any unset values use sensible
        manufacturing defaults.
        """
        start = time.monotonic()
        rng = np.random.default_rng()
        n = scenario.iterations or self.default_iterations
        horizon = scenario.duration_days

        # ── Base parameters (could be enriched from real inventory data) ──
        base_lead_time_mean = 14.0  # days
        base_lead_time_std = 4.0
        base_demand_mean = 100.0    # units / day
        base_demand_std = 20.0
        base_reliability = scenario.supplier_reliability_override or 0.90
        reliability_std = 0.08
        unit_cost = 15.0            # USD per unit
        holding_cost_pct = 0.02     # daily holding cost as % of unit cost
        stockout_penalty = 50.0     # USD per unit short

        # ── Apply scenario modifiers ─────────────────────────────────
        adjusted_lt_mean = base_lead_time_mean * (1 + scenario.lead_time_increase_pct / 100)
        adjusted_lt_std = base_lead_time_std * (1 + scenario.lead_time_increase_pct / 200)
        adjusted_demand_mean = base_demand_mean * (1 + scenario.demand_change_pct / 100)
        adjusted_demand_std = base_demand_std * (1 + abs(scenario.demand_change_pct) / 200)

        # ── Sample distributions ─────────────────────────────────────
        lt_mu, lt_sigma = self._lognormal_params(adjusted_lt_mean, adjusted_lt_std)
        lead_times = rng.lognormal(lt_mu, lt_sigma, size=n)

        daily_demands = rng.normal(adjusted_demand_mean, adjusted_demand_std, size=(n, horizon))
        daily_demands = np.clip(daily_demands, 0, None)  # demand cannot be negative

        a, b = self._beta_params(base_reliability, reliability_std)
        reliabilities = rng.beta(a, b, size=n)

        # ── Simulate each iteration ──────────────────────────────────
        stockout_flags = np.zeros(n, dtype=bool)
        days_of_supply = np.zeros(n)
        cost_impacts = np.zeros(n)
        delivery_delays = np.zeros(n)

        initial_stock = base_demand_mean * base_lead_time_mean * 1.5  # typical safety buffer

        for i in range(n):
            lt = lead_times[i]
            rel = reliabilities[i]
            demand_series = daily_demands[i]

            # Simulate day-by-day inventory
            stock = initial_stock
            total_demand = 0.0
            total_shortfall = 0.0
            order_placed = False
            order_arrival_day = -1
            reorder_point = adjusted_demand_mean * lt

            # Track how many days we have stock
            days_with_stock = 0

            for day in range(horizon):
                d = demand_series[day]
                total_demand += d

                # Check if supplier delivers (reliability governs if order succeeds)
                if order_placed and day >= order_arrival_day:
                    if rng.random() < rel:
                        replenishment = adjusted_demand_mean * lt  # EOQ-style
                        stock += replenishment
                    order_placed = False

                # Consume
                if stock >= d:
                    stock -= d
                    days_with_stock += 1
                else:
                    shortfall = d - stock
                    total_shortfall += shortfall
                    stock = 0
                    stockout_flags[i] = True

                # Reorder logic
                if not order_placed and stock <= reorder_point:
                    order_placed = True
                    # Delivery day = now + lead_time (with some randomness)
                    actual_lt = max(1.0, rng.lognormal(lt_mu, lt_sigma))
                    order_arrival_day = day + int(np.ceil(actual_lt))

            days_of_supply[i] = days_with_stock
            delivery_delays[i] = max(0.0, lead_times[i] - base_lead_time_mean)
            cost_impacts[i] = (
                total_shortfall * stockout_penalty
                + (stock * unit_cost * holding_cost_pct * horizon)
            )

        elapsed = time.monotonic() - start

        # ── Build result ─────────────────────────────────────────────
        stockout_rate = np.mean(stockout_flags)
        stockout_samples = np.array(
            [stockout_rate] * n  # point-estimate replicated for CI structure
        )
        # For a proper CI on a proportion use Wilson interval
        z = scipy_stats.norm.ppf(1 - (1 - self.confidence_level) / 2)
        p_hat = stockout_rate
        denom = 1 + z ** 2 / n
        centre = (p_hat + z ** 2 / (2 * n)) / denom
        margin = z * np.sqrt((p_hat * (1 - p_hat) + z ** 2 / (4 * n)) / n) / denom

        stockout_ci = ConfidenceInterval(
            mean=float(p_hat),
            median=float(p_hat),
            std_dev=float(np.sqrt(p_hat * (1 - p_hat) / n)),
            lower_bound=max(0.0, float(centre - margin)),
            upper_bound=min(1.0, float(centre + margin)),
            confidence_level=self.confidence_level,
            min_value=0.0,
            max_value=1.0,
        )

        # Recommendations based on simulation
        recommendations = self._generate_recommendations(
            stockout_rate=float(stockout_rate),
            mean_delay=float(np.mean(delivery_delays)),
            mean_cost=float(np.mean(cost_impacts)),
            scenario=scenario,
        )

        return SimulationResult(
            id=str(uuid.uuid4()),
            scenario=scenario,
            stockout_probability=stockout_ci,
            days_of_supply=_confidence_interval(days_of_supply, self.confidence_level),
            cost_impact=_confidence_interval(cost_impacts, self.confidence_level),
            delivery_delay_days=_confidence_interval(delivery_delays, self.confidence_level),
            iterations_run=n,
            runtime_seconds=round(elapsed, 3),
            recommendations=recommendations,
        )

    # ── Recommendation generator ─────────────────────────────────────

    @staticmethod
    def _generate_recommendations(
        stockout_rate: float,
        mean_delay: float,
        mean_cost: float,
        scenario: SimulationScenario,
    ) -> list[str]:
        recs: list[str] = []

        if stockout_rate > 0.3:
            recs.append(
                f"CRITICAL: Stockout probability is {stockout_rate:.0%}. "
                "Immediately activate alternative suppliers and increase safety stock."
            )
        elif stockout_rate > 0.1:
            recs.append(
                f"WARNING: Stockout probability is {stockout_rate:.0%}. "
                "Consider expediting open purchase orders and pre-qualifying backup suppliers."
            )

        if mean_delay > 7:
            recs.append(
                f"Average delivery delay of {mean_delay:.1f} days exceeds threshold. "
                "Evaluate air-freight for critical materials or shift to regional suppliers."
            )

        if mean_cost > 100_000:
            recs.append(
                f"Mean cost impact is ${mean_cost:,.0f}. "
                "Consider hedging strategies or multi-sourcing to reduce exposure."
            )

        if scenario.lead_time_increase_pct > 50:
            recs.append(
                "Lead time increase exceeds 50%. Recommend building strategic buffer "
                "stock equivalent to 2x normal safety stock for affected materials."
            )

        if scenario.demand_change_pct > 20:
            recs.append(
                f"Demand increase of {scenario.demand_change_pct:.0f}% modelled. "
                "Coordinate with sales/marketing to validate forecast and consider "
                "allocation policies for constrained materials."
            )

        if not recs:
            recs.append(
                "Scenario impact is within acceptable limits. Continue monitoring "
                "and maintain current safety stock levels."
            )

        return recs
