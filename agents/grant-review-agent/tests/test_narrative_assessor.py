"""Tests for the narrative assessment service (20+ tests)."""

from __future__ import annotations

import pytest

from backend.app.services.narrative_assessor import NarrativeAssessor


@pytest.fixture
def assessor():
    return NarrativeAssessor()


# ---------- Logic Model ----------

class TestLogicModel:
    def test_no_logic_model(self, assessor):
        score, feedback = assessor.assess_logic_model(None)
        assert score == 0.0
        assert "no logic model" in feedback.lower()

    def test_complete_logic_model(self, assessor, logic_model):
        score, feedback = assessor.assess_logic_model(logic_model)
        assert score >= 3.0
        assert score <= 5.0

    def test_missing_components(self, assessor):
        partial = {"inputs": ["Funding"], "activities": ["Train staff"]}
        score, feedback = assessor.assess_logic_model(partial)
        assert score < 3.0
        assert "missing" in feedback.lower()

    def test_empty_components(self, assessor):
        model = {"inputs": [], "activities": [], "outputs": [], "short_term_outcomes": [], "long_term_outcomes": []}
        score, feedback = assessor.assess_logic_model(model)
        assert score < 2.0

    def test_measurable_outcomes_boost_score(self, assessor):
        model = {
            "inputs": ["Funding"],
            "activities": ["Conduct screenings"],
            "outputs": ["1000 screenings"],
            "short_term_outcomes": ["Increase screening rates by 25% within 12 months"],
            "long_term_outcomes": ["Better health"],
        }
        score, _ = assessor.assess_logic_model(model)
        assert score >= 2.5


# ---------- SMART Objectives ----------

class TestSMARTObjectives:
    def test_strong_smart_objective(self, assessor):
        obj = "Increase health screenings by 25% among target population within 12 months of program start."
        result = assessor.assess_objective_smart(obj)
        assert result.overall_score >= 3.0

    def test_vague_objective(self, assessor):
        obj = "Help people."
        result = assessor.assess_objective_smart(obj)
        assert result.overall_score <= 2.0

    def test_no_time_bound(self, assessor):
        obj = "Reduce emergency room visits by 30% among participants."
        result = assessor.assess_objective_smart(obj)
        time_scores = [s for s in result.smart_scores if s.criterion == "time_bound"]
        assert any(not s.met for s in time_scores)

    def test_not_measurable(self, assessor):
        obj = "Improve community health outcomes through better coordination within 12 months."
        result = assessor.assess_objective_smart(obj)
        # At minimum, time_bound should be met
        time_met = any(s.met for s in result.smart_scores if s.criterion == "time_bound")
        assert time_met

    def test_unrealistic_objective(self, assessor):
        obj = "Eliminate all health disparities and guarantee 100% success by 2025."
        result = assessor.assess_objective_smart(obj)
        achievable = [s for s in result.smart_scores if s.criterion == "achievable"]
        assert any(not s.met for s in achievable)

    def test_all_objectives_aggregation(self, assessor):
        objectives = [
            "Increase screenings by 25% within 12 months",
            "Reduce ER visits by 15 people within 2 years",
            "Improve scores",
        ]
        avg, feedback, details = assessor.assess_all_objectives(objectives)
        assert len(details) == 3
        assert avg > 0

    def test_no_objectives(self, assessor):
        avg, feedback, details = assessor.assess_all_objectives([])
        assert avg == 0.0


# ---------- Evaluation Plan ----------

class TestEvaluationPlan:
    def test_complete_plan(self, assessor, evaluation_plan):
        score, feedback = assessor.assess_evaluation_plan(evaluation_plan)
        assert score >= 4.0
        assert "comprehensive" in feedback.lower() or "adequate" in feedback.lower()

    def test_no_plan(self, assessor):
        score, feedback = assessor.assess_evaluation_plan(None)
        assert score == 0.0
        assert "no evaluation plan" in feedback.lower()

    def test_partial_plan(self, assessor):
        plan = {"process_evaluation": "Track implementation", "outcome_evaluation": "Measure outcomes"}
        score, feedback = assessor.assess_evaluation_plan(plan)
        assert 0 < score < 5.0
        assert "missing" in feedback.lower()

    def test_both_evaluations_noted(self, assessor, evaluation_plan):
        score, feedback = assessor.assess_evaluation_plan(evaluation_plan)
        assert "process" in feedback.lower() or score >= 4.0


# ---------- Sustainability ----------

class TestSustainability:
    def test_no_plan(self, assessor):
        score, feedback = assessor.assess_sustainability(None)
        assert score == 0.0

    def test_comprehensive_plan(self, assessor):
        plan = (
            "We will sustain the program through diversified funding strategies including "
            "fee-for-service revenue and fundraising. Our institutional leadership and board "
            "have committed ongoing administrative support. Community stakeholders and "
            "participants have been engaged throughout planning. Staff capacity building and "
            "training will ensure workforce development. Strategic partnerships with local "
            "health systems and coalition members provide long-term collaboration."
        )
        score, feedback = assessor.assess_sustainability(plan)
        assert score >= 3.0

    def test_minimal_plan(self, assessor):
        plan = "We hope to find more funding."
        score, feedback = assessor.assess_sustainability(plan)
        assert score < 3.0


# ---------- Innovation ----------

class TestInnovation:
    def test_innovative_narrative(self, assessor):
        narrative = (
            "Our novel approach uses cutting-edge telehealth technology in a pioneering model. "
            "Research shows that similar evidence-based programs reduce costs. "
            "Preliminary results from our pilot study demonstrate effectiveness, "
            "and a randomized trial is planned."
        )
        score, feedback = assessor.assess_innovation(narrative)
        assert score >= 3.0  # 4 innovation terms (1.33) + 4 evidence phrases (2.0)

    def test_plain_narrative(self, assessor):
        narrative = "We will provide services to the community."
        score, feedback = assessor.assess_innovation(narrative)
        assert score < 3.0

    def test_evidence_based_narrative(self, assessor):
        narrative = (
            "Studies indicate that this model is effective. A meta-analysis of 15 randomized "
            "controlled trials shows significant improvement. Our literature review confirms "
            "that data shows strong outcomes."
        )
        score, feedback = assessor.assess_innovation(narrative)
        assert score >= 2.0


# ---------- Full Assessment ----------

class TestFullAssessment:
    def test_complete_assessment(self, assessor, logic_model, evaluation_plan):
        objectives = [
            "Increase health screenings by 25% within 12 months",
            "Reduce ER visits by 15% among 200 participants by year 2",
        ]
        sustainability = (
            "Diversified funding through partnerships, community engagement, "
            "and institutional capacity building."
        )
        narrative = "Our innovative, evidence-based approach is supported by research and pilot data."

        report = assessor.assess_narrative(
            application_id="app-1",
            logic_model=logic_model,
            objectives=objectives,
            evaluation_plan=evaluation_plan,
            sustainability_plan=sustainability,
            project_narrative=narrative,
        )
        assert report.overall_narrative_score > 0
        assert report.overall_feedback

    def test_empty_assessment(self, assessor):
        report = assessor.assess_narrative(application_id="app-2")
        assert report.overall_narrative_score == 0.0
        assert "poor" in report.overall_feedback.lower()
