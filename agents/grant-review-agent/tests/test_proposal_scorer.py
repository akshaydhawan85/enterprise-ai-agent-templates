"""Tests for the proposal scoring service (25+ tests)."""

from __future__ import annotations

import pytest

from backend.app.services.proposal_scorer import ProposalScorer, CriterionScore, ProposalScore


@pytest.fixture
def scorer():
    return ProposalScorer()


@pytest.fixture
def all_fives():
    return {
        "merit_significance": 5,
        "approach_methodology": 5,
        "organizational_capacity": 5,
        "budget_justification": 5,
        "evaluation_plan": 5,
    }


@pytest.fixture
def all_ones():
    return {
        "merit_significance": 1,
        "approach_methodology": 1,
        "organizational_capacity": 1,
        "budget_justification": 1,
        "evaluation_plan": 1,
    }


@pytest.fixture
def mixed_scores():
    return {
        "merit_significance": 4,
        "approach_methodology": 3,
        "organizational_capacity": 5,
        "budget_justification": 3,
        "evaluation_plan": 4,
    }


# ---------- Single Criterion Scoring ----------

class TestCriterionScoring:
    def test_score_5_is_excellent(self, scorer):
        cs = scorer.score_criterion("merit_significance", 5)
        assert cs.rubric_label == "Excellent"

    def test_score_4_is_very_good(self, scorer):
        cs = scorer.score_criterion("approach_methodology", 4)
        assert cs.rubric_label == "Very Good"

    def test_score_3_is_good(self, scorer):
        cs = scorer.score_criterion("organizational_capacity", 3)
        assert cs.rubric_label == "Good"

    def test_score_2_is_fair(self, scorer):
        cs = scorer.score_criterion("budget_justification", 2)
        assert cs.rubric_label == "Fair"

    def test_score_1_is_poor(self, scorer):
        cs = scorer.score_criterion("evaluation_plan", 1)
        assert cs.rubric_label == "Poor"

    def test_invalid_score_raises(self, scorer):
        with pytest.raises(ValueError):
            scorer.score_criterion("merit_significance", 6)

    def test_zero_score_raises(self, scorer):
        with pytest.raises(ValueError):
            scorer.score_criterion("merit_significance", 0)

    def test_unknown_criterion_raises(self, scorer):
        with pytest.raises(ValueError):
            scorer.score_criterion("nonexistent", 3)

    def test_weighted_score_calculation(self, scorer):
        cs = scorer.score_criterion("merit_significance", 5)
        assert cs.weighted_score == 5 * 0.25 * 20  # 25.0

    def test_comments_preserved(self, scorer):
        cs = scorer.score_criterion("merit_significance", 4, "Strong problem statement")
        assert cs.comments == "Strong problem statement"

    def test_descriptor_populated(self, scorer):
        cs = scorer.score_criterion("merit_significance", 5)
        assert "transformative" in cs.descriptor.lower()


# ---------- Composite Score ----------

class TestCompositeScore:
    def test_all_fives_gives_100(self, scorer, all_fives):
        result = scorer.score_proposal("app1", "rev1", all_fives)
        assert result.composite_score == 100.0

    def test_all_ones_gives_20(self, scorer, all_ones):
        result = scorer.score_proposal("app1", "rev1", all_ones)
        assert result.composite_score == 20.0

    def test_mixed_scores_intermediate(self, scorer, mixed_scores):
        result = scorer.score_proposal("app1", "rev1", mixed_scores)
        assert 60 < result.composite_score < 80

    def test_missing_criterion_raises(self, scorer):
        with pytest.raises(ValueError):
            scorer.score_proposal("app1", "rev1", {"merit_significance": 5})


# ---------- Recommendations ----------

class TestRecommendations:
    def test_high_score_fund(self, scorer, all_fives):
        result = scorer.score_proposal("app1", "rev1", all_fives)
        assert result.recommendation == "fund"

    def test_low_score_do_not_fund(self, scorer, all_ones):
        result = scorer.score_proposal("app1", "rev1", all_ones)
        assert result.recommendation == "do_not_fund"

    def test_mid_score_conditional(self, scorer, mixed_scores):
        result = scorer.score_proposal("app1", "rev1", mixed_scores)
        assert result.recommendation in ("fund", "conditional")

    def test_threshold_80_funds(self, scorer):
        assert scorer.determine_recommendation(80) == "fund"

    def test_threshold_60_conditional(self, scorer):
        assert scorer.determine_recommendation(60) == "conditional"

    def test_threshold_59_do_not_fund(self, scorer):
        assert scorer.determine_recommendation(59) == "do_not_fund"


# ---------- Calibration ----------

class TestCalibration:
    def test_calibrated_reviewer(self, scorer):
        cal = scorer.calibrate_reviewer("rev1", [70, 75, 72, 68], 71.0, 5.0)
        assert cal.severity_label == "calibrated"

    def test_lenient_reviewer(self, scorer):
        cal = scorer.calibrate_reviewer("rev1", [85, 90, 88], 70.0, 5.0)
        assert cal.severity_label == "lenient"

    def test_strict_reviewer(self, scorer):
        cal = scorer.calibrate_reviewer("rev1", [50, 55, 52], 70.0, 5.0)
        assert cal.severity_label == "strict"

    def test_empty_scores(self, scorer):
        cal = scorer.calibrate_reviewer("rev1", [], 70.0, 5.0)
        assert cal.severity_label == "insufficient_data"

    def test_adjustment_for_lenient(self, scorer):
        cal = scorer.calibrate_reviewer("rev1", [85, 90, 88], 70.0, 5.0)
        assert cal.adjustment_factor < 0  # Negative adjustment


# ---------- Normalization ----------

class TestNormalization:
    def test_normalize_returns_correct_count(self, scorer):
        result = scorer.normalize_scores([60, 70, 80, 90])
        assert len(result) == 4

    def test_normalized_mean_near_50(self, scorer):
        result = scorer.normalize_scores([60, 70, 80, 90])
        import statistics
        assert abs(statistics.mean(result) - 50) < 1

    def test_single_score_unchanged(self, scorer):
        result = scorer.normalize_scores([75])
        assert result == [75]


# ---------- Consensus ----------

class TestConsensus:
    def test_strong_consensus(self, scorer, all_fives):
        ps1 = scorer.score_proposal("app1", "r1", all_fives)
        ps2 = scorer.score_proposal("app1", "r2", all_fives)
        consensus = scorer.consensus_score([ps1, ps2])
        assert consensus["consensus_level"] == "strong"

    def test_weak_consensus(self, scorer, all_fives, all_ones):
        ps1 = scorer.score_proposal("app1", "r1", all_fives)
        ps2 = scorer.score_proposal("app1", "r2", all_ones)
        consensus = scorer.consensus_score([ps1, ps2])
        assert consensus["consensus_level"] == "weak"

    def test_no_scores_returns_zero(self, scorer):
        consensus = scorer.consensus_score([])
        assert consensus["composite"] == 0

    def test_consensus_includes_recommendations(self, scorer, all_fives, mixed_scores):
        ps1 = scorer.score_proposal("app1", "r1", all_fives)
        ps2 = scorer.score_proposal("app1", "r2", mixed_scores)
        consensus = scorer.consensus_score([ps1, ps2])
        assert len(consensus["recommendations"]) == 2


# ---------- Custom Weights ----------

class TestCustomWeights:
    def test_invalid_weights_raises(self):
        with pytest.raises(ValueError):
            ProposalScorer(criteria_weights={"merit_significance": 0.5})

    def test_custom_equal_weights(self):
        weights = {k: 0.2 for k in [
            "merit_significance", "approach_methodology",
            "organizational_capacity", "budget_justification", "evaluation_plan"
        ]}
        scorer = ProposalScorer(criteria_weights=weights)
        cs = scorer.score_criterion("merit_significance", 5)
        assert cs.weight == 0.2


# ---------- Panel Statistics ----------

class TestPanelStatistics:
    def test_panel_stats(self, scorer):
        stats = scorer.get_panel_statistics({
            "r1": [80, 85, 75],
            "r2": [60, 65, 55],
            "r3": [70, 72, 68],
        })
        assert stats["reviewer_count"] == 3
        assert stats["total_scores"] == 9
        assert stats["panel_mean"] > 0
