"""Tests for price benchmarking service -- 20+ test functions."""
import pytest
from app.services.price_benchmarker import (
    COMMODITY_PRICES, INDUSTRY_MARGINS, LABOR_RATES,
    LandedCostResult, ShouldCostModel, analyze_price_variance,
    benchmark_price, build_should_cost, calculate_landed_cost,
    get_commodity_trend,
)


class TestBuildShouldCost:
    def test_basic_should_cost(self):
        materials = [{"name": "Steel", "commodity_key": "steel_hot_rolled", "quantity": 0.5, "unit": "ton"}]
        model = build_should_cost(materials, labor_hours=2.0, geography="US")
        assert model.should_cost > 0
        assert model.total_material_cost > 0

    def test_labor_rate_by_geography(self):
        m1 = build_should_cost([], labor_hours=10, geography="US")
        m2 = build_should_cost([], labor_hours=10, geography="China")
        assert m1.total_labor_cost > m2.total_labor_cost

    def test_overhead_calculation(self):
        model = build_should_cost([], labor_hours=10, geography="US", overhead_rate=0.30)
        assert model.overhead_cost == model.direct_costs * 0.30

    def test_margin_from_industry(self):
        model = build_should_cost([], labor_hours=1, industry="pharma")
        low, high = INDUSTRY_MARGINS["pharma"]
        expected_rate = (low + high) / 2
        assert model.margin_rate == pytest.approx(expected_rate, abs=0.01)

    def test_custom_margin(self):
        model = build_should_cost([], labor_hours=1, margin_rate=0.20)
        assert model.margin_rate == 0.20

    def test_multiple_materials(self):
        materials = [
            {"name": "Steel", "commodity_key": "steel_hot_rolled", "quantity": 1.0, "unit": "ton"},
            {"name": "Copper", "commodity_key": "copper", "quantity": 0.1, "unit": "ton"},
        ]
        model = build_should_cost(materials, labor_hours=5.0)
        assert len(model.material_costs) == 2
        assert model.total_material_cost > 0

    def test_unknown_commodity(self):
        materials = [{"name": "Unobtanium", "commodity_key": "unobtanium", "quantity": 1, "unit": "kg"}]
        model = build_should_cost(materials, labor_hours=0)
        assert model.material_costs[0].price_source == "estimated"


class TestCalculateLandedCost:
    def test_basic_landed_cost(self):
        result = calculate_landed_cost(100.0, 1000, "China", "US", duty_rate=0.05)
        assert result.total_landed > 100000  # More than unit price * qty
        assert result.customs_duty == 5000.0
        assert result.landed_premium_pct > 0

    def test_dpp_minimal_freight(self):
        result = calculate_landed_cost(100.0, 100, "China", "US", incoterms="DDP")
        assert result.freight_cost == 0.0

    def test_insurance_calculated(self):
        result = calculate_landed_cost(50.0, 1000)
        assert result.insurance == pytest.approx(50000 * 0.005, abs=1)

    def test_domestic_lower_freight(self):
        china = calculate_landed_cost(100, 100, "China", "US")
        mexico = calculate_landed_cost(100, 100, "Mexico", "US")
        assert mexico.freight_cost < china.freight_cost

    def test_zero_quantity(self):
        result = calculate_landed_cost(100.0, 0)
        assert result.total_landed == 0.0


class TestBenchmarkPrice:
    def test_below_market(self):
        result = benchmark_price(80.0, [90, 100, 110, 120, 130])
        assert result.position == "below_market"
        assert result.savings_potential == 0.0

    def test_above_market(self):
        result = benchmark_price(150.0, [80, 90, 100, 110, 120])
        assert result.position == "above_market"
        assert result.savings_potential > 0

    def test_at_market(self):
        result = benchmark_price(100.0, [80, 90, 100, 110, 120])
        assert result.position == "at_market"

    def test_with_should_cost(self):
        model = build_should_cost(
            [{"name": "Steel", "commodity_key": "steel_hot_rolled", "quantity": 0.1, "unit": "ton"}],
            labor_hours=1.0,
        )
        result = benchmark_price(200.0, [150, 180, 200], model)
        assert result.should_cost > 0
        assert "materials" in result.cost_breakdown

    def test_empty_market_prices(self):
        result = benchmark_price(100.0, [])
        assert result.market_median == 0.0

    def test_recommendation_text(self):
        result = benchmark_price(150.0, [80, 90, 100, 110, 120])
        assert len(result.recommendation) > 0


class TestPriceVariance:
    def test_rate_variance(self):
        result = analyze_price_variance(actual_price=110, benchmark_price=100, actual_quantity=100, planned_quantity=100)
        assert result["rate_variance"] == 1000  # (110-100)*100

    def test_volume_variance(self):
        result = analyze_price_variance(actual_price=100, benchmark_price=100, actual_quantity=120, planned_quantity=100)
        assert result["volume_variance"] == 2000  # (120-100)*100

    def test_total_variance(self):
        result = analyze_price_variance(actual_price=110, benchmark_price=100, actual_quantity=120, planned_quantity=100)
        assert result["total_variance"] == result["rate_variance"] + result["volume_variance"] + result["mix_variance"]

    def test_root_cause_rate(self):
        result = analyze_price_variance(actual_price=150, benchmark_price=100, actual_quantity=100, planned_quantity=100)
        assert "price" in result["root_cause"].lower() or "rate" in result["root_cause"].lower()


class TestCommodityTrend:
    def test_known_commodity(self):
        result = get_commodity_trend("steel_hot_rolled")
        assert "commodity" in result
        assert "recommendation" in result

    def test_unknown_commodity(self):
        result = get_commodity_trend("unobtanium")
        assert "error" in result

    def test_all_commodities_have_recommendation(self):
        for key in COMMODITY_PRICES:
            result = get_commodity_trend(key)
            assert "recommendation" in result
