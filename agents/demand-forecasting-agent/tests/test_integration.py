"""Integration tests — 17 tests exercising end-to-end workflows across
multiple services: forecast → accuracy, promo → inventory, hierarchy
reconciliation, demand sensing pipelines, and S&OP report generation.
"""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services import statistical_forecaster as sf
from app.services import demand_decomposer as dd
from app.services import promotion_modeler as pm
from app.services import inventory_optimizer as inv
from app.services import accuracy_tracker as at
from app.services import demand_sensing as ds
from app.tools.reconcile_hierarchy import reconcile_hierarchy
from app.tools.generate_sop_summary import generate_sop_summary


class TestForecastToAccuracyPipeline:
    """Generate a forecast, then measure its accuracy against held-out data."""

    def test_consumer_electronics_pipeline(self, consumer_electronics_demand):
        train = consumer_electronics_demand[:24]
        test_data = consumer_electronics_demand[24:]

        # Generate forecast
        result = sf.auto_select(train, seasonal_period=12, horizon=len(test_data))

        # Measure accuracy
        report = at.generate_accuracy_report("elec-001", test_data, result.values)
        assert report.mape < 100  # reasonable
        assert report.periods_evaluated == len(test_data)

    def test_pharmaceutical_pipeline(self, pharmaceutical_demand):
        train = pharmaceutical_demand[:24]
        test_data = pharmaceutical_demand[24:]

        result = sf.auto_select(train, horizon=len(test_data))
        report = at.generate_accuracy_report("pharma-001", test_data, result.values)
        assert report.mape < 30  # stable demand should be accurate

    def test_intermittent_pipeline(self, intermittent_demand):
        train = intermittent_demand[:24]
        test_data = intermittent_demand[24:]

        result = sf.auto_select(train, horizon=len(test_data))
        assert result.method == "croston"
        assert len(result.values) == len(test_data)


class TestPromoToInventoryPipeline:
    """Assess promotion impact, then optimize inventory."""

    def test_promo_increases_needed_inventory(self, flat_demand):
        # Baseline inventory
        base_params = inv.optimize(flat_demand, service_level=0.95)

        # Assess promotion
        effect = pm.assess_promotion_impact(
            baseline_demand=100, unit_price=50,
            promo_type="price_discount", discount_pct=25,
        )

        # Adjust demand for promo period
        adjusted_demand = [d + effect.lift_units / 12 for d in flat_demand]
        promo_params = inv.optimize(adjusted_demand, service_level=0.95)

        # Promoted inventory should be higher
        assert promo_params.reorder_point >= base_params.reorder_point

    def test_deep_discount_higher_safety_stock(self, flat_demand):
        effect = pm.assess_promotion_impact(
            baseline_demand=100, unit_price=50,
            promo_type="bogo", discount_pct=50,
        )
        adjusted = [d + effect.lift_units / 12 for d in flat_demand]
        params = inv.optimize(adjusted, service_level=0.95)
        assert params.safety_stock > 0


class TestDecompositionToForecastPipeline:
    """Decompose demand, then use components to inform forecasting."""

    def test_seasonal_decomposition_matches_forecast(self, seasonal_demand):
        # Decompose
        decomp = dd.decompose(seasonal_demand, period=12)
        assert decomp.seasonality_strength > 0.3

        # Forecast should pick seasonal method
        result = sf.auto_select(seasonal_demand, seasonal_period=12, horizon=12)
        assert "holt_winters" in result.method

    def test_trend_decomposition_consistent(self, trending_demand):
        padded = trending_demand + [trending_demand[-1] + 3 * i for i in range(12)]
        decomp = dd.decompose(padded, period=12, model_type="additive")
        assert decomp.trend_direction == "increasing"


class TestDemandSensingToForecastAdjustment:
    """Detect demand signals and adjust forecasts accordingly."""

    def test_regime_change_adjusts_forecast(self):
        data = [100] * 24 + [200] * 12
        stat_forecast = [100] * 6

        result = ds.sense_demand(data, statistical_forecast=stat_forecast)
        if result.adjusted_forecast:
            # Adjusted should be pulled toward recent level
            assert result.adjusted_forecast[0] > 100

    def test_eol_detection_with_fashion(self, fashion_demand):
        result = ds.sense_demand(fashion_demand)
        eol_signals = [s for s in result.signals if s.signal_type == "eol"]
        assert len(eol_signals) > 0


class TestHierarchyReconciliation:
    @pytest.mark.asyncio
    async def test_full_reconciliation_workflow(self, hierarchy_data):
        # Top-down
        td = await reconcile_hierarchy(hierarchy=hierarchy_data, method="top_down")
        assert td["is_consistent"] is True

        # Bottom-up
        bu = await reconcile_hierarchy(hierarchy=hierarchy_data, method="bottom_up")
        assert bu["is_consistent"] is True

        # Middle-out
        mo = await reconcile_hierarchy(hierarchy=hierarchy_data, method="middle_out")
        assert mo["is_consistent"] is True

    @pytest.mark.asyncio
    async def test_reconciliation_generates_adjustments(self, hierarchy_data):
        result = await reconcile_hierarchy(hierarchy=hierarchy_data, method="bottom_up")
        assert len(result["adjustments"]) > 0


class TestSOPReportGeneration:
    @pytest.mark.asyncio
    async def test_sop_report_complete(self):
        products = [
            {
                "name": "Widget A", "forecast_demand": 5000, "forecast_revenue": 100000,
                "accuracy_mape": 12, "inventory_health": "healthy",
                "risks": ["Supply chain disruption"], "opportunities": ["New market expansion"],
            },
            {
                "name": "Widget B", "forecast_demand": 3000, "forecast_revenue": 60000,
                "accuracy_mape": 25, "inventory_health": "overstock",
                "risks": ["Competitor pricing"], "opportunities": [],
            },
            {
                "name": "Widget C", "forecast_demand": 1000, "forecast_revenue": 30000,
                "accuracy_mape": 8, "inventory_health": "critical",
                "risks": [], "opportunities": ["Seasonal promo opportunity"],
            },
        ]

        result = await generate_sop_summary(products=products, period_label="Q2 2025")
        assert result["total_demand_forecast"] == 9000
        assert result["total_revenue_forecast"] == 190000
        assert len(result["recommendations"]) > 0
        assert "executive_narrative" in result

    @pytest.mark.asyncio
    async def test_sop_flags_accuracy_issues(self):
        products = [
            {
                "name": "Inaccurate", "forecast_demand": 100, "forecast_revenue": 1000,
                "accuracy_mape": 50, "inventory_health": "healthy",
                "risks": [], "opportunities": [],
            },
        ]
        result = await generate_sop_summary(products=products)
        assert any("accuracy" in r.lower() for r in result["recommendations"])

    @pytest.mark.asyncio
    async def test_sop_flags_critical_inventory(self):
        products = [
            {
                "name": "Critical Item", "forecast_demand": 500, "forecast_revenue": 10000,
                "accuracy_mape": 10, "inventory_health": "critical",
                "risks": [], "opportunities": [],
            },
        ]
        result = await generate_sop_summary(products=products)
        assert result["inventory_health"]["critical"] == 1
        assert any("critical" in r.lower() for r in result["recommendations"])


class TestCrossServiceConsistency:
    """Verify that services produce consistent results when chained."""

    def test_forecast_residuals_match_accuracy(self, seasonal_demand):
        result = sf.holt_winters(seasonal_demand, seasonal_period=12, horizon=0, multiplicative=True)
        fitted = result.fitted
        actual = seasonal_demand[:len(fitted)]

        # Residuals from forecaster should match accuracy tracker MAD
        residuals = [abs(a - f) for a, f in zip(actual, fitted)]
        expected_mad = sum(residuals) / len(residuals)
        computed_mad = at.mad(actual, fitted)
        assert abs(expected_mad - computed_mad) < 0.01

    def test_abc_xyz_matches_cv_calculation(self, flat_demand):
        params = inv.optimize(flat_demand)
        # Flat demand should have low CV -> X classification
        assert params.xyz_class == "X"
