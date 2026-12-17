"""Tests for Pareto analysis (15+ tests)."""

import pytest
from app.tools.analyze_pareto import analyze_pareto


class TestParetoAnalysis:
    def test_basic_pareto(self):
        data = {"A": 50, "B": 30, "C": 15, "D": 5}
        result = analyze_pareto(data)
        assert result["categories"][0] == "A"  # Highest first
        assert result["total_defects"] == 100

    def test_cumulative_percentages(self):
        data = {"A": 50, "B": 30, "C": 15, "D": 5}
        result = analyze_pareto(data)
        assert result["cumulative_percentages"][-1] == 100.0

    def test_vital_few_80_20(self):
        data = {"Solder Bridge": 45, "Cold Joint": 32, "Missing": 28, "Tombstone": 15, "Other": 3}
        result = analyze_pareto(data, threshold=80.0)
        vital_pct = result["vital_few_percentage"]
        assert vital_pct >= 60  # Vital few should account for significant portion

    def test_vital_few_identified(self):
        data = {"A": 80, "B": 10, "C": 5, "D": 3, "E": 2}
        result = analyze_pareto(data, threshold=80.0)
        assert "A" in result["vital_few"]

    def test_trivial_many_identified(self):
        data = {"A": 80, "B": 10, "C": 5, "D": 3, "E": 2}
        result = analyze_pareto(data, threshold=80.0)
        assert len(result["trivial_many"]) > 0

    def test_single_category(self):
        data = {"Defect_A": 100}
        result = analyze_pareto(data)
        assert result["vital_few"] == ["Defect_A"]
        assert result["trivial_many"] == []

    def test_equal_counts(self):
        data = {"A": 25, "B": 25, "C": 25, "D": 25}
        result = analyze_pareto(data)
        assert result["cumulative_percentages"][-1] == 100.0

    def test_sorted_descending(self):
        data = {"Small": 5, "Medium": 20, "Large": 50, "Tiny": 1}
        result = analyze_pareto(data)
        for i in range(len(result["counts"]) - 1):
            assert result["counts"][i] >= result["counts"][i + 1]

    def test_custom_threshold(self):
        data = {"A": 70, "B": 20, "C": 10}
        result_70 = analyze_pareto(data, threshold=70.0)
        result_90 = analyze_pareto(data, threshold=90.0)
        assert len(result_70["vital_few"]) <= len(result_90["vital_few"])

    def test_percentages_sum_to_100(self):
        data = {"A": 45, "B": 30, "C": 20, "D": 5}
        result = analyze_pareto(data)
        total_pct = sum(result["percentages"])
        assert abs(total_pct - 100.0) < 0.5

    def test_empty_data_raises(self):
        with pytest.raises(ValueError):
            analyze_pareto({})

    def test_zero_counts_raises(self):
        with pytest.raises(ValueError):
            analyze_pareto({"A": 0, "B": 0})

    def test_invalid_threshold_raises(self):
        with pytest.raises(ValueError):
            analyze_pareto({"A": 10}, threshold=0)

    def test_threshold_over_100_raises(self):
        with pytest.raises(ValueError):
            analyze_pareto({"A": 10}, threshold=101)

    def test_insight_message(self):
        data = {"Bridge": 50, "Cold": 30, "Missing": 20}
        result = analyze_pareto(data)
        assert "vital few" in result["insight"].lower() or "top" in result["insight"].lower()

    def test_many_categories(self):
        data = {f"Defect_{i}": max(1, 100 - i * 5) for i in range(20)}
        result = analyze_pareto(data)
        assert result["total_categories"] == 20
        assert len(result["vital_few"]) < 20

    def test_real_world_electronics(self):
        data = {
            "Solder Bridge": 45, "Cold Joint": 32, "Missing Component": 28,
            "Tombstone": 15, "Wrong Part": 12, "Trace Break": 8,
            "Reversed": 5, "Other": 3,
        }
        result = analyze_pareto(data)
        assert result["total_defects"] == 148
        assert result["categories"][0] == "Solder Bridge"

    def test_automotive_scenario(self):
        data = {
            "Paint Run": 35, "Orange Peel": 28, "Gap OOS": 22,
            "Weld Porosity": 18, "Fisheye": 12, "Flush OOS": 8, "Undercut": 5,
        }
        result = analyze_pareto(data)
        assert result["categories"][0] == "Paint Run"
