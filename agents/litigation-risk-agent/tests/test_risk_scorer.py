"""Tests for risk_scorer.py - 30 tests covering scoring, weighting, aggregation, calibration."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.risk_scorer import (
    validate_score, build_risk_categories, calculate_composite_score,
    determine_risk_level, calculate_confidence, generate_recommendations,
    score_case_risk, calibrate_score_for_case_type, compute_factor_sensitivity,
    RiskFactor, RiskCategory, CATEGORY_WEIGHTS, FACTOR_WEIGHTS,
)


class TestValidateScore:
    def test_valid_score_returns_float(self):
        assert validate_score(5.0) == 5.0

    def test_integer_score_returns_float(self):
        assert isinstance(validate_score(5), float)

    def test_min_boundary(self):
        assert validate_score(1.0) == 1.0

    def test_max_boundary(self):
        assert validate_score(10.0) == 10.0

    def test_below_min_raises(self):
        with pytest.raises(ValueError):
            validate_score(0.5)

    def test_above_max_raises(self):
        with pytest.raises(ValueError):
            validate_score(10.5)

    def test_non_numeric_raises(self):
        with pytest.raises(ValueError):
            validate_score("five")


class TestBuildRiskCategories:
    def test_returns_four_categories(self, sample_factors):
        cats = build_risk_categories(sample_factors)
        assert len(cats) == 4

    def test_category_names(self, sample_factors):
        cats = build_risk_categories(sample_factors)
        names = {c.name for c in cats}
        assert names == {"liability", "damages", "procedural", "strategic"}

    def test_each_category_has_four_factors(self, sample_factors):
        cats = build_risk_categories(sample_factors)
        for cat in cats:
            assert len(cat.factors) == 4

    def test_default_scores_used_for_missing_factors(self):
        cats = build_risk_categories({})
        for cat in cats:
            for f in cat.factors:
                assert f.score == 5.0

    def test_weights_sum_to_one(self):
        total = sum(CATEGORY_WEIGHTS.values())
        assert abs(total - 1.0) < 0.001

    def test_factor_weights_within_category_sum_to_one(self):
        for cat_name, factors in FACTOR_WEIGHTS.items():
            total = sum(factors.values())
            assert abs(total - 1.0) < 0.001, f"{cat_name} weights sum to {total}"


class TestCalculateCompositeScore:
    def test_all_fives_returns_midpoint(self):
        factors = {k: 5.0 for k in [
            "legal_theory_strength", "factual_support", "adverse_evidence", "comparative_fault",
            "damages_quantum", "damages_certainty", "punitive_risk", "fee_shifting",
            "jurisdiction_favorability", "judge_history", "litigation_stage", "class_certification_risk",
            "publicity_risk", "regulatory_exposure", "precedent_risk", "business_impact",
        ]}
        cats = build_risk_categories(factors)
        score = calculate_composite_score(cats)
        assert 44.0 <= score <= 45.0  # (5-1)/9*100 = 44.4

    def test_all_ones_returns_zero(self, low_risk_factors):
        factors = {k: 1.0 for k in low_risk_factors}
        cats = build_risk_categories(factors)
        score = calculate_composite_score(cats)
        assert score == 0.0

    def test_all_tens_returns_hundred(self, high_risk_factors):
        factors = {k: 10.0 for k in high_risk_factors}
        cats = build_risk_categories(factors)
        score = calculate_composite_score(cats)
        assert score == 100.0

    def test_score_within_bounds(self, sample_factors):
        cats = build_risk_categories(sample_factors)
        score = calculate_composite_score(cats)
        assert 0.0 <= score <= 100.0

    def test_empty_categories_returns_midpoint(self):
        score = calculate_composite_score([])
        assert score == 50.0


class TestDetermineRiskLevel:
    def test_low_risk(self):
        assert determine_risk_level(10) == "low"
        assert determine_risk_level(25) == "low"

    def test_moderate_risk(self):
        assert determine_risk_level(30) == "moderate"
        assert determine_risk_level(50) == "moderate"

    def test_high_risk(self):
        assert determine_risk_level(55) == "high"
        assert determine_risk_level(75) == "high"

    def test_critical_risk(self):
        assert determine_risk_level(80) == "critical"
        assert determine_risk_level(100) == "critical"

    def test_boundary_at_zero(self):
        assert determine_risk_level(0) == "low"


class TestCalculateConfidence:
    def test_uniform_scores_high_confidence(self):
        factors = {f"f{i}": 7.0 for i in range(16)}
        conf = calculate_confidence(factors)
        assert conf >= 0.7

    def test_spread_scores_lower_confidence(self):
        factors = {f"f{i}": float(i % 10 + 1) for i in range(16)}
        conf = calculate_confidence(factors)
        assert conf <= 0.8

    def test_empty_returns_half(self):
        conf = calculate_confidence({})
        assert conf == 0.5

    def test_confidence_bounded(self, sample_factors):
        conf = calculate_confidence(sample_factors)
        assert 0.0 <= conf <= 0.95


class TestGenerateRecommendations:
    def test_critical_risk_has_urgent(self, high_risk_factors):
        cats = build_risk_categories(high_risk_factors)
        recs = generate_recommendations(90, "critical", cats)
        assert any("URGENT" in r for r in recs)

    def test_low_risk_has_maintain(self, low_risk_factors):
        cats = build_risk_categories(low_risk_factors)
        recs = generate_recommendations(15, "low", cats)
        assert any("Maintain" in r or "favorable" in r.lower() for r in recs)

    def test_returns_list_of_strings(self, sample_factors):
        cats = build_risk_categories(sample_factors)
        recs = generate_recommendations(60, "high", cats)
        assert isinstance(recs, list)
        assert all(isinstance(r, str) for r in recs)
        assert len(recs) >= 2


class TestScoreCaseRisk:
    def test_returns_all_fields(self, sample_factors):
        result = score_case_risk(sample_factors)
        assert "overall_score" in result
        assert "risk_level" in result
        assert "confidence" in result
        assert "categories" in result
        assert "recommendations" in result

    def test_score_is_numeric(self, sample_factors):
        result = score_case_risk(sample_factors)
        assert isinstance(result["overall_score"], float)

    def test_categories_detail(self, sample_factors):
        result = score_case_risk(sample_factors)
        assert "liability" in result["categories"]
        assert "weighted_score" in result["categories"]["liability"]


class TestCalibrateScore:
    def test_antitrust_premium(self, sample_factors):
        base = score_case_risk(sample_factors)["overall_score"]
        calibrated = calibrate_score_for_case_type(base, "antitrust", sample_factors)
        assert calibrated >= base

    def test_contract_no_adjustment(self, sample_factors):
        base = score_case_risk(sample_factors)["overall_score"]
        calibrated = calibrate_score_for_case_type(base, "contract", sample_factors)
        assert calibrated == base

    def test_calibrated_stays_in_bounds(self, high_risk_factors):
        calibrated = calibrate_score_for_case_type(95.0, "antitrust", high_risk_factors)
        assert calibrated <= 100.0


class TestSensitivity:
    def test_returns_all_factors(self, sample_factors):
        result = compute_factor_sensitivity(sample_factors)
        assert len(result) == len(sample_factors)

    def test_sorted_by_swing(self, sample_factors):
        result = compute_factor_sensitivity(sample_factors)
        swings = [r["swing"] for r in result]
        assert swings == sorted(swings, reverse=True)

    def test_swing_is_positive(self, sample_factors):
        result = compute_factor_sensitivity(sample_factors)
        for r in result:
            assert r["swing"] >= 0
