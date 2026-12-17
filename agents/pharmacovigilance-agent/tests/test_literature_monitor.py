"""Tests for literature monitoring: PubMed query, relevance scoring, dedup."""

import pytest
from app.services.literature_monitor import (
    build_pubmed_query,
    classify_study_type,
    calculate_relevance_score,
    classify_relevance,
    screen_literature_results,
    deduplicate_results,
    aggregate_literature_evidence,
)


class TestBuildPubmedQuery:
    def test_query_contains_drug(self):
        query = build_pubmed_query("sertraline", "hyponatremia")
        assert "sertraline" in query.lower()

    def test_query_contains_event(self):
        query = build_pubmed_query("sertraline", "hyponatremia")
        assert "hyponatremia" in query.lower() or "hyponatraemia" in query.lower()

    def test_query_has_safety_filter(self):
        query = build_pubmed_query("atorvastatin", "rhabdomyolysis")
        assert "adverse" in query.lower() or "safety" in query.lower()

    def test_query_has_date_filter(self):
        query = build_pubmed_query("drug", "event")
        assert "[pdat]" in query

    def test_brand_name_variants(self):
        query = build_pubmed_query("sertraline", "hyponatremia")
        assert "Zoloft" in query


class TestClassifyStudyType:
    def test_meta_analysis(self):
        result = classify_study_type("A meta-analysis of adverse events", "pooled data from 20 studies")
        assert result == "meta_analysis"

    def test_rct(self):
        result = classify_study_type("Randomized controlled trial of drug X", "double-blind placebo-controlled")
        assert result == "rct"

    def test_case_report(self):
        result = classify_study_type("A case report of rhabdomyolysis", "We report a case of...")
        assert result == "case_report"

    def test_case_series(self):
        result = classify_study_type("Case series of hepatitis", "12 consecutive cases")
        assert result == "case_series"

    def test_cohort(self):
        result = classify_study_type("Prospective cohort study", "cohort study of 5000 patients")
        assert result == "cohort"

    def test_unknown_type(self):
        result = classify_study_type("Some paper", "general content")
        assert result == "unknown"

    def test_systematic_review(self):
        result = classify_study_type("Systematic review of safety data", "systematic literature review")
        assert result == "systematic_review"


class TestRelevanceScoring:
    def test_high_relevance(self):
        result = calculate_relevance_score(
            "Sertraline-induced hyponatremia in elderly",
            "Case series of SIADH and hyponatremia with sertraline. Adverse event.",
            "sertraline", "hyponatremia",
        )
        assert result["relevance_score"] > 0.5

    def test_low_relevance(self):
        result = calculate_relevance_score(
            "Advances in machine learning",
            "A review of neural network architectures.",
            "sertraline", "hyponatremia",
        )
        assert result["relevance_score"] < 0.3

    def test_drug_match_scoring(self):
        result = calculate_relevance_score(
            "Sertraline pharmacokinetics", "Study of sertraline metabolism",
            "sertraline", "hyponatremia",
        )
        assert result["component_scores"]["drug_match"] > 0.5

    def test_event_match_scoring(self):
        result = calculate_relevance_score(
            "Hyponatremia in the elderly", "Risk factors for hyponatremia",
            "sertraline", "hyponatremia",
        )
        assert result["component_scores"]["event_match"] > 0.5

    def test_evidence_grade(self):
        result = calculate_relevance_score(
            "Meta-analysis of SSRI safety", "meta-analysis pooled analysis",
            "sertraline", "hyponatremia",
        )
        assert result["evidence_grade"] == "A"


class TestClassifyRelevance:
    def test_relevant(self):
        assert classify_relevance(0.7) == "relevant"

    def test_possibly_relevant(self):
        assert classify_relevance(0.4) == "possibly_relevant"

    def test_not_relevant(self):
        assert classify_relevance(0.1) == "not_relevant"


class TestScreening:
    def test_screen_results(self):
        results = [
            {"title": "Sertraline and hyponatremia", "abstract": "adverse event case report"},
            {"title": "Unrelated paper", "abstract": "machine learning algorithms"},
        ]
        screened = screen_literature_results(results, "sertraline", "hyponatremia")
        assert len(screened) == 2
        assert screened[0]["relevance_score"] > screened[1]["relevance_score"]

    def test_screened_sorted_by_relevance(self):
        results = [
            {"title": "Low relevance", "abstract": "nothing related"},
            {"title": "Sertraline SIADH hyponatremia adverse event", "abstract": "case of hyponatremia with sertraline"},
        ]
        screened = screen_literature_results(results, "sertraline", "hyponatremia")
        assert screened[0]["relevance_score"] >= screened[1]["relevance_score"]


class TestDeduplication:
    def test_dedup_by_pmid(self):
        results = [
            {"pmid": "123", "title": "Paper A"},
            {"pmid": "123", "title": "Paper A duplicate"},
            {"pmid": "456", "title": "Paper B"},
        ]
        unique = deduplicate_results(results)
        assert len(unique) == 2

    def test_dedup_by_doi(self):
        results = [
            {"doi": "10.1000/test", "title": "Paper A"},
            {"doi": "10.1000/test", "title": "Paper A copy"},
        ]
        unique = deduplicate_results(results)
        assert len(unique) == 1

    def test_dedup_by_title_hash(self):
        results = [
            {"title": "Exact same title"},
            {"title": "Exact same title"},
        ]
        unique = deduplicate_results(results)
        assert len(unique) == 1


class TestAggregateEvidence:
    def test_aggregate_with_relevant(self):
        screened = [
            {"classification": "relevant", "study_type": "case_report", "relevance_score": 0.8},
            {"classification": "relevant", "study_type": "case_series", "relevance_score": 0.7},
            {"classification": "not_relevant", "study_type": "unknown", "relevance_score": 0.1},
        ]
        result = aggregate_literature_evidence(screened, "drug", "event")
        assert result["relevant_count"] == 2
        assert result["evidence_grade"] in ("C", "D")

    def test_aggregate_empty(self):
        result = aggregate_literature_evidence([], "drug", "event")
        assert result["relevant_count"] == 0
        assert "novel signal" in result["summary"].lower() or "no relevant" in result["summary"].lower()

    def test_signal_support_assessment(self):
        screened = [{"classification": "relevant", "study_type": "rct", "relevance_score": 0.9}]
        result = aggregate_literature_evidence(screened, "drug", "event")
        assert result["signal_support"] in ("minimal", "weak", "moderate")
