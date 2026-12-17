"""Tests for supplier quality scoring engine (20+ tests)."""

import pytest
from app.services.supplier_scorer import (
    calculate_quality_score, calculate_delivery_score, calculate_responsiveness_score,
    calculate_composite_score, classify_supplier, calculate_ppm, calculate_otd,
    trend_analysis, generate_supplier_scorecard, compare_suppliers,
    DEFAULT_WEIGHTS, CLASSIFICATION_THRESHOLDS,
)


class TestQualityScore:
    def test_zero_ppm(self):
        assert calculate_quality_score(0) == 100.0

    def test_50_ppm(self):
        score = calculate_quality_score(50)
        assert 94 <= score <= 96

    def test_200_ppm(self):
        score = calculate_quality_score(200)
        assert 84 <= score <= 86

    def test_500_ppm(self):
        score = calculate_quality_score(500)
        assert 74 <= score <= 76

    def test_1000_ppm(self):
        score = calculate_quality_score(1000)
        assert 58 <= score <= 62

    def test_10000_ppm(self):
        score = calculate_quality_score(10000)
        assert score <= 15

    def test_very_high_ppm(self):
        score = calculate_quality_score(50000)
        assert score >= 0


class TestDeliveryScore:
    def test_perfect_delivery(self):
        assert calculate_delivery_score(100) == 100.0

    def test_98_pct(self):
        score = calculate_delivery_score(98)
        assert score >= 89

    def test_95_pct(self):
        score = calculate_delivery_score(95)
        assert 79 <= score <= 81

    def test_90_pct(self):
        score = calculate_delivery_score(90)
        assert 58 <= score <= 62

    def test_below_80(self):
        score = calculate_delivery_score(70)
        assert score < 20


class TestResponsivenessScore:
    def test_zero_days(self):
        assert calculate_responsiveness_score(0) == 100.0

    def test_5_days(self):
        score = calculate_responsiveness_score(5)
        assert score >= 89

    def test_15_days(self):
        score = calculate_responsiveness_score(15)
        assert 58 <= score <= 62

    def test_60_plus_days(self):
        score = calculate_responsiveness_score(90)
        assert score < 20


class TestCompositeScore:
    def test_perfect_scores(self):
        result = calculate_composite_score(0, 100, 0, 100)
        assert result["composite_score"] == 100.0
        assert result["classification"] == "preferred"

    def test_terrible_scores(self):
        result = calculate_composite_score(50000, 50, 90, 20)
        assert result["composite_score"] < 50
        assert result["classification"] in ("conditional", "disqualified")

    def test_custom_weights(self):
        weights = {"quality": 0.6, "delivery": 0.2, "responsiveness": 0.1, "audit": 0.1}
        result = calculate_composite_score(500, 95, 10, 80, weights)
        assert "composite_score" in result

    def test_component_scores_present(self):
        result = calculate_composite_score(200, 97, 8, 90)
        assert "quality" in result["component_scores"]
        assert "delivery" in result["component_scores"]
        assert "responsiveness" in result["component_scores"]
        assert "audit" in result["component_scores"]


class TestClassification:
    def test_preferred(self):
        assert classify_supplier(95) == "preferred"

    def test_approved(self):
        assert classify_supplier(80) == "approved"

    def test_conditional(self):
        assert classify_supplier(55) == "conditional"

    def test_disqualified(self):
        assert classify_supplier(30) == "disqualified"

    @pytest.mark.parametrize("score,expected", [
        (90, "preferred"), (89.9, "approved"), (70, "approved"),
        (69.9, "conditional"), (50, "conditional"), (49.9, "disqualified"),
    ])
    def test_boundary_values(self, score, expected):
        assert classify_supplier(score) == expected


class TestPPMandOTD:
    def test_ppm_calculation(self):
        assert calculate_ppm(5, 10000) == 500.0

    def test_ppm_zero_delivered(self):
        assert calculate_ppm(0, 0) == 0.0

    def test_otd_calculation(self):
        assert calculate_otd(95, 100) == 95.0

    def test_otd_zero_orders(self):
        assert calculate_otd(0, 0) == 100.0


class TestTrendAnalysis:
    def test_improving_trend(self):
        history = [
            {"period": "2024-01", "composite_score": 70},
            {"period": "2024-02", "composite_score": 75},
            {"period": "2024-03", "composite_score": 80},
            {"period": "2024-04", "composite_score": 85},
        ]
        result = trend_analysis(history, "composite_score")
        assert result["direction"] == "improving"

    def test_degrading_trend(self):
        history = [
            {"period": "2024-01", "composite_score": 90},
            {"period": "2024-02", "composite_score": 85},
            {"period": "2024-03", "composite_score": 75},
        ]
        result = trend_analysis(history, "composite_score")
        assert result["direction"] == "degrading"

    def test_insufficient_data(self):
        result = trend_analysis([{"period": "2024-01", "composite_score": 80}], "composite_score")
        assert result["trend"] == "insufficient_data"

    def test_ppm_trend_inverted(self):
        # For PPM, increasing values = degrading
        history = [
            {"period": "2024-01", "quality_ppm": 100},
            {"period": "2024-02", "quality_ppm": 200},
            {"period": "2024-03", "quality_ppm": 300},
        ]
        result = trend_analysis(history, "quality_ppm")
        assert result["direction"] == "degrading"


class TestSupplierScorecard:
    def test_generate_scorecard(self):
        sc = generate_supplier_scorecard("S001", "Acme Corp", 200, 97, 8, 90)
        assert sc.supplier_id == "S001"
        assert sc.classification in ("preferred", "approved", "conditional", "disqualified")
        assert len(sc.improvement_actions) > 0

    def test_scorecard_with_history(self):
        history = [
            {"period": "2024-01", "composite_score": 75, "quality_ppm": 300, "on_time_delivery": 95},
            {"period": "2024-02", "composite_score": 80, "quality_ppm": 200, "on_time_delivery": 97},
        ]
        sc = generate_supplier_scorecard("S001", "Acme Corp", 200, 97, 8, 90, historical_data=history)
        assert "composite_score" in sc.trends


class TestCompareSuppliers:
    def test_compare_multiple(self):
        s1 = generate_supplier_scorecard("S1", "Alpha", 100, 99, 5, 95)
        s2 = generate_supplier_scorecard("S2", "Beta", 500, 92, 15, 80)
        s3 = generate_supplier_scorecard("S3", "Gamma", 300, 96, 10, 85)
        result = compare_suppliers([s1, s2, s3])
        assert result["rankings"][0]["supplier_name"] == "Alpha"
        assert result["total_suppliers"] == 3

    def test_compare_empty(self):
        result = compare_suppliers([])
        assert result["best_overall"] is None
