"""Tests for landscape mapper (20+ tests)."""

import pytest
from datetime import datetime, timedelta
from app.services.landscape_mapper import (
    LandscapeMapper, PatentEntry, LandscapeResult, AssigneeProfile, WhiteSpace, CitationCluster,
)


class TestFilingTrends:
    @pytest.mark.asyncio
    async def test_filing_trends_computed(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert len(result.filing_trends) > 0

    def test_trend_direction_increasing(self, landscape_mapper):
        trends = {2020: 10, 2021: 15, 2022: 20, 2023: 30}
        assert landscape_mapper.get_trend_direction(trends) == "increasing"

    def test_trend_direction_decreasing(self, landscape_mapper):
        trends = {2020: 30, 2021: 25, 2022: 15, 2023: 10}
        assert landscape_mapper.get_trend_direction(trends) == "decreasing"

    def test_trend_direction_stable(self, landscape_mapper):
        trends = {2020: 20, 2021: 21, 2022: 19, 2023: 20}
        assert landscape_mapper.get_trend_direction(trends) == "stable"

    def test_trend_insufficient_data(self, landscape_mapper):
        trends = {2023: 10}
        assert landscape_mapper.get_trend_direction(trends) == "insufficient_data"


class TestAssigneeAnalysis:
    @pytest.mark.asyncio
    async def test_assignees_ranked(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert len(result.top_assignees) > 0
        # Should be sorted by count descending
        counts = [a.patent_count for a in result.top_assignees]
        assert counts == sorted(counts, reverse=True)

    def test_normalize_assignee_name(self, landscape_mapper):
        assert landscape_mapper._normalize_assignee_name("Apple Inc.") == "APPLE"
        assert landscape_mapper._normalize_assignee_name("Google LLC") == "GOOGLE"
        assert landscape_mapper._normalize_assignee_name("Samsung Corp.") == "SAMSUNG"

    def test_normalize_strips_whitespace(self, landscape_mapper):
        assert landscape_mapper._normalize_assignee_name("  TEST CORP  ") == "TEST"

    @pytest.mark.asyncio
    async def test_assignee_cpc_focus(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        for assignee in result.top_assignees:
            if assignee.patent_count > 1:
                assert len(assignee.cpc_focus) > 0

    def test_growth_rate_calculation(self, landscape_mapper):
        patents = [
            PatentEntry(patent_number="P1", title="T", filing_date=datetime(2022, 1, 1)),
            PatentEntry(patent_number="P2", title="T", filing_date=datetime(2022, 6, 1)),
            PatentEntry(patent_number="P3", title="T", filing_date=datetime(2023, 1, 1)),
            PatentEntry(patent_number="P4", title="T", filing_date=datetime(2023, 3, 1)),
            PatentEntry(patent_number="P5", title="T", filing_date=datetime(2023, 6, 1)),
        ]
        rate = landscape_mapper._calculate_growth_rate(patents)
        assert rate > 0  # 3 in 2023 vs 2 in 2022


class TestGeographicAnalysis:
    @pytest.mark.asyncio
    async def test_geographic_distribution(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert "US" in result.geographic_distribution

    def test_filing_strategy_global(self, landscape_mapper):
        geo = {"US": 100, "EP": 80, "CN": 70, "JP": 60, "KR": 40, "IN": 20}
        assert landscape_mapper.get_filing_strategy_type(geo) == "global"

    def test_filing_strategy_domestic(self, landscape_mapper):
        geo = {"US": 100}
        assert landscape_mapper.get_filing_strategy_type(geo) == "domestic"

    def test_filing_strategy_regional(self, landscape_mapper):
        geo = {"US": 100, "EP": 80, "JP": 60}
        assert landscape_mapper.get_filing_strategy_type(geo) == "regional"

    def test_filing_strategy_empty(self, landscape_mapper):
        assert landscape_mapper.get_filing_strategy_type({}) == "unknown"


class TestCPCDistribution:
    @pytest.mark.asyncio
    async def test_cpc_distribution_computed(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert len(result.cpc_distribution) > 0

    def test_technology_focus(self, landscape_mapper):
        dist = {"H04L": 50, "G06F": 30, "H04W": 20}
        focus = landscape_mapper.get_technology_focus(dist)
        assert len(focus) >= 1
        assert focus[0]["cpc_code"] == "H04L"
        assert focus[0]["share"] == 0.5

    def test_cpc_description(self, landscape_mapper):
        desc = landscape_mapper._get_cpc_description("H04L")
        assert "Electricity" in desc


class TestWhiteSpaces:
    @pytest.mark.asyncio
    async def test_white_spaces_identified(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        # White spaces should be areas with low density
        for ws in result.white_spaces:
            assert 0.0 <= ws.opportunity_score <= 1.0

    @pytest.mark.asyncio
    async def test_white_spaces_sorted_by_score(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        if len(result.white_spaces) >= 2:
            scores = [ws.opportunity_score for ws in result.white_spaces]
            assert scores == sorted(scores, reverse=True)


class TestCitationAnalysis:
    @pytest.mark.asyncio
    async def test_citation_clusters_found(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        # At least some citation structure should be detected
        assert isinstance(result.citation_clusters, list)

    @pytest.mark.asyncio
    async def test_key_patents_identified(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert len(result.key_patents) > 0
        assert "patent_number" in result.key_patents[0]
        assert "influence_score" in result.key_patents[0]


class TestTechnologyEvolution:
    @pytest.mark.asyncio
    async def test_evolution_tracked(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert "eras" in result.technology_evolution


class TestCompetitivePositioning:
    @pytest.mark.asyncio
    async def test_competitive_positioning(self, landscape_mapper, sample_patent_entries):
        result = await landscape_mapper.analyze(sample_patent_entries, "Encryption")
        assert "players" in result.competitive_positioning
        players = result.competitive_positioning["players"]
        if players:
            assert "portfolio_size" in players[0]
            assert "citation_intensity" in players[0]


class TestEdgeCases:
    @pytest.mark.asyncio
    async def test_empty_corpus(self, landscape_mapper):
        result = await landscape_mapper.analyze([], "Empty Area")
        assert result.total_patents == 0
        assert len(result.filing_trends) == 0

    @pytest.mark.asyncio
    async def test_single_patent(self, landscape_mapper):
        patents = [PatentEntry(patent_number="US1", title="Solo", assignee="ALONE", filing_date=datetime(2023, 1, 1), cpc_codes=["H04L"])]
        result = await landscape_mapper.analyze(patents, "Test")
        assert result.total_patents == 1
