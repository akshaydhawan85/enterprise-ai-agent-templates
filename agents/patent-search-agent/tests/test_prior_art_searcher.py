"""Tests for multi-database prior art search (25+ tests)."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.prior_art_searcher import (
    CPCCode, PriorArtResult, PriorArtSearcher, SearchQuery,
)


class TestCPCCode:
    def test_parse_full_code(self):
        code = CPCCode("H04L9/32")
        assert code.section == "H"
        assert code.cls == "H04"
        assert code.subclass == "H04L"
        assert code.group == "H04L9"
        assert code.subgroup == "H04L9/32"

    def test_parse_section_only(self):
        code = CPCCode("H")
        assert code.section == "H"
        assert code.cls == ""

    def test_parse_class_level(self):
        code = CPCCode("H04")
        assert code.cls == "H04"
        assert code.subclass == ""

    def test_parse_subclass_level(self):
        code = CPCCode("H04L")
        assert code.subclass == "H04L"

    def test_hierarchy_distance_same_subgroup(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("H04L9/32")
        assert a.hierarchy_distance(b) == 0.0

    def test_hierarchy_distance_same_group(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("H04L9/08")
        assert a.hierarchy_distance(b) == 0.2

    def test_hierarchy_distance_same_subclass(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("H04L63/04")
        assert a.hierarchy_distance(b) == 0.4

    def test_hierarchy_distance_same_class(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("H04W12/03")
        assert a.hierarchy_distance(b) == 0.6

    def test_hierarchy_distance_same_section(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("H01B7/00")
        assert a.hierarchy_distance(b) == 0.8

    def test_hierarchy_distance_different_section(self):
        a = CPCCode("H04L9/32")
        b = CPCCode("A61K31/00")
        assert a.hierarchy_distance(b) == 1.0

    def test_case_insensitive(self):
        code = CPCCode("h04l9/32")
        assert code.section == "H"
        assert code.subgroup == "H04L9/32"


class TestPriorArtResult:
    def test_dedup_key_normalization(self):
        r = PriorArtResult(patent_number="US 10,123,456 B2", title="Test")
        assert r.dedup_key == "US10123456B2"

    def test_dedup_key_consistency(self):
        r1 = PriorArtResult(patent_number="US10123456", title="Test")
        r2 = PriorArtResult(patent_number="US 10,123,456", title="Test")
        assert r1.dedup_key == r2.dedup_key


class TestSearchQuery:
    def test_default_strategy(self):
        q = SearchQuery(invention_description="test")
        assert q.strategy == "combined"
        assert "USPTO" in q.databases

    def test_custom_query(self):
        q = SearchQuery(
            invention_description="test",
            keywords=["crypto", "encryption"],
            cpc_codes=["H04L9/32"],
            strategy="semantic",
            max_results=100,
        )
        assert q.strategy == "semantic"
        assert q.max_results == 100
        assert len(q.keywords) == 2


class TestPriorArtSearcher:
    def test_build_boolean_query_with_keywords(self, prior_art_searcher):
        query = prior_art_searcher._build_boolean_query(
            ["encryption", "wireless", "security"], "test description"
        )
        assert '"encryption"' in query
        assert '"wireless"' in query
        assert "OR" in query

    def test_build_boolean_query_from_description(self, prior_art_searcher):
        query = prior_art_searcher._build_boolean_query(
            [], "This is a complex encryption method for wireless networks"
        )
        assert len(query) > 0

    def test_parse_date_standard(self, prior_art_searcher):
        dt = prior_art_searcher._parse_date("2023-06-15")
        assert dt == datetime(2023, 6, 15)

    def test_parse_date_compact(self, prior_art_searcher):
        dt = prior_art_searcher._parse_date("20230615")
        assert dt == datetime(2023, 6, 15)

    def test_parse_date_none(self, prior_art_searcher):
        assert prior_art_searcher._parse_date(None) is None

    def test_parse_date_invalid(self, prior_art_searcher):
        assert prior_art_searcher._parse_date("not-a-date") is None

    def test_keyword_score_all_match(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", keywords=["encryption", "wireless"])
        result = PriorArtResult(patent_number="US1", title="Wireless Encryption Method", abstract="encryption for wireless")
        score = prior_art_searcher._compute_keyword_score(result, query)
        assert score == 1.0

    def test_keyword_score_no_match(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", keywords=["quantum", "photon"])
        result = PriorArtResult(patent_number="US1", title="Gear mechanism", abstract="mechanical device")
        score = prior_art_searcher._compute_keyword_score(result, query)
        assert score == 0.0

    def test_keyword_score_partial_match(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", keywords=["encryption", "quantum", "wireless"])
        result = PriorArtResult(patent_number="US1", title="Encryption Device", abstract="device for encryption")
        score = prior_art_searcher._compute_keyword_score(result, query)
        assert 0.0 < score < 1.0

    def test_keyword_score_no_keywords(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", keywords=[])
        result = PriorArtResult(patent_number="US1", title="Test", abstract="test")
        score = prior_art_searcher._compute_keyword_score(result, query)
        assert score == 0.0

    def test_classification_score_exact_match(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", cpc_codes=["H04L9/32"])
        result = PriorArtResult(patent_number="US1", title="Test", cpc_codes=["H04L9/32"])
        score = prior_art_searcher._compute_classification_score(result, query)
        assert score == 1.0

    def test_classification_score_no_codes(self, prior_art_searcher):
        query = SearchQuery(invention_description="test", cpc_codes=[])
        result = PriorArtResult(patent_number="US1", title="Test", cpc_codes=["H04L9/32"])
        score = prior_art_searcher._compute_classification_score(result, query)
        assert score == 0.0

    def test_deduplication_by_dedup_key(self, prior_art_searcher):
        results = [
            PriorArtResult(patent_number="US10123456", title="Test A", relevance_score=0.8),
            PriorArtResult(patent_number="US 10,123,456", title="Test B", relevance_score=0.9),
            PriorArtResult(patent_number="US10234567", title="Other", relevance_score=0.7),
        ]
        deduped = prior_art_searcher._deduplicate_results(results)
        assert len(deduped) == 2

    def test_deduplication_keeps_highest_score(self, prior_art_searcher):
        results = [
            PriorArtResult(patent_number="US10123456", title="Test A", relevance_score=0.8),
            PriorArtResult(patent_number="US10123456", title="Test B", relevance_score=0.9),
        ]
        deduped = prior_art_searcher._deduplicate_results(results)
        assert len(deduped) == 1
        assert deduped[0].relevance_score == 0.9

    def test_deduplication_by_family_id(self, prior_art_searcher):
        results = [
            PriorArtResult(patent_number="US10123456", title="US version", family_id="FAM001", relevance_score=0.8),
            PriorArtResult(patent_number="EP3000001", title="EP version", family_id="FAM001", relevance_score=0.7),
        ]
        deduped = prior_art_searcher._deduplicate_results(results)
        assert len(deduped) == 1

    def test_strategy_weights_combined(self, prior_art_searcher):
        weights = prior_art_searcher._get_strategy_weights("combined")
        assert abs(sum(weights.values()) - 1.0) < 0.01

    def test_strategy_weights_keyword(self, prior_art_searcher):
        weights = prior_art_searcher._get_strategy_weights("keyword")
        assert weights["keyword"] > weights["semantic"]

    def test_strategy_weights_semantic(self, prior_art_searcher):
        weights = prior_art_searcher._get_strategy_weights("semantic")
        assert weights["semantic"] > weights["keyword"]
