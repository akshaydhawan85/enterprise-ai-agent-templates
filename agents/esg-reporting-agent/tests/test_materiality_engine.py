"""Tests for the double materiality assessment engine (20+ tests)."""

import pytest
from app.services.materiality_engine import (
    MaterialityEngine, ImpactAssessment, FinancialAssessment,
    MaterialityResult, DEFAULT_TOPICS, STAKEHOLDER_GROUPS,
)


class TestImpactAssessment:
    def test_high_severity_high_likelihood(self, materiality_engine):
        result = materiality_engine.assess_impact(9, 9, 9, 10)
        assert result.score > 7

    def test_low_severity(self, materiality_engine):
        result = materiality_engine.assess_impact(2, 2, 2, 10)
        assert result.score < 3

    def test_low_likelihood_reduces_score(self, materiality_engine):
        high_like = materiality_engine.assess_impact(8, 8, 8, 10)
        low_like = materiality_engine.assess_impact(8, 8, 8, 2)
        assert high_like.score > low_like.score

    def test_values_clamped(self, materiality_engine):
        result = materiality_engine.assess_impact(15, -5, 12, 20)
        assert result.scale == 10
        assert result.scope == 0
        assert result.irremediability == 10
        assert result.likelihood == 10

    def test_score_formula(self):
        ia = ImpactAssessment(scale=8, scope=8, irremediability=8, likelihood=10)
        severity = (8 * 0.35) + (8 * 0.40) + (8 * 0.25)
        expected = severity * (10 / 10)
        assert abs(ia.score - expected) < 0.01


class TestFinancialAssessment:
    def test_high_risk(self, materiality_engine):
        result = materiality_engine.assess_financial(9, 9, 0, 0)
        assert result.score > 6

    def test_opportunity_dominates(self, materiality_engine):
        result = materiality_engine.assess_financial(2, 2, 9, 9)
        assert result.score > 5

    def test_time_horizon_discount(self, materiality_engine):
        short = materiality_engine.assess_financial(8, 8, time_horizon="short_term")
        long = materiality_engine.assess_financial(8, 8, time_horizon="long_term")
        assert short.score > long.score

    def test_values_clamped(self, materiality_engine):
        result = materiality_engine.assess_financial(15, -3, 20, -5)
        assert result.risk_probability == 10
        assert result.risk_magnitude == 0


class TestStakeholderImpact:
    def test_weighted_average(self, materiality_engine):
        ratings = {"employees": 8, "investors": 9, "customers": 7}
        score = materiality_engine.calculate_stakeholder_impact(ratings)
        assert 7 < score < 9

    def test_empty_ratings(self, materiality_engine):
        assert materiality_engine.calculate_stakeholder_impact({}) == 0.0

    def test_all_groups(self, materiality_engine):
        ratings = {g: 5.0 for g in STAKEHOLDER_GROUPS}
        score = materiality_engine.calculate_stakeholder_impact(ratings)
        assert abs(score - 5.0) < 0.1


class TestMaterialityDetermination:
    def test_material_on_impact(self, materiality_engine):
        assert materiality_engine.is_material(7.0, 3.0) is True

    def test_material_on_financial(self, materiality_engine):
        assert materiality_engine.is_material(3.0, 7.0) is True

    def test_material_on_both(self, materiality_engine):
        assert materiality_engine.is_material(7.0, 7.0) is True

    def test_not_material(self, materiality_engine):
        assert materiality_engine.is_material(3.0, 3.0) is False

    def test_boundary_at_threshold(self, materiality_engine):
        assert materiality_engine.is_material(5.0, 4.0) is True

    def test_custom_threshold(self):
        engine = MaterialityEngine(threshold=7.0)
        assert engine.is_material(6.0, 6.0) is False
        assert engine.is_material(7.0, 3.0) is True


class TestQuadrants:
    def test_high_impact_high_financial(self, materiality_engine):
        assert materiality_engine.determine_quadrant(8, 8) == "high_impact_high_financial"

    def test_high_impact_low_financial(self, materiality_engine):
        assert materiality_engine.determine_quadrant(8, 3) == "high_impact_low_financial"

    def test_low_impact_high_financial(self, materiality_engine):
        assert materiality_engine.determine_quadrant(3, 8) == "low_impact_high_financial"

    def test_low_impact_low_financial(self, materiality_engine):
        assert materiality_engine.determine_quadrant(3, 3) == "low_impact_low_financial"


class TestFullAssessment:
    def test_run_assessment(self, materiality_engine, sample_materiality_topics):
        result = materiality_engine.run_assessment(sample_materiality_topics)
        assert result.total_topics == 5
        assert len(result.material_topics) + len(result.non_material_topics) == 5
        assert result.threshold == 5.0

    def test_material_topics_ranked(self, materiality_engine, sample_materiality_topics):
        result = materiality_engine.run_assessment(sample_materiality_topics)
        for i in range(len(result.material_topics) - 1):
            assert result.material_topics[i].priority_rank < result.material_topics[i + 1].priority_rank

    def test_custom_threshold(self, materiality_engine, sample_materiality_topics):
        result = materiality_engine.run_assessment(sample_materiality_topics, threshold=3.0)
        assert len(result.material_topics) >= len(
            MaterialityEngine(threshold=8.0).run_assessment(sample_materiality_topics).material_topics
        )

    def test_matrix_data(self, materiality_engine, sample_materiality_topics):
        result = materiality_engine.run_assessment(sample_materiality_topics)
        all_topics = result.material_topics + result.non_material_topics
        matrix = materiality_engine.generate_matrix_data(all_topics)
        assert len(matrix) == 5
        assert all("x" in d and "y" in d for d in matrix)

    def test_year_comparison(self, materiality_engine):
        current = [MaterialityResult("Climate", "env", 8, 8, 8, True, "high_impact_high_financial")]
        previous = [MaterialityResult("Climate", "env", 6, 6, 6, True, "high_impact_high_financial")]
        changes = materiality_engine.compare_years(current, previous)
        assert len(changes) == 1
        assert changes[0]["impact_change"] == 2.0


class TestIndustryDefaults:
    def test_technology_defaults(self, materiality_engine):
        topics = materiality_engine.get_industry_defaults("technology")
        assert len(topics) == len(DEFAULT_TOPICS)
        climate = next(t for t in topics if t["topic_name"] == "Climate change")
        assert climate["impact_score"] == 6

    def test_manufacturing_defaults(self, materiality_engine):
        topics = materiality_engine.get_industry_defaults("manufacturing")
        climate = next(t for t in topics if t["topic_name"] == "Climate change")
        assert climate["impact_score"] == 9

    def test_unknown_industry_uses_fallback(self, materiality_engine):
        topics = materiality_engine.get_industry_defaults("space_exploration")
        assert len(topics) == len(DEFAULT_TOPICS)
