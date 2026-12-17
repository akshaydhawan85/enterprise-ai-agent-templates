"""Tests for vendor evaluation service -- 25+ test functions."""
import math
import pytest
from app.services.vendor_evaluator import (
    EvaluationWeights,
    VendorMetrics,
    _clamp,
    classify_vendor,
    compare_vendors,
    evaluate_vendor,
    identify_strengths_and_improvements,
    score_cost,
    score_delivery,
    score_esg,
    score_quality,
    score_risk,
    EvaluationResult,
)


class TestClamp:
    def test_clamp_within_range(self):
        assert _clamp(50.0) == 50.0

    def test_clamp_below_zero(self):
        assert _clamp(-10.0) == 0.0

    def test_clamp_above_hundred(self):
        assert _clamp(150.0) == 100.0

    def test_clamp_custom_bounds(self):
        assert _clamp(5.0, 10.0, 20.0) == 10.0


class TestScoreQuality:
    def test_perfect_quality(self):
        m = VendorMetrics(defect_rate_ppm=0, returns_rate=0.0, quality_certifications=["iso_9001", "as9100"], audit_score=95)
        score, details = score_quality(m)
        assert score > 80

    def test_zero_defects_scores_high(self):
        m = VendorMetrics(defect_rate_ppm=0)
        score, details = score_quality(m)
        assert details["defect_score"] == 100.0

    def test_high_defect_rate_scores_low(self):
        m = VendorMetrics(defect_rate_ppm=10000)
        score, details = score_quality(m)
        assert details["defect_score"] == 0.0

    def test_returns_rate_at_10pct(self):
        m = VendorMetrics(returns_rate=0.10)
        _, details = score_quality(m)
        assert details["returns_score"] == 0.0

    def test_certifications_add_to_score(self):
        m1 = VendorMetrics(quality_certifications=[])
        m2 = VendorMetrics(quality_certifications=["iso_9001", "iso_14001"])
        s1, _ = score_quality(m1)
        s2, _ = score_quality(m2)
        assert s2 > s1

    def test_audit_score_contributes(self):
        m = VendorMetrics(audit_score=90)
        _, details = score_quality(m)
        assert details["audit_score"] == 90.0

    def test_quality_score_within_bounds(self):
        m = VendorMetrics(defect_rate_ppm=500, returns_rate=0.02, quality_certifications=["iso_9001"], audit_score=70)
        score, _ = score_quality(m)
        assert 0 <= score <= 100


class TestScoreCost:
    def test_lower_price_than_market(self):
        m = VendorMetrics(unit_price=80, market_avg_price=100)
        score, details = score_cost(m)
        assert details["price_score"] > 50

    def test_higher_price_than_market(self):
        m = VendorMetrics(unit_price=120, market_avg_price=100)
        _, details = score_cost(m)
        assert details["price_score"] < 50

    def test_long_payment_terms_score_higher(self):
        m = VendorMetrics(payment_terms_days=90)
        _, details = score_cost(m)
        assert details["terms_score"] >= 90

    def test_volume_discount_bonus(self):
        m = VendorMetrics(volume_discount_pct=10)
        _, details = score_cost(m)
        assert details["volume_discount_score"] == 100.0

    def test_cost_score_within_bounds(self):
        m = VendorMetrics(unit_price=100, market_avg_price=100, payment_terms_days=30)
        score, _ = score_cost(m)
        assert 0 <= score <= 100


class TestScoreDelivery:
    def test_perfect_delivery(self):
        m = VendorMetrics(on_time_delivery_rate=98, avg_lead_time_days=10, lead_time_variance=1, flexibility_score=90)
        score, _ = score_delivery(m)
        assert score > 80

    def test_poor_delivery(self):
        m = VendorMetrics(on_time_delivery_rate=50, avg_lead_time_days=30, lead_time_variance=20, flexibility_score=20)
        score, _ = score_delivery(m)
        assert score < 50

    def test_consistent_lead_time(self):
        m = VendorMetrics(avg_lead_time_days=10, lead_time_variance=0.5)
        _, details = score_delivery(m)
        assert details["lead_time_consistency_score"] > 90


class TestScoreRisk:
    def test_safe_z_score(self):
        m = VendorMetrics(altman_z_score=3.5)
        score, details = score_risk(m)
        assert details["financial_stability_score"] > 80

    def test_distress_z_score(self):
        m = VendorMetrics(altman_z_score=1.2)
        score, details = score_risk(m)
        assert details["financial_stability_score"] < 30

    def test_grey_zone_z_score(self):
        m = VendorMetrics(altman_z_score=2.0)
        _, details = score_risk(m)
        assert 30 <= details["financial_stability_score"] <= 80

    def test_bcp_improves_score(self):
        m1 = VendorMetrics(has_bcp=False)
        m2 = VendorMetrics(has_bcp=True)
        s1, _ = score_risk(m1)
        s2, _ = score_risk(m2)
        assert s2 > s1

    def test_single_source_penalty(self):
        m = VendorMetrics(single_source=True, has_bcp=True)
        _, details = score_risk(m)
        assert details["bcp_score"] < 100


class TestScoreESG:
    def test_low_carbon_scores_high(self):
        m = VendorMetrics(carbon_footprint_tons=50, industry_avg_carbon=100)
        _, details = score_esg(m)
        assert details["environmental_score"] > 70

    def test_diversity_certified_bonus(self):
        m1 = VendorMetrics(diversity_certified=False)
        m2 = VendorMetrics(diversity_certified=True)
        s1, _ = score_esg(m1)
        s2, _ = score_esg(m2)
        assert s2 > s1

    def test_labor_violations_penalty(self):
        m = VendorMetrics(labor_violations=3)
        _, details = score_esg(m)
        assert details["social_score"] < 50


class TestClassification:
    def test_strategic(self):
        assert classify_vendor(88) == "strategic"

    def test_preferred(self):
        assert classify_vendor(75) == "preferred"

    def test_approved(self):
        assert classify_vendor(60) == "approved"

    def test_conditional(self):
        assert classify_vendor(45) == "conditional"

    def test_not_approved(self):
        assert classify_vendor(30) == "not_approved"

    def test_boundary_85(self):
        assert classify_vendor(85) == "strategic"


class TestEvaluateVendor:
    def test_full_evaluation_returns_all_fields(self):
        m = VendorMetrics(defect_rate_ppm=100, returns_rate=0.01, on_time_delivery_rate=95, altman_z_score=3.2, audit_score=85)
        result = evaluate_vendor(m)
        assert isinstance(result, EvaluationResult)
        assert result.composite_score > 0
        assert result.classification in ("strategic", "preferred", "approved", "conditional", "not_approved")

    def test_custom_weights(self):
        m = VendorMetrics(on_time_delivery_rate=95, defect_rate_ppm=100)
        w = EvaluationWeights(quality=0.50, cost=0.10, delivery=0.20, risk=0.10, esg=0.10)
        result = evaluate_vendor(m, w)
        assert result.composite_score > 0

    def test_weights_auto_normalize(self):
        w = EvaluationWeights(quality=1, cost=1, delivery=1, risk=1, esg=1)
        assert not w.validate()
        nw = w.normalized()
        assert math.isclose(nw.quality + nw.cost + nw.delivery + nw.risk + nw.esg, 1.0, abs_tol=0.01)

    def test_compare_vendors(self):
        evals = {
            "Vendor A": evaluate_vendor(VendorMetrics(defect_rate_ppm=50, on_time_delivery_rate=95)),
            "Vendor B": evaluate_vendor(VendorMetrics(defect_rate_ppm=500, on_time_delivery_rate=80)),
        }
        ranking = compare_vendors(evals)
        assert len(ranking) == 2
        assert ranking[0]["rank"] == 1
        assert ranking[0]["composite_score"] >= ranking[1]["composite_score"]
