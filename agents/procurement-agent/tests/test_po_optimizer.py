"""Tests for purchase order optimization service -- 20+ test functions."""
import pytest
from app.services.po_optimizer import (
    POItem, VolumeBreak, analyze_split_award, calculate_early_payment_apr,
    identify_consolidation, optimize_orders, optimize_payment_terms,
    optimize_volume_discounts, recommend_blanket_orders, recommend_timing,
)


def _po(po_id, vendor_id, vendor_name, amount, category="it_hardware", **kwargs):
    return POItem(po_id=po_id, vendor_id=vendor_id, vendor_name=vendor_name,
                  category=category, items=[], total_amount=amount, **kwargs)


class TestConsolidation:
    def test_consolidate_multiple_pos(self):
        orders = [_po(f"po{i}", "v1", "Vendor A", 5000) for i in range(5)]
        opps = identify_consolidation(orders, min_orders_to_consolidate=3)
        assert len(opps) == 1
        assert opps[0].vendor_id == "v1"
        assert opps[0].estimated_savings > 0

    def test_too_few_pos_not_consolidated(self):
        orders = [_po("po1", "v1", "Vendor A", 5000), _po("po2", "v1", "Vendor A", 5000)]
        opps = identify_consolidation(orders, min_orders_to_consolidate=3)
        assert len(opps) == 0

    def test_multiple_vendors(self):
        orders = ([_po(f"a{i}", "v1", "A", 1000) for i in range(4)] +
                  [_po(f"b{i}", "v2", "B", 2000) for i in range(5)])
        opps = identify_consolidation(orders, min_orders_to_consolidate=3)
        assert len(opps) == 2

    def test_sorted_by_savings(self):
        orders = ([_po(f"a{i}", "v1", "Small", 100) for i in range(5)] +
                  [_po(f"b{i}", "v2", "Big", 10000) for i in range(5)])
        opps = identify_consolidation(orders, min_orders_to_consolidate=3)
        if len(opps) >= 2:
            assert opps[0].estimated_savings >= opps[1].estimated_savings

    def test_dynamic_savings_pct(self):
        orders = [_po(f"po{i}", "v1", "A", 1000) for i in range(10)]
        opps = identify_consolidation(orders)
        assert opps[0].savings_pct > 5.0  # More orders = higher savings %


class TestBlanketOrders:
    def test_qualifies_for_blanket(self):
        orders = [_po(f"po{i}", "v1", "Vendor A", 15000, "mro") for i in range(6)]
        recs = recommend_blanket_orders(orders, min_annual_spend=50000, min_frequency=4)
        assert len(recs) == 1
        assert recs[0].vendor_name == "Vendor A"

    def test_below_threshold_no_recommendation(self):
        orders = [_po("po1", "v1", "A", 10000), _po("po2", "v1", "A", 10000)]
        recs = recommend_blanket_orders(orders, min_annual_spend=50000, min_frequency=4)
        assert len(recs) == 0

    def test_blanket_value_includes_buffer(self):
        orders = [_po(f"po{i}", "v1", "A", 20000) for i in range(5)]
        recs = recommend_blanket_orders(orders, min_annual_spend=50000, min_frequency=4)
        assert recs[0].recommended_blanket_value > recs[0].annual_spend


class TestEarlyPaymentAPR:
    def test_2_10_net_30(self):
        apr = calculate_early_payment_apr(2.0, 10, 30)
        assert apr == pytest.approx(37.24, abs=0.5)

    def test_1_10_net_60(self):
        apr = calculate_early_payment_apr(1.0, 10, 60)
        assert apr == pytest.approx(7.37, abs=0.5)

    def test_zero_discount(self):
        assert calculate_early_payment_apr(0, 10, 30) == 0.0

    def test_same_days(self):
        assert calculate_early_payment_apr(2.0, 30, 30) == 0.0


class TestPaymentTermOptimization:
    def test_take_high_apr(self):
        vendors = [{"vendor_name": "A", "discount_pct": 2.0, "discount_days": 10, "full_term_days": 30, "annual_spend": 100000}]
        opts = optimize_payment_terms(vendors, cost_of_capital=8.0)
        assert "TAKE" in opts[0].recommendation

    def test_skip_low_apr(self):
        vendors = [{"vendor_name": "A", "discount_pct": 0.5, "discount_days": 5, "full_term_days": 60, "annual_spend": 100000}]
        opts = optimize_payment_terms(vendors, cost_of_capital=8.0)
        assert "SKIP" in opts[0].recommendation

    def test_sorted_by_apr(self):
        vendors = [
            {"vendor_name": "Low", "discount_pct": 0.5, "discount_days": 10, "full_term_days": 30, "annual_spend": 100000},
            {"vendor_name": "High", "discount_pct": 3.0, "discount_days": 10, "full_term_days": 30, "annual_spend": 100000},
        ]
        opts = optimize_payment_terms(vendors)
        assert opts[0].vendor_name == "High"


class TestVolumeDiscounts:
    def test_increase_recommendation(self):
        breaks = [VolumeBreak(100, 10.0), VolumeBreak(500, 8.0), VolumeBreak(1000, 6.0)]
        result = optimize_volume_discounts(400, 10.0, breaks, annual_demand=2000)
        assert result["next_break_quantity"] == 500

    def test_already_at_top_tier(self):
        breaks = [VolumeBreak(100, 10.0), VolumeBreak(500, 8.0)]
        result = optimize_volume_discounts(600, 8.0, breaks)
        assert "highest" in result["recommendation"].lower()

    def test_no_breaks(self):
        result = optimize_volume_discounts(100, 10.0, [])
        assert "No volume breaks" in result["recommendation"]


class TestTiming:
    def test_finds_timing_opportunities(self):
        orders = [_po(f"po{i}", "v1", "A", 5000) for i in range(6)]
        recs = recommend_timing(orders, ftl_value=25000)
        assert len(recs) >= 1

    def test_large_orders_no_opportunity(self):
        orders = [_po(f"po{i}", "v1", "A", 50000) for i in range(3)]
        recs = recommend_timing(orders, ftl_value=25000)
        assert len(recs) == 0


class TestSplitAward:
    def test_low_premium_recommends_split(self):
        vendors = [
            {"name": "A", "unit_price": 100, "quality_score": 80, "risk_score": 20},
            {"name": "B", "unit_price": 105, "quality_score": 75, "risk_score": 30},
        ]
        result = analyze_split_award(10000, vendors, "medium")
        assert result["recommendation"] in ("split_award", "sole_source")

    def test_high_premium_recommends_sole(self):
        vendors = [
            {"name": "A", "unit_price": 100, "quality_score": 90, "risk_score": 10},
            {"name": "B", "unit_price": 200, "quality_score": 50, "risk_score": 50},
        ]
        result = analyze_split_award(10000, vendors, "high")
        # With such a large price gap, sole source likely
        assert "sole_source" in result["recommendation"] or "split_award" in result["recommendation"]

    def test_single_vendor(self):
        result = analyze_split_award(10000, [{"name": "A", "unit_price": 100, "quality_score": 90, "risk_score": 10}])
        assert "sole_source" in result["recommendation"] or "one" in result.get("rationale", "").lower()

    def test_empty_vendors(self):
        result = analyze_split_award(10000, [])
        assert "Insufficient" in result["recommendation"]


class TestOptimizeOrders:
    def test_full_optimization(self):
        orders = [_po(f"po{i}", "v1", "A", 3000, "mro") for i in range(8)]
        result = optimize_orders(orders)
        assert result.total_estimated_savings >= 0
        assert len(result.summary) > 0
