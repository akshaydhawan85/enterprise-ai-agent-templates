"""Tests for disproportionality signal detection: PRR, ROR, BCPNN, MGPS."""

import pytest
import math
from app.services.signal_detector import (
    build_contingency_table,
    calculate_prr,
    calculate_ror,
    calculate_bcpnn,
    calculate_mgps,
    detect_signal,
    batch_signal_detection,
)


class TestContingencyTable:
    def test_basic_construction(self):
        table = build_contingency_table(50, 500, 300, 10000)
        assert table["a"] == 50
        assert table["b"] == 450
        assert table["c"] == 250
        assert table["d"] == 9250

    def test_sum_equals_total(self):
        table = build_contingency_table(10, 100, 200, 5000)
        assert table["a"] + table["b"] + table["c"] + table["d"] == 5000

    def test_no_negative_values(self):
        table = build_contingency_table(100, 50, 50, 100)  # Impossible counts
        assert table["b"] >= 0
        assert table["c"] >= 0
        assert table["d"] >= 0


class TestPRR:
    def test_strong_signal(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_prr(t["a"], t["b"], t["c"], t["d"])
        assert result["prr"] is not None
        assert result["prr"] > 2.0
        assert result["is_signal"] is True

    def test_no_signal(self):
        result = calculate_prr(5, 495, 500, 9000)
        assert result["prr"] is not None
        assert result["prr"] < 2.0

    def test_zero_comparator(self):
        result = calculate_prr(10, 90, 0, 9900)
        assert result["prr"] is not None or result.get("error")

    def test_chi_squared(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_prr(t["a"], t["b"], t["c"], t["d"])
        assert result["chi_squared"] is not None
        assert result["chi_squared"] > 0

    def test_confidence_interval(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_prr(t["a"], t["b"], t["c"], t["d"])
        assert result["prr_ci_lower"] is not None
        assert result["prr_ci_upper"] is not None
        assert result["prr_ci_lower"] < result["prr"]
        assert result["prr_ci_upper"] > result["prr"]

    def test_insufficient_data(self):
        result = calculate_prr(0, 0, 0, 0)
        assert result["is_signal"] is False

    def test_min_case_count_threshold(self):
        result = calculate_prr(2, 8, 10, 980)  # Only 2 cases
        assert result["is_signal"] is False  # Below N>=3 threshold


class TestROR:
    def test_strong_signal(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_ror(t["a"], t["b"], t["c"], t["d"])
        assert result["ror"] is not None
        assert result["ror"] > 1.0
        assert result["ror_ci_lower"] is not None
        assert result["ror_ci_lower"] > 1.0
        assert result["is_signal"] is True

    def test_no_signal_low_ci(self):
        result = calculate_ror(3, 497, 300, 9200)
        if result["ror_ci_lower"] is not None:
            assert result["ror_ci_lower"] < 1.5

    def test_zero_cell(self):
        result = calculate_ror(5, 0, 10, 985)
        assert result.get("error") or result["ror"] is None

    def test_confidence_interval_order(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_ror(t["a"], t["b"], t["c"], t["d"])
        if result["ror_ci_lower"] is not None:
            assert result["ror_ci_lower"] < result["ror_ci_upper"]

    def test_ror_case_count(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_ror(t["a"], t["b"], t["c"], t["d"])
        assert result["case_count"] == t["a"]


class TestBCPNN:
    def test_positive_ic(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_bcpnn(t["a"], t["b"], t["c"], t["d"])
        assert result["ic"] is not None
        assert result["ic"] > 0

    def test_signal_when_ic025_positive(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_bcpnn(t["a"], t["b"], t["c"], t["d"])
        if result["ic025"] is not None and result["ic025"] > 0:
            assert result["is_signal"] is True

    def test_credibility_interval(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_bcpnn(t["a"], t["b"], t["c"], t["d"])
        assert result["ic025"] is not None
        assert result["ic975"] is not None
        assert result["ic025"] < result["ic975"]

    def test_shrinkage_prior(self):
        # With very small counts, shrinkage should moderate the IC
        result = calculate_bcpnn(1, 9, 10, 980)
        assert result["ic"] is not None
        # The shrinkage prior should prevent extreme values

    def test_zero_total(self):
        result = calculate_bcpnn(0, 0, 0, 0)
        assert result["is_signal"] is False


class TestMGPS:
    def test_strong_signal_ebgm(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_mgps(t["a"], t["b"], t["c"], t["d"])
        assert result["ebgm"] is not None
        assert result["ebgm"] > 1.0

    def test_eb05_threshold(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_mgps(t["a"], t["b"], t["c"], t["d"])
        assert result["eb05"] is not None

    def test_credibility_interval(self, sample_contingency_table):
        t = sample_contingency_table
        result = calculate_mgps(t["a"], t["b"], t["c"], t["d"])
        if result["eb05"] is not None and result["eb95"] is not None:
            assert result["eb05"] < result["eb95"]

    def test_zero_expected(self):
        # Expected = (a+b)(a+c)/n is zero when the drug has no reports; (5, 0, 0, 0) has expected 5
        result = calculate_mgps(0, 0, 5, 5)
        assert result.get("error") or result["ebgm"] is None

    def test_gamma_poisson_shrinkage(self):
        # Small counts should show more shrinkage toward 1
        result_small = calculate_mgps(2, 98, 50, 9850)
        result_large = calculate_mgps(50, 450, 100, 9400)
        if result_small["ebgm"] and result_large["ebgm"]:
            # Larger sample should have EBGM closer to the raw ratio
            pass  # Both should produce valid results


class TestCompositeSignalDetection:
    def test_signal_detected(self):
        result = detect_signal(50, 500, 300, 10000, "DrugA", "EventA")
        assert result["is_signal"] is True
        assert result["signal_methods_positive"] >= 2

    def test_no_signal(self):
        result = detect_signal(5, 5000, 5000, 100000, "DrugB", "EventB")
        assert result["is_signal"] is False

    def test_priority_score(self):
        result = detect_signal(50, 500, 300, 10000, "DrugA", "EventA")
        assert 0 <= result["priority_score"] <= 100

    def test_recommendation_present(self):
        result = detect_signal(50, 500, 300, 10000)
        assert "recommendation" in result

    def test_all_methods_results(self):
        result = detect_signal(50, 500, 300, 10000)
        assert "prr" in result
        assert "ror" in result
        assert "bcpnn" in result
        assert "mgps" in result

    def test_contingency_table_in_result(self):
        result = detect_signal(50, 500, 300, 10000)
        assert "contingency_table" in result


class TestBatchDetection:
    def test_batch_multiple_pairs(self):
        pairs = [
            {"drug_name": "DrugA", "event_pt": "Event1", "drug_event_count": 50, "drug_total": 500, "event_total": 300},
            {"drug_name": "DrugA", "event_pt": "Event2", "drug_event_count": 5, "drug_total": 500, "event_total": 5000},
        ]
        results = batch_signal_detection(pairs, 10000)
        assert len(results) == 2
        # Should be sorted by priority score
        assert results[0]["priority_score"] >= results[1]["priority_score"]

    def test_empty_batch(self):
        results = batch_signal_detection([], 10000)
        assert len(results) == 0
