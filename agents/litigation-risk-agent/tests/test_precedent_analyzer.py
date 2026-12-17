"""Tests for precedent_analyzer.py - 22 tests covering similarity, statistics, trends."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.precedent_analyzer import (
    calculate_similarity, search_precedents, compute_outcome_statistics,
    analyze_trends, find_distinguishing_factors,
    Precedent, PRECEDENT_DATABASE,
)


class TestCalculateSimilarity:
    def test_identical_claims_high_similarity(self):
        p = Precedent("Test", "", "", 2023, "NY", "employment", ["Title_VII"], "plaintiff_win", fact_tags=["harassment"])
        sim = calculate_similarity(["Title_VII"], ["harassment"], "employment", "NY", p)
        assert sim >= 0.5

    def test_no_overlap_low_similarity(self):
        p = Precedent("Test", "", "", 2023, "CA", "patent", ["design_patent"], "defendant_win", fact_tags=["semiconductor"])
        sim = calculate_similarity(["breach_of_contract"], ["software_failure"], "contract", "NY", p)
        assert sim < 0.3

    def test_same_jurisdiction_bonus(self):
        p = Precedent("Test", "", "", 2023, "NY", "employment", ["Title_VII"], "plaintiff_win", fact_tags=[])
        sim_match = calculate_similarity(["Title_VII"], [], "employment", "NY", p)
        sim_diff = calculate_similarity(["Title_VII"], [], "employment", "TX", p)
        assert sim_match > sim_diff

    def test_federal_precedent_broadly_applicable(self):
        p = Precedent("Test", "", "Supreme Court", 2023, "federal", "employment", ["Title_VII"], "plaintiff_win", fact_tags=[])
        sim = calculate_similarity(["Title_VII"], [], "employment", "CA", p)
        assert sim > 0.1  # Federal applies to CA

    def test_similarity_bounded_zero_one(self):
        p = PRECEDENT_DATABASE[0]
        sim = calculate_similarity(["random"], ["random"], "random", "XX", p)
        assert 0.0 <= sim <= 1.0


class TestSearchPrecedents:
    def test_returns_list(self):
        results = search_precedents("employment", ["Title_VII"])
        assert isinstance(results, list)

    def test_results_sorted_by_similarity(self):
        results = search_precedents("employment", ["Title_VII"])
        if len(results) >= 2:
            for i in range(len(results) - 1):
                assert results[i]["similarity_score"] >= results[i + 1]["similarity_score"]

    def test_max_results_respected(self):
        results = search_precedents("employment", ["Title_VII"], max_results=3)
        assert len(results) <= 3

    def test_min_similarity_filter(self):
        results = search_precedents("employment", ["Title_VII"], min_similarity=0.5)
        for r in results:
            assert r["similarity_score"] >= 0.5

    def test_patent_search_finds_patent_cases(self):
        results = search_precedents("patent", ["patent_infringement", "willful_infringement"])
        patent_names = {r["precedent_name"] for r in results}
        assert any("patent" in n.lower() or "Apple" in n or "Halo" in n or "Innovat" in n for n in patent_names)

    def test_result_has_required_fields(self):
        results = search_precedents("employment", ["Title_VII"])
        if results:
            r = results[0]
            assert "precedent_name" in r
            assert "similarity_score" in r
            assert "outcome" in r
            assert "matching_factors" in r

    def test_custom_database(self):
        custom = [Precedent("Custom Case", "123", "Test Court", 2024, "NY", "contract", ["breach"], "plaintiff_win")]
        results = search_precedents("contract", ["breach"], database=custom)
        assert len(results) == 1
        assert results[0]["precedent_name"] == "Custom Case"


class TestOutcomeStatistics:
    def test_returns_statistics(self):
        stats = compute_outcome_statistics("employment", ["Title_VII"])
        assert "total_cases" in stats
        assert "plaintiff_win_rate" in stats
        assert "average_damages_awarded" in stats

    def test_win_rates_sum_roughly_to_one(self):
        stats = compute_outcome_statistics("employment", ["Title_VII"])
        if stats["total_cases"] > 0:
            total_rate = stats["plaintiff_win_rate"] + stats["defendant_win_rate"] + stats["settlement_rate"]
            # May have "mixed" or "dismissed" outcomes
            assert total_rate <= 1.01

    def test_no_matches_returns_zeros(self):
        stats = compute_outcome_statistics("nonexistent_type", ["nonexistent_claim"])
        assert stats["total_cases"] == 0
        assert stats["plaintiff_win_rate"] == 0.0

    def test_damages_stats_non_negative(self):
        stats = compute_outcome_statistics("employment", ["Title_VII"])
        assert stats["average_damages_awarded"] >= 0
        assert stats["median_damages_awarded"] >= 0


class TestTrendAnalysis:
    def test_returns_trend_data(self):
        trends = analyze_trends("employment", ["Title_VII"])
        assert "trend_direction" in trends
        assert "periods" in trends
        assert "summary" in trends

    def test_trend_direction_valid(self):
        trends = analyze_trends("employment", ["Title_VII"])
        assert trends["trend_direction"] in ["plaintiff_favorable", "defendant_favorable", "stable", "insufficient_data"]

    def test_periods_have_data(self):
        trends = analyze_trends("employment", ["Title_VII"])
        for period in trends["periods"]:
            assert "era" in period
            assert "total_cases" in period


class TestDistinguishingFactors:
    def test_returns_analysis(self):
        p = PRECEDENT_DATABASE[0]
        result = find_distinguishing_factors(["racial_harassment", "class_action"], ["Title_VII", "disparate_impact"], p)
        assert "analogy_strength" in result
        assert "shared_facts" in result
        assert "analysis" in result

    def test_strong_analogy_when_similar(self):
        p = Precedent("Test", "", "", 2023, "NY", "employment", ["Title_VII"], "plaintiff_win", fact_tags=["harassment", "retaliation"])
        result = find_distinguishing_factors(["harassment", "retaliation"], ["Title_VII"], p)
        assert result["analogy_strength"] in ["strong", "moderate"]
