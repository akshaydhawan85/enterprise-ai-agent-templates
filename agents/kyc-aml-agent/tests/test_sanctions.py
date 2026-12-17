"""Tests for sanctions list screening."""

import pytest
from integrations.sanctions import SanctionsClient, _normalize_name, _fuzzy_match_score
from models.schemas import SanctionsListType


class TestNameNormalization:
    def test_lowercase(self):
        assert _normalize_name("JOHN SMITH") == "john smith"

    def test_remove_punctuation(self):
        assert _normalize_name("O'Brien-Smith") == "obriensmith"

    def test_collapse_whitespace(self):
        assert _normalize_name("  John   Smith  ") == "john smith"

    def test_combined_normalization(self):
        assert _normalize_name("  DR. JOHN  O'BRIEN-SMITH  ") == "dr john obriensmith"


class TestFuzzyMatching:
    def test_exact_match(self):
        assert _fuzzy_match_score("Viktor Bout", "VIKTOR BOUT") == 1.0

    def test_high_similarity(self):
        score = _fuzzy_match_score("Viktor Bout", "Victor Bout")
        assert score > 0.85

    def test_substring_match(self):
        score = _fuzzy_match_score("Viktor Bout", "Viktor Anatoliyevich Bout")
        assert score >= 0.85

    def test_token_overlap(self):
        score = _fuzzy_match_score("Bout Viktor", "Viktor Bout")
        assert score > 0.8

    def test_no_match(self):
        score = _fuzzy_match_score("John Smith", "Maria Garcia")
        assert score < 0.5

    def test_partial_name(self):
        score = _fuzzy_match_score("Dawood Ibrahim", "DAWOOD IBRAHIM KASKAR")
        assert score >= 0.85

    def test_alias_matching(self):
        score = _fuzzy_match_score("Mr. Bitcoin", "Alexander Vinnik")
        assert score < 0.5  # Different names


class TestSanctionsClientOFAC:
    @pytest.fixture
    def client(self):
        return SanctionsClient(threshold=0.85)

    async def test_search_exact_match(self, client):
        matches = await client.search_ofac("Viktor Bout")
        assert len(matches) > 0
        assert matches[0].matched_name == "VIKTOR BOUT"
        assert matches[0].match_score >= 0.95

    async def test_search_alias_match(self, client):
        matches = await client.search_ofac("Victor But")
        assert len(matches) > 0

    async def test_search_no_match(self, client):
        matches = await client.search_ofac("John Smith")
        assert len(matches) == 0

    async def test_search_entity(self, client):
        matches = await client.search_ofac("Bank Melli Iran")
        assert len(matches) > 0
        assert matches[0].entry_type == "entity"

    async def test_search_with_country_filter(self, client):
        matches = await client.search_ofac("Viktor Bout", country="RU")
        assert len(matches) > 0
        # Country match should boost score
        assert matches[0].match_score >= 0.95

    async def test_match_has_program(self, client):
        matches = await client.search_ofac("Viktor Bout")
        assert matches[0].program is not None

    async def test_match_has_source_url(self, client):
        matches = await client.search_ofac("Viktor Bout")
        assert matches[0].source_url is not None


class TestSanctionsClientEU:
    @pytest.fixture
    def client(self):
        return SanctionsClient(threshold=0.85)

    async def test_search_eu_putin(self, client):
        matches = await client.search_eu("Vladimir Putin")
        assert len(matches) > 0
        assert matches[0].list_type == SanctionsListType.EU_SANCTIONS

    async def test_search_eu_entity(self, client):
        matches = await client.search_eu("Wagner Group")
        assert len(matches) > 0
        assert matches[0].entry_type == "entity"

    async def test_search_eu_oligarch(self, client):
        matches = await client.search_eu("Alisher Usmanov")
        assert len(matches) > 0


class TestSanctionsClientUN:
    @pytest.fixture
    def client(self):
        return SanctionsClient(threshold=0.85)

    async def test_search_un_individual(self, client):
        matches = await client.search_un("Kim Jong Un")
        assert len(matches) > 0
        assert matches[0].list_type == SanctionsListType.UN_SANCTIONS

    async def test_search_un_entity(self, client):
        matches = await client.search_un("Taliban")
        assert len(matches) > 0


class TestSanctionsClientAll:
    @pytest.fixture
    def client(self):
        return SanctionsClient(threshold=0.85)

    async def test_search_all_consolidates(self, client):
        matches = await client.search_all("Vladimir Putin")
        list_types = set(m.list_type for m in matches)
        # Should appear on EU list at minimum
        assert SanctionsListType.EU_SANCTIONS in list_types

    async def test_search_all_sorted_by_score(self, client):
        matches = await client.search_all("Viktor Bout")
        scores = [m.match_score for m in matches]
        assert scores == sorted(scores, reverse=True)

    async def test_get_entry_details(self, client):
        details = await client.get_entry_details(SanctionsListType.OFAC_SDN, "OFAC-SDN-41553")
        assert details is not None
        assert details["name"] == "VIKTOR BOUT"

    async def test_get_entry_details_not_found(self, client):
        details = await client.get_entry_details(SanctionsListType.OFAC_SDN, "NONEXISTENT")
        assert details is None

    async def test_threshold_filtering(self):
        strict_client = SanctionsClient(threshold=0.99)
        matches = await strict_client.search_all("Viktor")
        # Partial name should not match at 99% threshold
        assert len(matches) == 0
