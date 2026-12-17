"""Tests for promotion_modeler.py — 22 tests covering baseline estimation,
lift calculation, cannibalization, halo effects, post-promo dip,
diminishing returns, and full impact assessment.
"""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.promotion_modeler import (
    estimate_baseline, calculate_lift, estimate_lift_by_type,
    estimate_cannibalization, estimate_halo, estimate_post_promo_dip,
    diminishing_returns_factor, assess_promotion_impact, PromoHistory,
)


class TestBaselineEstimation:
    def test_baseline_from_non_promo_periods(self):
        history = [100, 150, 100, 200, 100, 100]
        is_promo = [False, True, False, True, False, False]
        baseline = estimate_baseline(history, is_promo)
        assert 95 <= baseline <= 105

    def test_baseline_all_promo_falls_back_to_median(self):
        history = [100, 200, 150, 300, 250]
        is_promo = [True, True, True, True, True]
        baseline = estimate_baseline(history, is_promo)
        assert baseline == 200  # median

    def test_baseline_raises_on_length_mismatch(self):
        with pytest.raises(ValueError):
            estimate_baseline([1, 2, 3], [True, False])

    def test_baseline_trims_outliers(self):
        history = [100] * 18 + [500, 10]  # two outliers
        is_promo = [False] * 20
        baseline = estimate_baseline(history, is_promo)
        assert 95 <= baseline <= 105


class TestLiftCalculation:
    def test_lift_positive(self):
        assert calculate_lift(150, 100) == 50.0

    def test_lift_zero_baseline(self):
        assert calculate_lift(100, 0) == 0.0

    def test_lift_negative(self):
        assert calculate_lift(80, 100) == -20.0

    def test_lift_by_type_price_discount(self):
        lift = estimate_lift_by_type("price_discount", 20)
        assert lift > 0

    def test_lift_by_type_with_history(self):
        history = [PromoHistory("price_discount", 20, 45.0, 7, 1)]
        lift = estimate_lift_by_type("price_discount", 20, history)
        assert abs(lift - 45.0) < 1.0

    def test_deeper_discount_higher_lift(self):
        lift10 = estimate_lift_by_type("price_discount", 10)
        lift30 = estimate_lift_by_type("price_discount", 30)
        assert lift30 > lift10


class TestCannibalization:
    def test_cannibalization_increases_with_more_products(self):
        c5 = estimate_cannibalization("price_discount", 5)
        c20 = estimate_cannibalization("price_discount", 20)
        assert c20 > c5

    def test_cannibalization_capped_at_60(self):
        result = estimate_cannibalization("bogo", 100, discount_pct=80)
        assert result <= 60.0

    def test_same_brand_lower_cannibalization(self):
        same = estimate_cannibalization("price_discount", 10, same_brand=True)
        diff = estimate_cannibalization("price_discount", 10, same_brand=False)
        assert same < diff


class TestHaloEffect:
    def test_halo_positive(self):
        halo = estimate_halo("display", 5)
        assert halo > 0

    def test_display_higher_halo_than_discount(self):
        display_halo = estimate_halo("display", 5)
        discount_halo = estimate_halo("price_discount", 5)
        assert display_halo > discount_halo

    def test_halo_increases_with_related_products(self):
        h3 = estimate_halo("display", 3)
        h10 = estimate_halo("display", 10)
        assert h10 > h3


class TestPostPromoDip:
    def test_dip_for_stockpilable(self):
        dip = estimate_post_promo_dip("price_discount", 30, is_stockpilable=True)
        assert dip > 0

    def test_dip_minimal_for_perishable(self):
        dip = estimate_post_promo_dip("price_discount", 30, product_shelf_life_days=7, is_stockpilable=False)
        assert dip < 5

    def test_bogo_higher_dip_than_display(self):
        bogo_dip = estimate_post_promo_dip("bogo", 40)
        display_dip = estimate_post_promo_dip("display", 40)
        assert bogo_dip > display_dip


class TestDiminishingReturns:
    def test_first_promo_factor_is_one(self):
        assert diminishing_returns_factor(1) == 1.0

    def test_factor_decreases_with_repeats(self):
        f2 = diminishing_returns_factor(2)
        f5 = diminishing_returns_factor(5)
        assert f2 > f5

    def test_factor_always_positive(self):
        assert diminishing_returns_factor(20) > 0


class TestFullImpactAssessment:
    def test_assessment_returns_all_fields(self):
        effect = assess_promotion_impact(
            baseline_demand=1000, unit_price=50, promo_type="price_discount",
            discount_pct=20, duration_periods=2,
        )
        assert effect.lift_pct > 0
        assert effect.net_incremental_units != 0
        assert effect.roi != 0

    def test_net_incremental_positive_for_good_promo(self):
        effect = assess_promotion_impact(
            baseline_demand=500, unit_price=30, promo_type="display",
            discount_pct=10,
        )
        assert effect.net_incremental_units > 0

    def test_diminishing_factor_applied_to_repeat(self):
        e1 = assess_promotion_impact(baseline_demand=100, unit_price=10, promo_type="price_discount", discount_pct=15, repeat_count=1)
        e3 = assess_promotion_impact(baseline_demand=100, unit_price=10, promo_type="price_discount", discount_pct=15, repeat_count=3)
        assert e1.lift_pct > e3.lift_pct
