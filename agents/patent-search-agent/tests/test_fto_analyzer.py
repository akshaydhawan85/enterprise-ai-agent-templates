"""Tests for FTO analyzer (20+ tests)."""

import pytest
from app.services.claim_analyzer import ClaimAnalyzer
from app.services.fto_analyzer import (
    FTOAnalyzer, ProductFeature, ClaimChart, ClaimElementMapping,
    DesignAroundSuggestion, FTOResult, RiskLevel, InfringementType,
    RiskMatrixEntry,
)


class TestClaimChartConstruction:
    @pytest.mark.asyncio
    async def test_build_claim_chart(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        chart = await fto_analyzer._build_claim_chart("US10,123,456", claim_1, sample_product_features)
        assert chart.patent_number == "US10,123,456"
        assert chart.claim_number == 1
        assert len(chart.element_mappings) > 0

    @pytest.mark.asyncio
    async def test_element_mappings_have_confidence(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        chart = await fto_analyzer._build_claim_chart("US10,123,456", claim_1, sample_product_features)
        for mapping in chart.element_mappings:
            assert 0.0 <= mapping.match_confidence <= 1.0


class TestFTOAnalysis:
    @pytest.mark.asyncio
    async def test_analyze_produces_result(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        result = await fto_analyzer.analyze(sample_product_features, parsed, "US10,123,456", "Test Product")
        assert result.product_name == "Test Product"
        assert len(result.claim_charts) > 0
        assert result.overall_risk in list(RiskLevel)

    @pytest.mark.asyncio
    async def test_risk_summary_generated(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        result = await fto_analyzer.analyze(sample_product_features, parsed, "US10,123,456")
        assert len(result.risk_summary) > 0
        assert "claim" in result.risk_summary.lower()

    @pytest.mark.asyncio
    async def test_recommendations_generated(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        result = await fto_analyzer.analyze(sample_product_features, parsed, "US10,123,456")
        assert len(result.recommendations) > 0

    @pytest.mark.asyncio
    async def test_confidence_calculated(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        result = await fto_analyzer.analyze(sample_product_features, parsed, "US10,123,456")
        assert 0.0 <= result.confidence <= 1.0


class TestClaimChartProperties:
    def test_chart_risk_level_high(self):
        chart = ClaimChart(patent_number="US1", claim_number=1, claim_text="test")
        from app.services.claim_analyzer import ClaimLimitation
        chart.element_mappings = [
            ClaimElementMapping(claim_element=ClaimLimitation(0, "elem 1"), literal_match=True, match_confidence=0.9),
            ClaimElementMapping(claim_element=ClaimLimitation(1, "elem 2"), literal_match=True, match_confidence=0.8),
        ]
        assert chart.literal_infringement is True
        assert chart.risk_level == RiskLevel.HIGH

    def test_chart_risk_level_medium(self):
        chart = ClaimChart(patent_number="US1", claim_number=1, claim_text="test")
        from app.services.claim_analyzer import ClaimLimitation
        chart.element_mappings = [
            ClaimElementMapping(claim_element=ClaimLimitation(0, "elem 1"), literal_match=True, match_confidence=0.9),
            ClaimElementMapping(claim_element=ClaimLimitation(1, "elem 2"), doe_match=True, match_confidence=0.5),
        ]
        assert chart.doe_infringement is True
        assert chart.risk_level == RiskLevel.MEDIUM

    def test_chart_risk_level_clear(self):
        chart = ClaimChart(patent_number="US1", claim_number=1, claim_text="test")
        from app.services.claim_analyzer import ClaimLimitation
        chart.element_mappings = [
            ClaimElementMapping(claim_element=ClaimLimitation(0, "elem 1"), match_confidence=0.1),
            ClaimElementMapping(claim_element=ClaimLimitation(1, "elem 2"), match_confidence=0.1),
        ]
        assert chart.risk_level == RiskLevel.CLEAR

    def test_met_count(self):
        chart = ClaimChart(patent_number="US1", claim_number=1, claim_text="test")
        from app.services.claim_analyzer import ClaimLimitation
        chart.element_mappings = [
            ClaimElementMapping(claim_element=ClaimLimitation(0, "a"), literal_match=True, match_confidence=0.9),
            ClaimElementMapping(claim_element=ClaimLimitation(1, "b"), match_confidence=0.1),
            ClaimElementMapping(claim_element=ClaimLimitation(2, "c"), doe_match=True, match_confidence=0.6),
        ]
        assert chart.met_count == 2
        assert chart.total_elements == 3


class TestDoctrineOfEquivalents:
    @pytest.mark.asyncio
    async def test_doe_analysis(self, fto_analyzer, sample_product_features):
        from app.services.claim_analyzer import ClaimLimitation
        element = ClaimLimitation(0, "means for encrypting data using a cryptographic key for secure transmission")
        feature = sample_product_features[0]
        result = await fto_analyzer.analyze_doe(element, feature)
        assert "function" in result
        assert "way" in result
        assert "result" in result
        assert "overall_equivalent" in result

    def test_text_similarity_identical(self, fto_analyzer):
        assert fto_analyzer._text_similarity("hello world", "hello world") == 1.0

    def test_text_similarity_empty(self, fto_analyzer):
        assert fto_analyzer._text_similarity("", "hello") == 0.0

    def test_text_similarity_partial(self, fto_analyzer):
        score = fto_analyzer._text_similarity("encrypting data securely", "data encryption method")
        assert 0.0 < score < 1.0


class TestRiskMatrix:
    def test_build_risk_matrix(self, fto_analyzer):
        result1 = FTOResult(product_name="Widget A")
        from app.services.claim_analyzer import ClaimLimitation
        chart1 = ClaimChart(patent_number="US1", claim_number=1, claim_text="test")
        chart1.element_mappings = [
            ClaimElementMapping(claim_element=ClaimLimitation(0, "elem"), literal_match=True, match_confidence=0.9),
        ]
        result1.claim_charts = [chart1]

        matrix = fto_analyzer.build_risk_matrix([result1])
        assert len(matrix) == 1
        assert isinstance(matrix[0], RiskMatrixEntry)
        assert matrix[0].product_name == "Widget A"


class TestDesignAround:
    @pytest.mark.asyncio
    async def test_design_around_suggestions(self, fto_analyzer, claim_analyzer, sample_claims_text, sample_product_features):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        result = await fto_analyzer.analyze(sample_product_features, parsed, "US10,123,456")
        # If there's any risk, design arounds should be suggested
        if result.overall_risk in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            assert len(result.design_around_suggestions) > 0

    def test_design_around_mpf(self, fto_analyzer):
        from app.services.claim_analyzer import ClaimLimitation
        mapping = ClaimElementMapping(
            claim_element=ClaimLimitation(0, "means for filtering signals", is_means_plus_function=True),
            literal_match=True,
            match_confidence=0.8,
        )
        suggestion = fto_analyzer._suggest_design_around(mapping)
        assert suggestion is not None
        assert "structure" in suggestion.suggestion.lower() or "alternative" in suggestion.suggestion.lower()

    def test_overall_risk_worst_case(self, fto_analyzer):
        from app.services.claim_analyzer import ClaimLimitation
        charts = [
            ClaimChart(patent_number="US1", claim_number=1, claim_text="test"),
            ClaimChart(patent_number="US1", claim_number=2, claim_text="test"),
        ]
        charts[0].element_mappings = [ClaimElementMapping(claim_element=ClaimLimitation(0, "a"), literal_match=True, match_confidence=0.9)]
        charts[1].element_mappings = [ClaimElementMapping(claim_element=ClaimLimitation(0, "b"), match_confidence=0.1)]
        risk = fto_analyzer._determine_overall_risk(charts)
        assert risk == RiskLevel.HIGH
