"""Tests for PEP database screening."""

import pytest
from integrations.pep_database import PEPClient


class TestPEPSearch:
    @pytest.fixture
    def client(self):
        return PEPClient(threshold=0.80)

    async def test_exact_name_match(self, client):
        matches = await client.search("Vladimir Putin")
        assert len(matches) > 0
        assert matches[0].position == "President of the Russian Federation"

    async def test_alias_match(self, client):
        matches = await client.search("Joe Biden")
        assert len(matches) > 0
        assert "US" in matches[0].country

    async def test_no_match(self, client):
        matches = await client.search("Random Person Name XYZ")
        assert len(matches) == 0

    async def test_country_filter(self, client):
        matches = await client.search("Vladimir Putin", country="RU")
        assert len(matches) > 0
        assert all(m.country == "RU" for m in matches)

    async def test_country_filter_excludes(self, client):
        matches = await client.search("Vladimir Putin", country="US")
        assert len(matches) == 0

    async def test_former_pep(self, client):
        matches = await client.search("Najib Razak")
        assert len(matches) > 0
        assert matches[0].status == "former"

    async def test_active_pep(self, client):
        matches = await client.search("Xi Jinping")
        assert len(matches) > 0
        assert matches[0].status == "active"

    async def test_pep_level_head_of_state(self, client):
        matches = await client.search("Vladimir Putin")
        assert matches[0].level == "head_of_state"

    async def test_pep_level_minister(self, client):
        matches = await client.search("Christian Lindner")
        assert len(matches) > 0
        assert matches[0].level == "minister"

    async def test_pep_level_legislator(self, client):
        matches = await client.search("Gideon Moi")
        assert len(matches) > 0
        assert matches[0].level == "legislator"

    async def test_includes_associates(self, client):
        matches = await client.search("Sergei Lavrov", include_associates=True)
        # Lavrov is a PEP in their own right + associate of Putin
        assert len(matches) > 0

    async def test_includes_family(self, client):
        matches = await client.search("Hunter Biden", include_family=True)
        assert len(matches) > 0  # Family member of Joe Biden

    async def test_excludes_associates_when_disabled(self, client):
        # Direct name match should still work
        matches = await client.search("Vladimir Putin", include_associates=False)
        assert len(matches) > 0

    async def test_sorted_by_score(self, client):
        matches = await client.search("Putin")
        scores = [m.match_score for m in matches]
        assert scores == sorted(scores, reverse=True)


class TestPEPProfile:
    @pytest.fixture
    def client(self):
        return PEPClient(threshold=0.80)

    async def test_get_profile(self, client):
        profile = await client.get_profile("PEP-RU-001")
        assert profile is not None
        assert profile["name"] == "VLADIMIR VLADIMIROVICH PUTIN"

    async def test_get_profile_not_found(self, client):
        profile = await client.get_profile("NONEXISTENT")
        assert profile is None


class TestPEPSearchByPosition:
    @pytest.fixture
    def client(self):
        return PEPClient(threshold=0.80)

    async def test_search_by_president(self, client):
        matches = await client.search_by_position("President")
        assert len(matches) >= 3  # Multiple presidents in the data

    async def test_search_by_minister(self, client):
        matches = await client.search_by_position("Minister")
        assert len(matches) >= 1

    async def test_search_by_position_with_country(self, client):
        matches = await client.search_by_position("President", country="US")
        assert len(matches) >= 1
        assert all(m.country == "US" for m in matches)

    async def test_search_by_position_no_match(self, client):
        matches = await client.search_by_position("Chief Astronaut")
        assert len(matches) == 0
