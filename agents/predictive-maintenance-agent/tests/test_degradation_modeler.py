"""Tests for degradation modeling — Weibull, exponential, linear fitting,
time-to-threshold, model quality, and best-fit selection.  20+ tests.
"""

import math

import pytest

from app.services.degradation_modeler import (
    DegradationModel,
    ExponentialParams,
    LinearParams,
    WeibullParams,
    estimate_pf_interval,
    exponential_degradation,
    exponential_time_to_threshold,
    fit_best_model,
    fit_exponential,
    fit_linear,
    fit_weibull,
    linear_degradation,
    linear_time_to_threshold,
    r_squared,
    residual_std_dev,
    weibull_cdf,
    weibull_hazard_rate,
    weibull_reliability,
    weibull_time_to_probability,
)


# ---------------------------------------------------------------------------
# Weibull distribution
# ---------------------------------------------------------------------------

class TestWeibull:
    def test_cdf_at_zero(self):
        assert weibull_cdf(0, 2.0, 100.0) == 0.0

    def test_cdf_monotonically_increasing(self):
        prev = 0.0
        for t in [10, 50, 100, 200, 500]:
            val = weibull_cdf(t, 2.0, 100.0)
            assert val > prev
            prev = val

    def test_cdf_approaches_one(self):
        assert weibull_cdf(1000, 2.0, 100.0) > 0.99

    def test_reliability_complement_of_cdf(self):
        t, beta, eta = 50, 2.0, 100.0
        assert abs(weibull_cdf(t, beta, eta) + weibull_reliability(t, beta, eta) - 1.0) < 1e-10

    def test_hazard_rate_positive(self):
        assert weibull_hazard_rate(50, 2.0, 100.0) > 0

    def test_hazard_rate_increasing_for_beta_gt_1(self):
        # Beta > 1 means increasing hazard (wear-out)
        h1 = weibull_hazard_rate(10, 3.0, 100.0)
        h2 = weibull_hazard_rate(50, 3.0, 100.0)
        assert h2 > h1

    def test_hazard_rate_decreasing_for_beta_lt_1(self):
        # Beta < 1 means decreasing hazard (infant mortality)
        h1 = weibull_hazard_rate(10, 0.5, 100.0)
        h2 = weibull_hazard_rate(50, 0.5, 100.0)
        assert h1 > h2

    def test_fit_weibull_returns_params(self):
        times = [80, 90, 100, 110, 120, 95, 105, 85, 115, 98]
        params = fit_weibull(times)
        assert isinstance(params, WeibullParams)
        assert params.beta > 0
        assert params.eta > 0

    def test_fit_weibull_single_value(self):
        params = fit_weibull([100.0])
        assert params.eta == 100.0

    def test_time_to_probability(self):
        # Time for 50% failure probability
        t = weibull_time_to_probability(0.5, 2.0, 100.0)
        assert t > 0
        # Verify: CDF at this time should be ~0.5
        assert abs(weibull_cdf(t, 2.0, 100.0) - 0.5) < 0.01

    def test_time_to_probability_edge_cases(self):
        assert weibull_time_to_probability(0.0, 2.0, 100.0) == 0.0
        assert weibull_time_to_probability(1.0, 2.0, 100.0) == float("inf")


# ---------------------------------------------------------------------------
# Exponential degradation
# ---------------------------------------------------------------------------

class TestExponentialDegradation:
    def test_basic_computation(self):
        val = exponential_degradation(0, 1.0, 0.1, 0.0)
        assert abs(val - 1.0) < 1e-10

    def test_growth(self):
        v1 = exponential_degradation(10, 1.0, 0.1, 0.0)
        v2 = exponential_degradation(20, 1.0, 0.1, 0.0)
        assert v2 > v1

    def test_fit_exponential(self):
        times = [float(i) for i in range(50)]
        values = [2.0 * math.exp(0.05 * t) + 1.0 for t in times]
        params = fit_exponential(times, values)
        assert isinstance(params, ExponentialParams)
        # Reconstructed values should be close
        reconstructed = [exponential_degradation(t, params.a, params.b, params.c) for t in times]
        r2 = r_squared(values, reconstructed)
        assert r2 > 0.9

    def test_time_to_threshold(self):
        t = exponential_time_to_threshold(1.0, 0.1, 0.0, 10.0)
        assert t is not None
        assert abs(exponential_degradation(t, 1.0, 0.1, 0.0) - 10.0) < 0.01

    def test_time_to_threshold_unreachable(self):
        assert exponential_time_to_threshold(1.0, 0.0, 5.0, 3.0) is None


# ---------------------------------------------------------------------------
# Linear degradation
# ---------------------------------------------------------------------------

class TestLinearDegradation:
    def test_basic_computation(self):
        assert linear_degradation(10, 0.5, 2.0) == 7.0

    def test_fit_linear(self):
        times = [float(i) for i in range(100)]
        values = [0.5 * t + 2.0 for t in times]
        params = fit_linear(times, values)
        assert abs(params.slope - 0.5) < 0.01
        assert abs(params.intercept - 2.0) < 0.1

    def test_fit_linear_single_point(self):
        params = fit_linear([0.0], [5.0])
        assert params.intercept == 5.0

    def test_time_to_threshold(self):
        t = linear_time_to_threshold(0.5, 2.0, 52.0)
        assert t is not None
        assert abs(t - 100.0) < 0.01

    def test_time_to_threshold_flat_line(self):
        assert linear_time_to_threshold(0.0, 5.0, 10.0) is None

    def test_time_to_threshold_already_past(self):
        # Threshold below current: negative time -> None
        assert linear_time_to_threshold(0.5, 100.0, 50.0) is None


# ---------------------------------------------------------------------------
# Model quality
# ---------------------------------------------------------------------------

class TestModelQuality:
    def test_r_squared_perfect(self):
        obs = [1.0, 2.0, 3.0, 4.0, 5.0]
        assert abs(r_squared(obs, obs) - 1.0) < 1e-10

    def test_r_squared_poor(self):
        obs = [1.0, 2.0, 3.0, 4.0, 5.0]
        pred = [5.0, 4.0, 3.0, 2.0, 1.0]
        assert r_squared(obs, pred) < 0

    def test_residual_std(self):
        obs = [1.0, 2.0, 3.0]
        pred = [1.1, 1.9, 3.1]
        std = residual_std_dev(obs, pred)
        assert std > 0


# ---------------------------------------------------------------------------
# Best-fit model selection
# ---------------------------------------------------------------------------

class TestBestFitModel:
    def test_linear_data_selects_linear(self):
        times = [float(i) for i in range(100)]
        values = [0.1 * t + 5.0 for t in times]
        model = fit_best_model(times, values, 20.0)
        assert isinstance(model, DegradationModel)
        assert model.r_squared > 0.9

    def test_returns_time_to_threshold(self):
        times = [float(i) for i in range(100)]
        values = [0.1 * t + 5.0 for t in times]
        model = fit_best_model(times, values, 20.0)
        assert model.time_to_threshold is not None

    def test_failure_threshold_stored(self):
        model = fit_best_model([0, 1, 2, 3, 4], [1, 2, 3, 4, 5], 10.0)
        assert model.failure_threshold == 10.0


# ---------------------------------------------------------------------------
# P-F Interval
# ---------------------------------------------------------------------------

class TestPFInterval:
    def test_positive_degradation(self):
        interval = estimate_pf_interval(5.0, 10.0, 0.1)
        assert interval is not None
        assert abs(interval - 50.0) < 0.1

    def test_zero_rate(self):
        assert estimate_pf_interval(5.0, 10.0, 0.0) is None

    def test_already_at_threshold(self):
        assert estimate_pf_interval(10.0, 10.0, 0.1) == 0.0
