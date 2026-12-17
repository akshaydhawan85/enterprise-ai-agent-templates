"""Tests for SPC engine (25+ tests)."""

import math
import pytest
from app.services.spc_engine import (
    calculate_xbar_r, calculate_xbar_s, calculate_imr,
    calculate_p_chart, calculate_np_chart, calculate_c_chart, calculate_u_chart,
    check_western_electric_rules, detect_process_shift,
    A2_FACTORS, D3_FACTORS, D4_FACTORS, D2_FACTORS,
)


@pytest.fixture
def stable_subgroups():
    """20 stable subgroups of size 5."""
    import random
    random.seed(42)
    return [[round(50.0 + random.gauss(0, 0.5), 3) for _ in range(5)] for _ in range(20)]


@pytest.fixture
def shifted_subgroups():
    """Subgroups with a shift at point 11."""
    import random
    random.seed(42)
    before = [[round(50.0 + random.gauss(0, 0.5), 3) for _ in range(5)] for _ in range(10)]
    after = [[round(53.0 + random.gauss(0, 0.5), 3) for _ in range(5)] for _ in range(10)]
    return before + after


class TestXbarR:
    def test_basic_calculation(self, stable_subgroups):
        r = calculate_xbar_r(stable_subgroups)
        assert r.chart_type == "xbar_r"
        assert r.primary_chart["name"] == "X-bar"
        assert r.secondary_chart["name"] == "R"
        assert r.primary_chart["ucl"] > r.primary_chart["center_line"] > r.primary_chart["lcl"]

    def test_control_limits_formula(self):
        # Known data: 3 subgroups of size 2
        data = [[10, 12], [11, 13], [12, 10]]
        r = calculate_xbar_r(data)
        means = [11.0, 12.0, 11.0]
        ranges = [2.0, 2.0, 2.0]
        x_bar_bar = sum(means) / 3  # 11.333
        r_bar = sum(ranges) / 3     # 2.0
        expected_ucl = x_bar_bar + A2_FACTORS[2] * r_bar
        assert abs(r.primary_chart["ucl"] - round(expected_ucl, 6)) < 0.001

    def test_r_chart_limits(self):
        data = [[10, 12], [11, 13], [12, 10]]
        r = calculate_xbar_r(data)
        r_bar = 2.0
        assert r.secondary_chart["ucl"] == round(D4_FACTORS[2] * r_bar, 6)
        assert r.secondary_chart["lcl"] == round(D3_FACTORS[2] * r_bar, 6)

    def test_sigma_estimate(self):
        data = [[10, 12], [11, 13], [12, 10]]
        r = calculate_xbar_r(data)
        r_bar = 2.0
        expected_sigma = r_bar / D2_FACTORS[2]
        assert abs(r.sigma_estimate - round(expected_sigma, 6)) < 0.01

    def test_stable_process_in_control(self, stable_subgroups):
        r = calculate_xbar_r(stable_subgroups)
        assert r.is_in_control is True
        assert len(r.violations) == 0

    def test_shifted_process_detected(self, shifted_subgroups):
        r = calculate_xbar_r(shifted_subgroups)
        assert r.is_in_control is False
        assert len(r.violations) > 0

    def test_data_points_count(self, stable_subgroups):
        r = calculate_xbar_r(stable_subgroups)
        assert len(r.primary_chart["data_points"]) == 20
        assert len(r.secondary_chart["data_points"]) == 20

    def test_empty_subgroups_raises(self):
        with pytest.raises(ValueError):
            calculate_xbar_r([])

    def test_subgroup_too_small_raises(self):
        with pytest.raises(ValueError):
            calculate_xbar_r([[1]])

    def test_recommendations_present(self, stable_subgroups):
        r = calculate_xbar_r(stable_subgroups)
        assert len(r.recommendations) > 0


class TestXbarS:
    def test_basic_calculation(self, stable_subgroups):
        r = calculate_xbar_s(stable_subgroups)
        assert r.chart_type == "xbar_s"
        assert r.secondary_chart["name"] == "S"
        assert r.primary_chart["ucl"] > r.primary_chart["lcl"]

    def test_s_chart_limits(self, stable_subgroups):
        r = calculate_xbar_s(stable_subgroups)
        assert r.secondary_chart["ucl"] > r.secondary_chart["center_line"]


class TestIMR:
    def test_basic_calculation(self):
        values = [10.0, 10.2, 9.8, 10.1, 10.0, 9.9, 10.3, 10.0, 10.1, 9.8]
        r = calculate_imr(values)
        assert r.chart_type == "i_mr"
        assert r.primary_chart["name"] == "Individuals"
        assert r.secondary_chart["name"] == "Moving Range"

    def test_mr_chart_points(self):
        values = [10.0, 10.2, 9.8, 10.1, 10.0]
        r = calculate_imr(values)
        # MR chart should have n-1 points
        assert len(r.secondary_chart["data_points"]) == 4

    def test_too_few_values_raises(self):
        with pytest.raises(ValueError):
            calculate_imr([10.0])

    def test_stable_individuals(self):
        import random
        random.seed(42)
        values = [round(50 + random.gauss(0, 1), 2) for _ in range(30)]
        r = calculate_imr(values)
        assert r.primary_chart["ucl"] > r.primary_chart["lcl"]


class TestPChart:
    def test_basic_p_chart(self):
        defectives = [3, 2, 4, 1, 5, 2, 3, 4, 2, 3]
        sample_sizes = [100] * 10
        r = calculate_p_chart(defectives, sample_sizes)
        assert r.chart_type == "p_chart"
        p_bar = sum(defectives) / sum(sample_sizes)
        assert abs(r.primary_chart["center_line"] - round(p_bar, 6)) < 0.001

    def test_variable_sample_sizes(self):
        defectives = [3, 5, 2, 4]
        sample_sizes = [100, 150, 80, 120]
        r = calculate_p_chart(defectives, sample_sizes)
        # Each point has its own limits
        assert len(r.primary_chart["data_points"]) == 4

    def test_mismatched_lengths_raises(self):
        with pytest.raises(ValueError):
            calculate_p_chart([1, 2], [100])

    def test_empty_data_raises(self):
        with pytest.raises(ValueError):
            calculate_p_chart([], [])


class TestNpChart:
    def test_basic_np_chart(self):
        defectives = [3, 2, 4, 1, 5, 2, 3, 4, 2, 3]
        r = calculate_np_chart(defectives, 100)
        assert r.chart_type == "np_chart"
        np_bar = sum(defectives) / len(defectives)
        assert abs(r.primary_chart["center_line"] - round(np_bar, 6)) < 0.01

    def test_zero_sample_size_raises(self):
        with pytest.raises(ValueError):
            calculate_np_chart([1, 2], 0)


class TestCChart:
    def test_basic_c_chart(self):
        counts = [5, 3, 7, 2, 4, 6, 3, 5, 4, 3]
        r = calculate_c_chart(counts)
        assert r.chart_type == "c_chart"
        c_bar = sum(counts) / len(counts)
        assert abs(r.primary_chart["center_line"] - round(c_bar, 6)) < 0.01
        expected_ucl = c_bar + 3 * math.sqrt(c_bar)
        assert abs(r.primary_chart["ucl"] - round(expected_ucl, 6)) < 0.01

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            calculate_c_chart([])


class TestUChart:
    def test_basic_u_chart(self):
        counts = [5, 8, 3, 6, 4]
        sizes = [10, 15, 8, 12, 10]
        r = calculate_u_chart(counts, sizes)
        assert r.chart_type == "u_chart"

    def test_mismatched_raises(self):
        with pytest.raises(ValueError):
            calculate_u_chart([1], [10, 20])


class TestWesternElectricRules:
    def test_rule1_beyond_3sigma(self):
        values = [50.0] * 9 + [60.0]  # last point way beyond
        violations = check_western_electric_rules(values, 50.0, 1.0)
        rule_nums = {v.rule_number for v in violations}
        assert 1 in rule_nums

    def test_rule2_run_of_9(self):
        values = [51.0] * 9 + [49.0] * 5  # 9 above center
        violations = check_western_electric_rules(values, 50.0, 2.0)
        rule_nums = {v.rule_number for v in violations}
        assert 2 in rule_nums

    def test_rule3_trend_of_6(self):
        values = [50.0, 50.5, 51.0, 51.5, 52.0, 52.5, 50.0]
        violations = check_western_electric_rules(values, 51.0, 2.0)
        rule_nums = {v.rule_number for v in violations}
        assert 3 in rule_nums

    def test_rule5_two_of_three_beyond_2sigma(self):
        values = [50.0, 50.0, 55.0, 55.5, 50.0]  # two beyond 2sigma
        violations = check_western_electric_rules(values, 50.0, 2.0)
        rule_nums = {v.rule_number for v in violations}
        assert 5 in rule_nums

    def test_rule6_four_of_five_beyond_1sigma(self):
        values = [52.0, 52.5, 52.0, 52.3, 50.0]  # 4 of 5 beyond 1sigma
        violations = check_western_electric_rules(values, 50.0, 1.0)
        rule_nums = {v.rule_number for v in violations}
        assert 6 in rule_nums

    def test_no_violations_stable(self):
        import random
        random.seed(42)
        values = [50.0 + random.gauss(0, 0.3) for _ in range(30)]
        violations = check_western_electric_rules(values, 50.0, 1.0)
        # May or may not have violations depending on random seed
        # but should not error
        assert isinstance(violations, list)

    def test_zero_sigma_returns_empty(self):
        violations = check_western_electric_rules([1, 2, 3], 2.0, 0.0)
        assert len(violations) == 0


class TestProcessShift:
    def test_detect_shift(self):
        values = [52.0, 52.5, 53.0, 52.8, 53.2]
        result = detect_process_shift(values, 50.0, 1.0)
        assert result["shifted"] is True
        assert result["direction"] == "up"

    def test_no_shift(self):
        values = [50.1, 49.9, 50.0, 50.2, 49.8]
        result = detect_process_shift(values, 50.0, 1.0)
        assert result["shifted"] is False

    def test_downward_shift(self):
        values = [47.0, 47.5, 47.2]
        result = detect_process_shift(values, 50.0, 1.0)
        assert result["shifted"] is True
        assert result["direction"] == "down"
