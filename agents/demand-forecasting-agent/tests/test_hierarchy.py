"""Tests for reconcile_hierarchy.py — 17 tests covering top-down, bottom-up,
middle-out reconciliation, consistency checks, and edge cases.
"""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.tools.reconcile_hierarchy import (
    reconcile_hierarchy, _top_down, _bottom_up, _middle_out,
    _check_consistency, _collect_adjustments, _get_leaf_sum,
)


class TestTopDown:
    def test_top_down_preserves_total(self, hierarchy_data):
        result = _top_down(hierarchy_data)
        assert result["forecast"] == 10000

    def test_top_down_children_sum_to_parent(self, hierarchy_data):
        result = _top_down(hierarchy_data)
        for child in result["children"]:
            child_sum = sum(c["forecast"] for c in child["children"])
            assert abs(child_sum - child["forecast"]) < 0.1

    def test_top_down_proportional_split(self, hierarchy_data):
        result = _top_down(hierarchy_data)
        # Electronics original: 6000 out of 10000 = 60%
        electronics = result["children"][0]
        assert abs(electronics["forecast"] - 6000) < 0.1

    def test_top_down_single_level(self):
        node = {"name": "Root", "level": "company", "forecast": 500}
        result = _top_down(node)
        assert result["forecast"] == 500

    def test_top_down_zero_children(self):
        node = {
            "name": "Root", "level": "company", "forecast": 1000,
            "children": [
                {"name": "A", "level": "div", "forecast": 0},
                {"name": "B", "level": "div", "forecast": 0},
            ],
        }
        result = _top_down(node)
        # Should split equally when children are zero
        assert result["children"][0]["forecast"] == 500


class TestBottomUp:
    def test_bottom_up_aggregates_leaves(self, hierarchy_data):
        result = _bottom_up(hierarchy_data)
        leaf_sum = 2000 + 2500 + 1800 + 2200 + 1500
        assert abs(result["forecast"] - leaf_sum) < 0.1

    def test_bottom_up_leaves_unchanged(self, hierarchy_data):
        result = _bottom_up(hierarchy_data)
        electronics = result["children"][0]
        assert electronics["children"][0]["forecast"] == 2000  # SKU-A

    def test_bottom_up_parent_adjusted(self, hierarchy_data):
        # The fixture's top-level forecast already equals the leaf sum, so start it off-target
        data = {**hierarchy_data, "forecast": 9000}
        result = _bottom_up(data)
        assert abs(result["forecast"] - 10000) < 0.1


class TestMiddleOut:
    def test_middle_out_preserves_middle_level(self, hierarchy_data):
        result = _middle_out(hierarchy_data)
        electronics = result["children"][0]
        assert electronics["forecast"] == 6000

    def test_middle_out_aggregates_top(self, hierarchy_data):
        result = _middle_out(hierarchy_data)
        # Top should be sum of divisions
        assert result["forecast"] == 6000 + 4000

    def test_middle_out_distributes_down(self, hierarchy_data):
        result = _middle_out(hierarchy_data)
        electronics = result["children"][0]
        child_sum = sum(c["forecast"] for c in electronics["children"])
        assert abs(child_sum - 6000) < 0.1


class TestConsistencyCheck:
    def test_consistent_tree(self, hierarchy_data):
        result = _bottom_up(hierarchy_data)
        assert _check_consistency(result) is True

    def test_inconsistent_tree(self):
        tree = {
            "name": "Root", "level": "company", "forecast": 1000,
            "children": [
                {"name": "A", "level": "div", "forecast": 400, "children": []},
                {"name": "B", "level": "div", "forecast": 400, "children": []},
            ],
        }
        assert _check_consistency(tree) is False  # 400+400 != 1000


class TestAdjustments:
    def test_adjustments_detected(self, hierarchy_data):
        reconciled = _bottom_up(hierarchy_data)
        adjustments = _collect_adjustments(hierarchy_data, reconciled)
        assert len(adjustments) > 0

    def test_adjustment_has_delta(self, hierarchy_data):
        reconciled = _bottom_up(hierarchy_data)
        adjustments = _collect_adjustments(hierarchy_data, reconciled)
        for adj in adjustments:
            assert "delta" in adj
            assert "delta_pct" in adj


class TestLeafSum:
    def test_leaf_sum_correct(self, hierarchy_data):
        total = _get_leaf_sum(hierarchy_data)
        assert total == 2000 + 2500 + 1800 + 2200 + 1500


class TestReconcileHierarchyTool:
    @pytest.mark.asyncio
    async def test_tool_top_down(self, hierarchy_data):
        result = await reconcile_hierarchy(hierarchy=hierarchy_data, method="top_down")
        assert result["method"] == "top_down"
        assert "reconciled_tree" in result

    @pytest.mark.asyncio
    async def test_tool_bottom_up(self, hierarchy_data):
        result = await reconcile_hierarchy(hierarchy=hierarchy_data, method="bottom_up")
        assert result["is_consistent"] is True

    @pytest.mark.asyncio
    async def test_tool_middle_out(self, hierarchy_data):
        result = await reconcile_hierarchy(hierarchy=hierarchy_data, method="middle_out")
        assert result["method"] == "middle_out"

    @pytest.mark.asyncio
    async def test_tool_unknown_method(self, hierarchy_data):
        result = await reconcile_hierarchy(hierarchy=hierarchy_data, method="unknown")
        assert "error" in result
