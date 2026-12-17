"""Tests for WHO-UMC and Naranjo causality assessment."""

import pytest
from app.services.causality_assessor import (
    calculate_naranjo_score,
    assess_who_umc,
    assess_causality_combined,
    auto_assess_from_case_data,
    NARANJO_QUESTIONS,
)


class TestNaranjoScore:
    def test_definite_score(self):
        answers = {
            "previous_reports": 1, "ae_after_drug": 2, "improved_on_withdrawal": 1,
            "reappeared_on_rechallenge": 2, "alternative_causes": 2,
            "placebo_reaction": 1, "toxic_concentration": 1,
            "dose_response": 1, "previous_similar_reaction": 1, "objective_evidence": 1,
        }
        result = calculate_naranjo_score(answers)
        assert result["naranjo_score"] >= 9
        assert result["naranjo_category"] == "definite"

    def test_probable_score(self):
        answers = {
            "previous_reports": 1, "ae_after_drug": 2, "improved_on_withdrawal": 1,
            "reappeared_on_rechallenge": 0, "alternative_causes": 2,
            "placebo_reaction": 0, "toxic_concentration": 0,
            "dose_response": 0, "previous_similar_reaction": 0, "objective_evidence": 1,
        }
        result = calculate_naranjo_score(answers)
        assert 5 <= result["naranjo_score"] <= 8
        assert result["naranjo_category"] == "probable"

    def test_possible_score(self):
        answers = {
            "previous_reports": 0, "ae_after_drug": 2, "improved_on_withdrawal": 0,
            "reappeared_on_rechallenge": 0, "alternative_causes": -1,
            "placebo_reaction": 0, "toxic_concentration": 0,
            "dose_response": 0, "previous_similar_reaction": 0, "objective_evidence": 0,
        }
        result = calculate_naranjo_score(answers)
        assert 1 <= result["naranjo_score"] <= 4
        assert result["naranjo_category"] == "possible"

    def test_doubtful_score(self):
        answers = {
            "previous_reports": 0, "ae_after_drug": -1, "improved_on_withdrawal": 0,
            "reappeared_on_rechallenge": -1, "alternative_causes": -1,
            "placebo_reaction": 0, "toxic_concentration": 0,
            "dose_response": 0, "previous_similar_reaction": 0, "objective_evidence": 0,
        }
        result = calculate_naranjo_score(answers)
        assert result["naranjo_score"] <= 0
        assert result["naranjo_category"] == "doubtful"

    def test_max_possible_score(self):
        result = calculate_naranjo_score({})
        assert result["max_possible_score"] == 13

    def test_all_unknown(self):
        answers = {q["id"]: 0 for q in NARANJO_QUESTIONS}
        result = calculate_naranjo_score(answers)
        assert result["naranjo_score"] == 0
        assert result["naranjo_category"] == "doubtful"

    def test_breakdown_present(self):
        result = calculate_naranjo_score({"ae_after_drug": 2})
        assert "breakdown" in result
        assert len(result["breakdown"]) == 10

    def test_rechallenge_boost(self):
        base = {"ae_after_drug": 2, "improved_on_withdrawal": 1}
        result_no_rech = calculate_naranjo_score(base)
        base_rech = {**base, "reappeared_on_rechallenge": 2}
        result_rech = calculate_naranjo_score(base_rech)
        assert result_rech["naranjo_score"] > result_no_rech["naranjo_score"]

    def test_alternative_causes_negative(self):
        answers = {"alternative_causes": -1}
        result = calculate_naranjo_score(answers)
        assert result["naranjo_score"] == -1

    def test_none_answers_treated_as_zero(self):
        answers = {"ae_after_drug": None, "previous_reports": None}
        result = calculate_naranjo_score(answers)
        assert result["naranjo_score"] == 0


class TestWHOUMC:
    def test_certain_category(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=True, alternative_causes_excluded=True,
            known_pharmacology=True,
        )
        assert result["who_umc_category"] == "certain"
        assert result["confidence"] >= 0.9

    def test_probable_category(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=None, alternative_causes_excluded=True,
            known_pharmacology=True,
        )
        assert result["who_umc_category"] == "probable_likely"

    def test_possible_category(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=None,
            rechallenge_positive=None, alternative_causes_excluded=False,
            known_pharmacology=False,
        )
        assert result["who_umc_category"] == "possible"

    def test_unlikely_category(self):
        result = assess_who_umc(
            temporal_relationship=False, dechallenge_positive=None,
            rechallenge_positive=None, alternative_causes_excluded=False,
            known_pharmacology=False,
        )
        assert result["who_umc_category"] == "unlikely"

    def test_unassessable(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=None,
            rechallenge_positive=None, alternative_causes_excluded=False,
            known_pharmacology=False, sufficient_information=False,
        )
        assert result["who_umc_category"] == "unassessable"

    def test_probable_with_known_pharmacology(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=None, alternative_causes_excluded=False,
            known_pharmacology=True,
        )
        assert result["who_umc_category"] == "probable_likely"

    def test_criteria_evaluation_present(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=True, alternative_causes_excluded=True,
            known_pharmacology=True,
        )
        assert "criteria_evaluated" in result

    def test_rationale_not_empty(self):
        result = assess_who_umc(
            temporal_relationship=True, dechallenge_positive=None,
            rechallenge_positive=None, alternative_causes_excluded=False,
            known_pharmacology=False,
        )
        assert len(result["rationale"]) > 0


class TestCombinedAssessment:
    def test_both_agree_certain(self):
        naranjo = {
            "previous_reports": 1, "ae_after_drug": 2, "improved_on_withdrawal": 1,
            "reappeared_on_rechallenge": 2, "alternative_causes": 2,
            "placebo_reaction": 1, "toxic_concentration": 0,
            "dose_response": 1, "previous_similar_reaction": 0, "objective_evidence": 1,
        }
        result = assess_causality_combined(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=True, alternative_causes_excluded=True,
            known_pharmacology=True, sufficient_information=True,
            naranjo_answers=naranjo,
        )
        assert result["combined_assessment"] in ("certain/definite", "probable")
        assert result["methods_agree"] is True

    def test_methods_disagree(self):
        naranjo = {
            "previous_reports": 0, "ae_after_drug": -1, "improved_on_withdrawal": 0,
            "reappeared_on_rechallenge": 0, "alternative_causes": -1,
        }
        result = assess_causality_combined(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=None, alternative_causes_excluded=True,
            known_pharmacology=True, sufficient_information=True,
            naranjo_answers=naranjo,
        )
        assert result["combined_confidence"] < 0.9

    def test_recommendation_present(self):
        result = assess_causality_combined(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=None, alternative_causes_excluded=True,
            known_pharmacology=True, sufficient_information=True,
            naranjo_answers={"ae_after_drug": 2, "improved_on_withdrawal": 1, "alternative_causes": 2},
        )
        assert "recommendation" in result
        assert len(result["recommendation"]) > 0

    def test_confidence_bounded(self):
        result = assess_causality_combined(
            temporal_relationship=True, dechallenge_positive=True,
            rechallenge_positive=True, alternative_causes_excluded=True,
            known_pharmacology=True, sufficient_information=True,
            naranjo_answers={"ae_after_drug": 2, "improved_on_withdrawal": 1, "reappeared_on_rechallenge": 2, "alternative_causes": 2},
        )
        assert 0.0 <= result["combined_confidence"] <= 1.0


class TestAutoAssess:
    def test_ssri_hyponatremia_auto(self, ssri_hyponatremia_case):
        drug = ssri_hyponatremia_case["drugs"][0]
        event = ssri_hyponatremia_case["events"][0]
        result = auto_assess_from_case_data(drug, event, ssri_hyponatremia_case["narrative"])
        assert result["combined_assessment"] in ("probable", "possible", "certain/definite")

    def test_auto_with_positive_dechallenge(self):
        drug = {"dechallenge_result": "positive", "rechallenge_result": None, "start_date": "2024-01-01"}
        event = {"onset_date": "2024-01-10", "is_expected": True}
        result = auto_assess_from_case_data(drug, event)
        who_cat = result["who_umc"]["who_umc_category"]
        assert who_cat in ("probable_likely", "certain", "possible")

    def test_auto_with_no_temporal(self):
        drug = {"start_date": "2024-01-15"}
        event = {"onset_date": "2024-01-01"}  # Event before drug
        result = auto_assess_from_case_data(drug, event)
        naranjo_ae = None
        for b in result["naranjo"]["breakdown"]:
            if b["question_id"] == "ae_after_drug":
                naranjo_ae = b["answer_value"]
        assert naranjo_ae == -1

    def test_dose_response_from_narrative(self):
        drug = {"start_date": "2024-01-01"}
        event = {"onset_date": "2024-01-10"}
        result = auto_assess_from_case_data(drug, event, "The reaction was dose-dependent.")
        naranjo_dose = None
        for b in result["naranjo"]["breakdown"]:
            if b["question_id"] == "dose_response":
                naranjo_dose = b["answer_value"]
        assert naranjo_dose == 1
