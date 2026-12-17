"""Tests for model_scenarios.py - 18 tests covering Monte Carlo and sensitivity."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.tools.model_scenarios import run_monte_carlo, compute_tornado_sensitivity


class TestMonteCarlo:
    def test_returns_statistics(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=42)
        assert "expected_value" in result
        assert "median" in result
        assert "var_95" in result
        assert "cvar_95" in result

    def test_expected_value_positive(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=42)
        assert result["expected_value"] > 0

    def test_var_greater_than_median(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=5000, seed=42)
        assert result["var_95"] >= result["median"]

    def test_cvar_greater_than_var(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=5000, seed=42)
        assert result["cvar_95"] >= result["var_95"]

    def test_percentile_ordering(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=5000, seed=42)
        assert result["percentile_5"] <= result["percentile_25"]
        assert result["percentile_25"] <= result["median"]
        assert result["median"] <= result["percentile_75"]
        assert result["percentile_75"] <= result["percentile_95"]

    def test_histogram_bins_populated(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=42)
        assert len(result["histogram_bins"]) > 0
        assert len(result["histogram_counts"]) > 0
        assert sum(result["histogram_counts"]) == 1000

    def test_higher_probability_increases_expected_value(self):
        low = run_monte_carlo(0.3, 1_000_000, 500_000, num_simulations=5000, seed=42)
        high = run_monte_carlo(0.8, 1_000_000, 500_000, num_simulations=5000, seed=42)
        assert high["expected_value"] > low["expected_value"]

    def test_seed_reproducibility(self):
        r1 = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=123)
        r2 = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=123)
        assert r1["expected_value"] == r2["expected_value"]

    def test_settlement_path_included(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, include_settlement=True, seed=42)
        names = [s["name"] for s in result["scenario_comparison"]]
        assert "Settlement Path" in names

    def test_no_settlement_path_when_excluded(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, include_settlement=False, seed=42)
        names = [s["name"] for s in result["scenario_comparison"]]
        assert "Settlement Path" not in names

    def test_probability_of_loss_bounded(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=1000, seed=42)
        assert 0.0 <= result["probability_of_loss"] <= 1.0

    def test_small_simulations_still_works(self):
        result = run_monte_carlo(0.5, 1_000_000, 500_000, num_simulations=100, seed=42)
        assert result["expected_value"] > 0

    def test_zero_damages_mean_uses_default(self):
        result = run_monte_carlo(0.5, 0, 500_000, num_simulations=100, seed=42)
        assert result["expected_value"] > 0  # Default 1M used


class TestTornadoSensitivity:
    def test_returns_factors(self):
        base = {"liability_probability": 0.5, "damages_mean": 1_000_000, "damages_std": 500_000, "duration_mean_months": 24.0}
        ranges = {
            "liability_probability": (0.3, 0.7),
            "damages_mean": (500_000, 1_500_000),
        }
        result = compute_tornado_sensitivity(base, ranges, num_simulations=500, seed=42)
        assert len(result) == 2

    def test_sorted_by_swing(self):
        base = {"liability_probability": 0.5, "damages_mean": 1_000_000, "damages_std": 500_000, "duration_mean_months": 24.0}
        ranges = {
            "liability_probability": (0.3, 0.7),
            "damages_mean": (500_000, 1_500_000),
            "damages_std": (250_000, 750_000),
        }
        result = compute_tornado_sensitivity(base, ranges, num_simulations=500, seed=42)
        swings = [r["swing"] for r in result]
        assert swings == sorted(swings, reverse=True)

    def test_swing_is_positive(self):
        base = {"liability_probability": 0.5, "damages_mean": 1_000_000, "damages_std": 500_000, "duration_mean_months": 24.0}
        ranges = {"liability_probability": (0.3, 0.7)}
        result = compute_tornado_sensitivity(base, ranges, num_simulations=500, seed=42)
        for r in result:
            assert r["swing"] >= 0

    def test_has_required_fields(self):
        base = {"liability_probability": 0.5, "damages_mean": 1_000_000, "damages_std": 500_000, "duration_mean_months": 24.0}
        ranges = {"liability_probability": (0.3, 0.7)}
        result = compute_tornado_sensitivity(base, ranges, num_simulations=500, seed=42)
        assert "factor" in result[0]
        assert "low_ev" in result[0]
        assert "high_ev" in result[0]
        assert "base_ev" in result[0]
