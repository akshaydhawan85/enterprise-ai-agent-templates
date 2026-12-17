"""Tests for adverse media screening."""

import pytest
from datetime import date
from integrations.adverse_media import AdverseMediaClient


class TestAdverseMediaSearch:
    @pytest.fixture
    def client(self):
        return AdverseMediaClient(relevance_threshold=0.70)

    async def test_search_exact_entity(self, client):
        hits = await client.search("Najib Razak")
        assert len(hits) > 0
        assert any("1MDB" in h.title for h in hits)

    async def test_search_sanctions_related(self, client):
        hits = await client.search("Viktor Bout")
        assert len(hits) > 0
        assert any("arms" in h.title.lower() for h in hits)

    async def test_search_no_hits(self, client):
        hits = await client.search("Completely Unknown Person ABC123")
        assert len(hits) == 0

    async def test_search_entity_name(self, client):
        hits = await client.search("Sinaloa Cartel")
        assert len(hits) > 0

    async def test_relevance_score_above_threshold(self, client):
        hits = await client.search("Najib Razak")
        assert all(h.relevance_score >= 0.70 for h in hits)

    async def test_sorted_by_relevance(self, client):
        hits = await client.search("Hezbollah")
        scores = [h.relevance_score for h in hits]
        assert scores == sorted(scores, reverse=True)

    async def test_category_filter(self, client):
        hits = await client.search("Hezbollah", categories=["terrorism_financing"])
        assert len(hits) > 0
        assert all("terrorism_financing" in h.categories for h in hits)

    async def test_category_filter_no_match(self, client):
        hits = await client.search("Najib Razak", categories=["arms_trafficking"])
        assert len(hits) == 0

    async def test_max_results_limit(self, client):
        hits = await client.search("Russia", max_results=2)
        assert len(hits) <= 2

    async def test_sentiment_score_negative(self, client):
        hits = await client.search("Najib Razak")
        assert all(h.sentiment_score < 0 for h in hits)

    async def test_entities_mentioned(self, client):
        hits = await client.search("Najib Razak")
        assert any("Najib Razak" in h.entities_mentioned for h in hits)

    async def test_has_source(self, client):
        hits = await client.search("Viktor Bout")
        assert all(h.source != "" for h in hits)


class TestAdverseMediaArticle:
    @pytest.fixture
    def client(self):
        return AdverseMediaClient(relevance_threshold=0.70)

    async def test_get_article_exists(self, client):
        article = await client.get_article("AM-2024-00142")
        assert article is not None
        assert "Najib" in article["title"]

    async def test_get_article_not_found(self, client):
        article = await client.get_article("NONEXISTENT")
        assert article is None


class TestAdverseMediaByCategory:
    @pytest.fixture
    def client(self):
        return AdverseMediaClient(relevance_threshold=0.70)

    async def test_search_money_laundering(self, client):
        hits = await client.search_by_category("money_laundering")
        assert len(hits) >= 3

    async def test_search_corruption(self, client):
        hits = await client.search_by_category("corruption")
        assert len(hits) >= 2

    async def test_search_sanctions_evasion(self, client):
        hits = await client.search_by_category("sanctions_evasion")
        assert len(hits) >= 2

    async def test_search_nonexistent_category(self, client):
        hits = await client.search_by_category("alien_abduction")
        assert len(hits) == 0
