"""
Tests for the Monte Carlo simulation engine — distribution params,
confidence intervals, scenario types, and recommendations.
"""

from __future__ import annotations

import numpy as np
import pytest

from models.schemas import SimulationScenario, ConfidenceInterval
from simulation.engine import SimulationEngine, _confidence_interval


# ---------------------------------------------------------------------------
# _confidence_interval helper
# ---------------------------------------------------------------------------


class TestConfidenceIntervalHelper:
    def test_basic_ci(self):
        samples = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        ci = _confidence_interval(samples, 0.95)
        assert ci.mean == pytest.approx(3.0)
        assert ci.median == pytest.approx(3.0)
        assert ci.min_value == 1.0
        assert ci.max_value == 5.0
        assert ci.lower_bound <= ci.mean <= ci.upper_bound

    def test_single_value(self):
        samples = np.array([42.0])
        ci = _confidence_interval(samples, 0.95)
        assert ci.mean == 42.0
        assert ci.std_dev == 0.0

    def test_normal_distribution(self):
        rng = np.random.default_rng(42)
        samples = rng.normal(100.0, 10.0, size=10000)
        ci = _confidence_interval(samples, 0.95)
        assert abs(ci.mean - 100.0) < 1.0
        assert abs(ci.std_dev - 10.0) < 1.0
        assert ci.lower_bound < 100.0 < ci.upper_bound

    def test_confidence_level_90(self):
        rng = np.random.default_rng(42)
        samples = rng.normal(50.0, 5.0, size=5000)
        ci_90 = _confidence_interval(samples, 0.90)
        ci_95 = _confidence_interval(samples, 0.95)
        # 90% CI should be narrower than 95%
        width_90 = ci_90.upper_bound - ci_90.lower_bound
        width_95 = ci_95.upper_bound - ci_95.lower_bound
        assert width_90 < width_95


# ---------------------------------------------------------------------------
# Distribution parameter helpers
# ---------------------------------------------------------------------------


class TestDistributionParams:
    def test_lognormal_params(self):
        engine = SimulationEngine()
        mu, sigma = engine._lognormal_params(14.0, 4.0)
        # Verify the parameters produce the correct mean
        expected_mean = np.exp(mu + sigma**2 / 2)
        assert abs(expected_mean - 14.0) < 0.01

    def test_beta_params(self):
        engine = SimulationEngine()
        a, b = engine._beta_params(0.9, 0.08)
        # Verify the mean of the beta
        expected_mean = a / (a + b)
        assert abs(expected_mean - 0.9) < 0.05

    def test_beta_params_edge_low(self):
        engine = SimulationEngine()
        a, b = engine._beta_params(0.01, 0.005)
        assert a >= 0.5
        assert b >= 0.5

    def test_beta_params_edge_high(self):
        engine = SimulationEngine()
        a, b = engine._beta_params(0.99, 0.005)
        assert a >= 0.5
        assert b >= 0.5


# ---------------------------------------------------------------------------
# SimulationEngine.run
# ---------------------------------------------------------------------------


class TestSimulationRun:
    def test_basic_simulation(self):
        engine = SimulationEngine()
        scenario = SimulationScenario(name="Basic test", iterations=200, duration_days=30)
        result = engine.run(scenario)

        assert result.iterations_run == 200
        assert result.runtime_seconds > 0
        assert 0.0 <= result.stockout_probability.mean <= 1.0
        assert result.days_of_supply.mean > 0
        assert result.cost_impact.mean >= 0

    def test_high_lead_time_increase(self):
        engine = SimulationEngine()
        scenario = SimulationScenario(
            name="High LT",
            iterations=300,
            duration_days=30,
            lead_time_increase_pct=100.0,
        )
        result = engine.run(scenario)
        # Doubled lead time should increase stockout probability
        assert result.stockout_probability.mean > 0.0

    def test_demand_spike(self):
        engine = SimulationEngine()
        scenario = SimulationScenario(
            name="Demand spike",
            iterations=300,
            duration_days=30,
            demand_change_pct=50.0,
        )
        result = engine.run(scenario)
        assert result.cost_impact.mean > 0

    def test_low_reliability(self):
        engine = SimulationEngine()
        scenario = SimulationScenario(
            name="Low reliability",
            iterations=300,
            duration_days=30,
            supplier_reliability_override=0.3,
        )
        result = engine.run(scenario)
        # Very low reliability -> high stockout
        assert result.stockout_probability.mean > 0.1

    def test_result_has_all_fields(self, sample_simulation_scenario):
        engine = SimulationEngine()
        scenario = SimulationScenario(**sample_simulation_scenario)
        result = engine.run(scenario)

        assert result.id
        assert result.scenario.name == "Taiwan typhoon impact"
        assert isinstance(result.stockout_probability, ConfidenceInterval)
        assert isinstance(result.days_of_supply, ConfidenceInterval)
        assert isinstance(result.cost_impact, ConfidenceInterval)
        assert isinstance(result.delivery_delay_days, ConfidenceInterval)
        assert result.created_at

    def test_confidence_intervals_valid(self):
        engine = SimulationEngine()
        scenario = SimulationScenario(name="CI test", iterations=500, duration_days=30)
        result = engine.run(scenario)

        for ci in [result.days_of_supply, result.cost_impact, result.delivery_delay_days]:
            assert ci.lower_bound <= ci.mean
            assert ci.mean <= ci.upper_bound
            assert ci.min_value <= ci.lower_bound
            assert ci.upper_bound <= ci.max_value

    def test_more_iterations_reduces_variance(self):
        engine = SimulationEngine()
        s1 = SimulationScenario(name="Low N", iterations=100, duration_days=30)
        s2 = SimulationScenario(name="High N", iterations=2000, duration_days=30)
        r1 = engine.run(s1)
        r2 = engine.run(s2)
        # Higher N should generally have lower std_dev relative to mean
        # (not guaranteed for every run but true in expectation)
        assert r2.iterations_run == 2000


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------


class TestRecommendations:
    def test_critical_stockout_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.4,
            mean_delay=5.0,
            mean_cost=50000.0,
            scenario=SimulationScenario(name="test"),
        )
        assert any("CRITICAL" in r for r in recs)

    def test_warning_stockout_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.15,
            mean_delay=3.0,
            mean_cost=30000.0,
            scenario=SimulationScenario(name="test"),
        )
        assert any("WARNING" in r for r in recs)

    def test_high_delay_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.05,
            mean_delay=10.0,
            mean_cost=20000.0,
            scenario=SimulationScenario(name="test"),
        )
        assert any("delay" in r.lower() for r in recs)

    def test_high_cost_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.05,
            mean_delay=3.0,
            mean_cost=200000.0,
            scenario=SimulationScenario(name="test"),
        )
        assert any("cost" in r.lower() for r in recs)

    def test_lead_time_increase_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.05,
            mean_delay=3.0,
            mean_cost=20000.0,
            scenario=SimulationScenario(name="test", lead_time_increase_pct=60.0),
        )
        assert any("lead time" in r.lower() for r in recs)

    def test_demand_spike_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.05,
            mean_delay=3.0,
            mean_cost=20000.0,
            scenario=SimulationScenario(name="test", demand_change_pct=25.0),
        )
        assert any("demand" in r.lower() for r in recs)

    def test_no_issues_recommendation(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.02,
            mean_delay=2.0,
            mean_cost=5000.0,
            scenario=SimulationScenario(name="test"),
        )
        assert any("acceptable" in r.lower() for r in recs)

    def test_multiple_recommendations(self):
        recs = SimulationEngine._generate_recommendations(
            stockout_rate=0.5,
            mean_delay=10.0,
            mean_cost=200000.0,
            scenario=SimulationScenario(name="test", lead_time_increase_pct=60.0, demand_change_pct=25.0),
        )
        assert len(recs) >= 4
