"""Tests for spare parts inventory optimisation — EOQ, safety stock, reorder
point, criticality classification, stockout risk, obsolescence.  20+ tests.
"""

import math

import pytest

from app.services.parts_optimizer import (
    InventoryParams,
    PartDemand,
    _approx_normal_cdf,
    assess_obsolescence_risk,
    calculate_eoq,
    calculate_eoq_with_shortage,
    calculate_reorder_point,
    calculate_safety_stock,
    calculate_safety_stock_with_lead_time_variability,
    calculate_stockout_risk,
    calculate_total_annual_cost,
    check_reorder_needed,
    classify_abc,
    classify_ved,
    combined_criticality_score,
    optimize_inventory,
    z_score_for_service_level,
)


# ---------------------------------------------------------------------------
# EOQ
# ---------------------------------------------------------------------------

class TestEOQ:
    def test_basic_eoq(self):
        # Q* = sqrt(2 * 1000 * 50 / 5) = sqrt(20000) = 141
        eoq = calculate_eoq(1000, 50, 5)
        assert eoq == 141

    def test_small_demand(self):
        eoq = calculate_eoq(1, 50, 5)
        assert eoq >= 1

    def test_zero_demand(self):
        assert calculate_eoq(0, 50, 5) == 1

    def test_eoq_with_shortage(self):
        eoq = calculate_eoq_with_shortage(1000, 50, 5, 20)
        assert eoq >= calculate_eoq(1000, 50, 5)

    def test_eoq_increases_with_demand(self):
        e1 = calculate_eoq(100, 50, 5)
        e2 = calculate_eoq(1000, 50, 5)
        assert e2 > e1

    def test_eoq_increases_with_order_cost(self):
        e1 = calculate_eoq(1000, 10, 5)
        e2 = calculate_eoq(1000, 100, 5)
        assert e2 > e1


# ---------------------------------------------------------------------------
# Safety stock
# ---------------------------------------------------------------------------

class TestSafetyStock:
    def test_basic_safety_stock(self):
        ss = calculate_safety_stock(0.95, 2.0, 7)
        assert ss > 0

    def test_higher_service_level_more_stock(self):
        ss95 = calculate_safety_stock(0.95, 2.0, 7)
        ss99 = calculate_safety_stock(0.99, 2.0, 7)
        assert ss99 >= ss95

    def test_longer_lead_time_more_stock(self):
        ss7 = calculate_safety_stock(0.95, 2.0, 7)
        ss14 = calculate_safety_stock(0.95, 2.0, 14)
        assert ss14 > ss7

    def test_zero_variability(self):
        assert calculate_safety_stock(0.95, 0.0, 7) == 0

    def test_with_lead_time_variability(self):
        ss = calculate_safety_stock_with_lead_time_variability(0.95, 5.0, 2.0, 7.0, 2.0)
        assert ss > 0
        # Should be larger than without lead time variability
        ss_simple = calculate_safety_stock(0.95, 2.0, 7)
        assert ss >= ss_simple


# ---------------------------------------------------------------------------
# Z-score for service level
# ---------------------------------------------------------------------------

class TestZScore:
    def test_95_percent(self):
        z = z_score_for_service_level(0.95)
        assert 1.6 < z < 1.7

    def test_99_percent(self):
        z = z_score_for_service_level(0.99)
        assert 2.3 < z < 2.4

    def test_50_percent(self):
        z = z_score_for_service_level(0.5)
        assert abs(z) < 0.1

    def test_zero(self):
        assert z_score_for_service_level(0.0) == 0.0

    def test_one(self):
        assert z_score_for_service_level(1.0) == 4.0


# ---------------------------------------------------------------------------
# Reorder point
# ---------------------------------------------------------------------------

class TestReorderPoint:
    def test_basic_rop(self):
        rop = calculate_reorder_point(5.0, 7, 10)
        assert rop == 45  # 5*7 + 10

    def test_zero_demand(self):
        rop = calculate_reorder_point(0.0, 7, 5)
        assert rop == 5  # Just safety stock


# ---------------------------------------------------------------------------
# Criticality classification
# ---------------------------------------------------------------------------

class TestCriticality:
    def test_ved_ordering(self):
        assert classify_ved("vital") < classify_ved("essential") < classify_ved("desirable")

    def test_abc_classification(self):
        parts = [
            {"part_id": "a", "unit_cost": 500, "annual_demand": 100},
            {"part_id": "b", "unit_cost": 10, "annual_demand": 50},
            {"part_id": "c", "unit_cost": 2, "annual_demand": 20},
        ]
        result = classify_abc(parts)
        assert result["a"] == "A"
        assert result["c"] == "C"

    def test_combined_score(self):
        assert combined_criticality_score("vital", "A") == 1
        assert combined_criticality_score("desirable", "C") == 5

    def test_abc_empty(self):
        assert classify_abc([]) == {}


# ---------------------------------------------------------------------------
# Total annual cost
# ---------------------------------------------------------------------------

class TestTotalCost:
    def test_cost_structure(self):
        costs = calculate_total_annual_cost(1000, 141, 50, 5)
        assert costs["order_cost"] > 0
        assert costs["holding_cost"] > 0
        assert costs["total"] == costs["order_cost"] + costs["holding_cost"]

    def test_eoq_minimises_cost(self):
        eoq = calculate_eoq(1000, 50, 5)
        cost_eoq = calculate_total_annual_cost(1000, eoq, 50, 5)["total"]
        cost_high = calculate_total_annual_cost(1000, eoq * 3, 50, 5)["total"]
        cost_low = calculate_total_annual_cost(1000, max(1, eoq // 3), 50, 5)["total"]
        assert cost_eoq <= cost_high
        assert cost_eoq <= cost_low


# ---------------------------------------------------------------------------
# Stockout risk
# ---------------------------------------------------------------------------

class TestStockoutRisk:
    def test_high_stock_low_risk(self):
        result = calculate_stockout_risk(100, 5.0, 7, 2.0)
        assert result["stockout_probability"] < 0.05

    def test_zero_stock_high_risk(self):
        result = calculate_stockout_risk(0, 5.0, 7, 2.0)
        assert result["stockout_probability"] > 0.5

    def test_days_of_stock(self):
        result = calculate_stockout_risk(50, 5.0, 7, 2.0)
        assert result["days_of_stock"] == 10.0


# ---------------------------------------------------------------------------
# Reorder check
# ---------------------------------------------------------------------------

class TestReorderCheck:
    def test_needs_reorder(self):
        result = check_reorder_needed(3, 10)
        assert result["needs_reorder"] is True

    def test_no_reorder_needed(self):
        result = check_reorder_needed(20, 10)
        assert result["needs_reorder"] is False

    def test_emergency_urgency(self):
        result = check_reorder_needed(0, 10)
        assert result["urgency"] == "emergency"

    def test_pending_orders_counted(self):
        result = check_reorder_needed(3, 10, pending_orders=10)
        assert result["needs_reorder"] is False


# ---------------------------------------------------------------------------
# Obsolescence risk
# ---------------------------------------------------------------------------

class TestObsolescenceRisk:
    def test_new_equipment_low_risk(self):
        result = assess_obsolescence_risk(2.0, 20.0, "available", 1)
        assert result["risk_level"] == "low"

    def test_old_equipment_high_risk(self):
        result = assess_obsolescence_risk(18.0, 20.0, "discontinued", 30)
        assert result["risk_level"] == "high"

    def test_limited_availability(self):
        result = assess_obsolescence_risk(10.0, 20.0, "limited", 6)
        assert result["risk_score"] > 0


# ---------------------------------------------------------------------------
# Full optimisation
# ---------------------------------------------------------------------------

class TestOptimizeInventory:
    def test_full_optimisation(self, sample_parts):
        p = sample_parts[0]
        demand = PartDemand(
            part_id=p["part_id"], part_number=p["part_number"],
            annual_demand=p["annual_demand"], demand_std_dev=0.5,
            unit_cost=p["unit_cost"], order_cost=150.0,
            holding_cost_rate=0.25, lead_time_days=p["lead_time_days"],
            service_level=0.95, criticality=p["criticality"],
        )
        result = optimize_inventory(demand)
        assert isinstance(result, InventoryParams)
        assert result.eoq > 0
        assert result.safety_stock >= 0
        assert result.reorder_point >= result.safety_stock
