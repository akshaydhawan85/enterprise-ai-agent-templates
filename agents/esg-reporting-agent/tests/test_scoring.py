"""Tests for composite ESG scoring (15+ tests)."""

import pytest
from app.tools.score_esg import (
    score_esg_handler, _score_metric, _calculate_pillar_score,
    _get_letter_grade, _estimate_peer_percentile,
    ENVIRONMENTAL_RUBRICS, SOCIAL_RUBRICS, GOVERNANCE_RUBRICS,
)


class TestMetricScoring:
    def test_best_value_scores_100(self):
        score = _score_metric(5.0, ENVIRONMENTAL_RUBRICS["emissions_intensity"])
        assert score == 100.0

    def test_worst_value_scores_0(self):
        score = _score_metric(200.0, ENVIRONMENTAL_RUBRICS["emissions_intensity"])
        assert score == 0.0

    def test_mid_value_lower_is_better(self):
        score = _score_metric(102.5, ENVIRONMENTAL_RUBRICS["emissions_intensity"])
        assert 40 < score < 60

    def test_renewable_energy_100_pct(self):
        score = _score_metric(100.0, ENVIRONMENTAL_RUBRICS["renewable_energy_pct"])
        assert score == 100.0

    def test_renewable_energy_0_pct(self):
        score = _score_metric(0.0, ENVIRONMENTAL_RUBRICS["renewable_energy_pct"])
        assert score == 0.0

    def test_turnover_low_is_good(self):
        low_turnover = _score_metric(5.0, SOCIAL_RUBRICS["employee_turnover_pct"])
        high_turnover = _score_metric(35.0, SOCIAL_RUBRICS["employee_turnover_pct"])
        assert low_turnover > high_turnover

    def test_board_independence(self):
        high = _score_metric(95.0, GOVERNANCE_RUBRICS["board_independence_pct"])
        low = _score_metric(45.0, GOVERNANCE_RUBRICS["board_independence_pct"])
        assert high > low

    def test_ethics_violations_zero_is_best(self):
        score = _score_metric(0.0, GOVERNANCE_RUBRICS["ethics_violations"])
        assert score == 100.0


class TestPillarScoring:
    def test_environmental_pillar(self, sample_esg_scores):
        score, components = _calculate_pillar_score(
            sample_esg_scores["environmental"], ENVIRONMENTAL_RUBRICS
        )
        assert 0 <= score <= 100
        assert len(components) > 0

    def test_social_pillar(self, sample_esg_scores):
        score, components = _calculate_pillar_score(
            sample_esg_scores["social"], SOCIAL_RUBRICS
        )
        assert 0 <= score <= 100

    def test_governance_pillar(self, sample_esg_scores):
        score, components = _calculate_pillar_score(
            sample_esg_scores["governance"], GOVERNANCE_RUBRICS
        )
        assert 0 <= score <= 100

    def test_empty_metrics_returns_zero(self):
        score, components = _calculate_pillar_score({}, ENVIRONMENTAL_RUBRICS)
        assert score == 0.0
        assert len(components) == 0

    def test_partial_metrics(self):
        score, components = _calculate_pillar_score(
            {"emissions_intensity": 50.0}, ENVIRONMENTAL_RUBRICS
        )
        assert score > 0
        assert len(components) == 1


class TestLetterGrades:
    def test_a_plus(self):
        assert _get_letter_grade(96) == "A+"

    def test_a(self):
        assert _get_letter_grade(92) == "A"

    def test_b(self):
        assert _get_letter_grade(77) == "B"

    def test_c(self):
        assert _get_letter_grade(62) == "C"

    def test_f(self):
        assert _get_letter_grade(30) == "F"

    def test_boundary(self):
        assert _get_letter_grade(90) == "A"
        assert _get_letter_grade(89) == "A-"


class TestPeerPercentile:
    def test_average_score_around_50(self):
        pct = _estimate_peer_percentile(50)
        assert 40 < pct < 60

    def test_high_score_high_percentile(self):
        pct = _estimate_peer_percentile(90)
        assert pct > 70

    def test_low_score_low_percentile(self):
        pct = _estimate_peer_percentile(20)
        assert pct < 30

    def test_industry_adjustment(self):
        tech_pct = _estimate_peer_percentile(60, "technology")
        energy_pct = _estimate_peer_percentile(60, "energy")
        assert tech_pct != energy_pct  # Different baselines


class TestFullScoring:
    @pytest.mark.asyncio
    async def test_full_scoring(self, sample_esg_scores):
        result = await score_esg_handler({
            "environmental": sample_esg_scores["environmental"],
            "social": sample_esg_scores["social"],
            "governance": sample_esg_scores["governance"],
            "industry": "technology",
        })
        assert 0 <= result["overall_score"] <= 100
        assert result["letter_grade"] in ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"]
        assert result["environmental_score"] >= 0
        assert result["social_score"] >= 0
        assert result["governance_score"] >= 0
        assert result["peer_percentile"] is not None

    @pytest.mark.asyncio
    async def test_custom_weights(self, sample_esg_scores):
        default = await score_esg_handler({
            "environmental": sample_esg_scores["environmental"],
            "social": sample_esg_scores["social"],
            "governance": sample_esg_scores["governance"],
        })
        custom = await score_esg_handler({
            "environmental": sample_esg_scores["environmental"],
            "social": sample_esg_scores["social"],
            "governance": sample_esg_scores["governance"],
            "weights": {"environmental": 0.60, "social": 0.20, "governance": 0.20},
        })
        assert default["overall_score"] != custom["overall_score"]

    @pytest.mark.asyncio
    async def test_component_scores_present(self, sample_esg_scores):
        result = await score_esg_handler({
            "environmental": sample_esg_scores["environmental"],
            "social": sample_esg_scores["social"],
            "governance": sample_esg_scores["governance"],
        })
        assert "environmental.emissions_intensity" in result["component_scores"]
        assert "social.employee_turnover_pct" in result["component_scores"]
        assert "governance.board_independence_pct" in result["component_scores"]
