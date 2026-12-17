"""Tests for inventory_optimizer.py — 27 tests covering safety stock, EOQ,
reorder point, service levels, fill rate, ABC-XYZ classification, total
cost, and the full optimize() function.
"""

import math
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.inventory_optimizer import (
    z_score, safety_stock_simple, safety_stock_variable,
    reorder_point, eoq, fill_rate, days_of_supply,
    classify_abc, classify_xyz, total_annual_cost, optimize,
)


class TestZScore:
    def test_z_95(self):
        assert abs(z_score(0.95) - 1.645) < 0.01

    def test_z_99(self):
        assert abs(z_score(0.99) - 2.326) < 0.01

    def test_z_50_is_zero(self):
        assert z_score(0.5) == 0.0

    def test_z_interpolated(self):
        z = z_score(0.925)
        assert 1.282 < z < 1.645


class TestSafetyStock:
    def test_simple_safety_stock_positive(self):
        ss = safety_stock_simple(demand_std=20, lead_time_days=14, review_period_days=7, service_level=0.95)
        assert ss > 0

    def test_higher_service_level_higher_ss(self):
        ss95 = safety_stock_simple(20, 14, 7, 0.95)
        ss99 = safety_stock_simple(20, 14, 7, 0.99)
        assert ss99 > ss95

    def test_variable_safety_stock(self):
        ss = safety_stock_variable(avg_demand=100, demand_std=20, avg_lead_time_days=14, lead_time_std_days=3, service_level=0.95)
        assert ss > 0

    def test_zero_variability_zero_ss(self):
        ss = safety_stock_simple(0, 14, 7, 0.95)
        assert ss == 0

    def test_longer_lead_time_higher_ss(self):
        ss14 = safety_stock_simple(20, 14, 7, 0.95)
        ss30 = safety_stock_simple(20, 30, 7, 0.95)
        assert ss30 > ss14


class TestReorderPoint:
    def test_rop_formula(self):
        rop = reorder_point(avg_demand_per_day=10, lead_time_days=14, safety_stock_qty=50)
        assert rop == 10 * 14 + 50

    def test_rop_zero_demand(self):
        rop = reorder_point(0, 14, 50)
        assert rop == 50


class TestEOQ:
    def test_eoq_classic_formula(self):
        q = eoq(annual_demand=10000, ordering_cost=50, holding_cost_per_unit=2)
        expected = math.sqrt(2 * 10000 * 50 / 2)
        assert abs(q - expected) < 0.01

    def test_eoq_zero_holding_cost(self):
        assert eoq(10000, 50, 0) == 0.0

    def test_eoq_higher_demand_higher_quantity(self):
        q1 = eoq(5000, 50, 2)
        q2 = eoq(20000, 50, 2)
        assert q2 > q1


class TestFillRate:
    def test_fill_rate_high_safety_stock(self):
        fr = fill_rate(safety_stock_qty=100, demand_std=20, order_quantity=200)
        assert fr > 0.95

    def test_fill_rate_zero_safety_stock(self):
        fr = fill_rate(0, 20, 200)
        assert 0 < fr < 1

    def test_fill_rate_max_one(self):
        fr = fill_rate(1000, 10, 100)
        assert fr <= 1.0


class TestDaysOfSupply:
    def test_dos_calculation(self):
        dos = days_of_supply(on_hand=300, in_transit=100, avg_demand_per_day=10)
        assert dos == 40.0

    def test_dos_zero_demand(self):
        dos = days_of_supply(100, 0, 0)
        assert dos == float("inf")


class TestABCClassification:
    def test_abc_top_product_is_a(self):
        products = [
            {"id": "1", "annual_revenue": 80000},
            {"id": "2", "annual_revenue": 15000},
            {"id": "3", "annual_revenue": 5000},
        ]
        result = classify_abc(products)
        assert result["1"] == "A"

    def test_abc_bottom_product_is_c(self):
        products = [
            {"id": str(i), "annual_revenue": 100 - i} for i in range(20)
        ]
        result = classify_abc(products)
        assert result["19"] == "C"

    def test_abc_handles_zero_revenue(self):
        products = [{"id": "1", "annual_revenue": 0}]
        result = classify_abc(products)
        assert result["1"] == "C"


class TestXYZClassification:
    def test_xyz_stable_is_x(self):
        products = [{"id": "1", "demand_history": [100] * 12}]
        result = classify_xyz(products)
        assert result["1"] == "X"

    def test_xyz_variable_is_y(self):
        import random; random.seed(1)
        products = [{"id": "1", "demand_history": [100 + random.gauss(0, 60) for _ in range(24)]}]
        result = classify_xyz(products)
        assert result["1"] in ("Y", "Z")

    def test_xyz_empty_history_is_z(self):
        products = [{"id": "1", "demand_history": []}]
        result = classify_xyz(products)
        assert result["1"] == "Z"


class TestTotalAnnualCost:
    def test_cost_returns_three_values(self):
        h, o, t = total_annual_cost(10000, 500, 50, 10, 0.25, 100)
        assert h > 0
        assert o > 0
        assert abs(t - (h + o)) < 0.01

    def test_cost_zero_order_qty(self):
        h, o, t = total_annual_cost(10000, 0, 50, 10)
        assert t == 0.0


class TestFullOptimize:
    def test_optimize_returns_all_fields(self, flat_demand):
        result = optimize(flat_demand)
        assert result.safety_stock >= 0
        assert result.reorder_point >= 0
        assert result.reorder_quantity > 0
        assert result.fill_rate > 0
        assert result.total_annual_cost >= 0

    def test_optimize_pharmaceutical_stable(self, pharmaceutical_demand):
        result = optimize(pharmaceutical_demand, service_level=0.99, lead_time_days=30)
        assert result.safety_stock > 0
        assert result.xyz_class == "X"  # stable demand

    def test_optimize_raises_on_insufficient_data(self):
        with pytest.raises(ValueError):
            optimize([100])

    def test_higher_service_level_higher_cost(self, flat_demand):
        r95 = optimize(flat_demand, service_level=0.95)
        r99 = optimize(flat_demand, service_level=0.99)
        assert r99.safety_stock >= r95.safety_stock
