"""Tests for AQL sampling planner (20+ tests)."""

import pytest
from app.services.sampling_planner import (
    calculate_sampling_plan, calculate_oc_curve, determine_switching,
    calculate_lot_disposition, get_aql_table,
    CODE_LETTER_SAMPLE_SIZE, VALID_AQLS,
)


class TestSamplingPlan:
    def test_basic_plan(self):
        plan = calculate_sampling_plan(lot_size=1000, aql=1.0)
        assert plan.sample_size > 0
        assert plan.accept_number >= 0
        assert plan.reject_number > plan.accept_number
        assert plan.code_letter in CODE_LETTER_SAMPLE_SIZE

    def test_small_lot(self):
        plan = calculate_sampling_plan(lot_size=5, aql=1.0)
        assert plan.sample_size <= 5

    def test_large_lot(self):
        plan = calculate_sampling_plan(lot_size=100000, aql=1.0)
        assert plan.sample_size > 100

    def test_tight_aql(self):
        plan = calculate_sampling_plan(lot_size=1000, aql=0.065)
        assert plan.accept_number == 0  # Very tight AQL

    def test_loose_aql(self):
        plan = calculate_sampling_plan(lot_size=1000, aql=6.5)
        assert plan.accept_number > 0

    def test_tightened_inspection(self):
        normal = calculate_sampling_plan(lot_size=1000, aql=1.0, inspection_level="normal")
        tightened = calculate_sampling_plan(lot_size=1000, aql=1.0, inspection_level="tightened")
        # Tightened has same sample size but lower accept number
        assert tightened.accept_number <= normal.accept_number

    def test_reduced_inspection(self):
        normal = calculate_sampling_plan(lot_size=1000, aql=1.0, inspection_level="normal")
        reduced = calculate_sampling_plan(lot_size=1000, aql=1.0, inspection_level="reduced")
        assert reduced.sample_size < normal.sample_size

    def test_general_level_1(self):
        plan1 = calculate_sampling_plan(lot_size=1000, aql=1.0, general_level=1)
        plan2 = calculate_sampling_plan(lot_size=1000, aql=1.0, general_level=2)
        assert plan1.sample_size <= plan2.sample_size

    def test_general_level_3(self):
        plan2 = calculate_sampling_plan(lot_size=1000, aql=1.0, general_level=2)
        plan3 = calculate_sampling_plan(lot_size=1000, aql=1.0, general_level=3)
        assert plan3.sample_size >= plan2.sample_size

    def test_lot_size_too_small_raises(self):
        with pytest.raises(ValueError):
            calculate_sampling_plan(lot_size=1, aql=1.0)

    def test_negative_aql_raises(self):
        with pytest.raises(ValueError):
            calculate_sampling_plan(lot_size=100, aql=-1.0)

    def test_invalid_general_level_raises(self):
        with pytest.raises(ValueError):
            calculate_sampling_plan(lot_size=100, aql=1.0, general_level=5)

    def test_invalid_inspection_level_raises(self):
        with pytest.raises(ValueError):
            calculate_sampling_plan(lot_size=100, aql=1.0, inspection_level="extreme")

    def test_oc_curve_generated(self):
        plan = calculate_sampling_plan(lot_size=1000, aql=1.0)
        assert len(plan.oc_curve) > 0
        assert "quality_level" in plan.oc_curve[0]
        assert "probability_of_acceptance" in plan.oc_curve[0]

    def test_nearest_aql_selection(self):
        plan = calculate_sampling_plan(lot_size=1000, aql=0.9)
        assert plan.aql == 1.0  # Nearest valid AQL

    @pytest.mark.parametrize("lot_size", [10, 50, 100, 500, 1000, 5000, 10000, 50000])
    def test_various_lot_sizes(self, lot_size):
        plan = calculate_sampling_plan(lot_size=lot_size, aql=1.0)
        assert plan.sample_size <= lot_size
        assert plan.sample_size > 0


class TestOCCurve:
    def test_oc_curve_decreasing(self):
        oc = calculate_oc_curve(sample_size=50, accept_number=2)
        # Probability should generally decrease as quality worsens
        assert oc[0]["probability_of_acceptance"] >= oc[-1]["probability_of_acceptance"]

    def test_oc_curve_zero_accept(self):
        oc = calculate_oc_curve(sample_size=50, accept_number=0)
        assert oc[0]["probability_of_acceptance"] > 0.9  # High acceptance at low defect rate

    def test_oc_curve_custom_levels(self):
        oc = calculate_oc_curve(sample_size=50, accept_number=2, quality_levels=[0.01, 0.05, 0.10])
        assert len(oc) == 3


class TestSwitchingRules:
    def test_normal_to_tightened(self):
        # 2 of last 5 rejected
        results = [True, True, False, True, False]
        result = determine_switching(results, "normal")
        assert result["switch_to"] == "tightened"

    def test_tightened_to_normal(self):
        # 5 consecutive accepted
        results = [True, True, True, True, True]
        result = determine_switching(results, "tightened")
        assert result["switch_to"] == "normal"

    def test_normal_to_reduced(self):
        # 10 consecutive accepted + steady
        results = [True] * 10
        result = determine_switching(results, "normal", production_steady=True)
        assert result["switch_to"] == "reduced"

    def test_normal_to_reduced_not_steady(self):
        results = [True] * 10
        result = determine_switching(results, "normal", production_steady=False)
        assert result["switch_to"] == "normal"  # Not steady, stay at normal

    def test_reduced_to_normal(self):
        results = [True, True, True, False]  # Last lot rejected
        result = determine_switching(results, "reduced")
        assert result["switch_to"] == "normal"

    def test_no_history(self):
        result = determine_switching([], "normal")
        assert result["switch_to"] == "normal"


class TestLotDisposition:
    def test_accept(self):
        result = calculate_lot_disposition(defects_found=1, accept_number=2, reject_number=3)
        assert result["disposition"] == "accept"

    def test_reject(self):
        result = calculate_lot_disposition(defects_found=5, accept_number=2, reject_number=3)
        assert result["disposition"] == "reject"

    def test_boundary_accept(self):
        result = calculate_lot_disposition(defects_found=2, accept_number=2, reject_number=3)
        assert result["disposition"] == "accept"

    def test_boundary_reject(self):
        result = calculate_lot_disposition(defects_found=3, accept_number=2, reject_number=3)
        assert result["disposition"] == "reject"


class TestAQLTable:
    def test_aql_table_complete(self):
        table = get_aql_table()
        assert len(table) == len(VALID_AQLS)
        for entry in table:
            assert "aql" in entry
            assert "use_case" in entry
