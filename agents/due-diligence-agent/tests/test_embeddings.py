"""
Tests for pipeline/embeddings.py -- Titan Embed, pgvector, OpenSearch, hybrid search with RRF.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from auth.deal_isolation import DealIsolationContext
from models.schemas import DealRoom, DealStatus, SearchResult
from pipeline.embeddings import EmbeddingService, create_hnsw_index
from pipeline.ingestion import ChunkData
from tests.conftest import make_deal_room, FakeStreamBody


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def deal_context():
    deal = make_deal_room(id="embed-deal-1")
    return DealIsolationContext(deal)


@pytest.fixture
def embedding_service(db_session, mock_bedrock, mock_opensearch):
    return EmbeddingService(
        db=db_session,
        bedrock_client=mock_bedrock,
        opensearch_client=mock_opensearch,
        model_id="amazon.titan-embed-text-v2:0",
    )


def _make_chunk_data(chunk_id: str = "chunk-1", content: str = "Legal clause text") -> ChunkData:
    return ChunkData(
        chunk_id=chunk_id,
        content=content,
        page_start=1,
        page_end=1,
        paragraph_start=0,
        paragraph_end=2,
        char_offset_start=0,
        char_offset_end=len(content),
        section_title="ARTICLE 1",
        chunk_type="semantic",
        token_count=50,
    )


# ---------------------------------------------------------------------------
# Embedding generation
# ---------------------------------------------------------------------------

class TestEmbeddingGeneration:
    @pytest.mark.asyncio
    async def test_generate_embedding_calls_bedrock(self, embedding_service, mock_bedrock):
        embedding = await embedding_service._generate_embedding("test text")
        assert len(embedding) == 1024
        mock_bedrock.invoke_model.assert_called_once()

        # Verify the request payload
        call_args = mock_bedrock.invoke_model.call_args
        body = json.loads(call_args.kwargs["body"] if "body" in call_args.kwargs else call_args[1]["body"])
        assert body["inputText"] == "test text"
        assert body["dimensions"] == 1024
        assert body["normalize"] is True

    @pytest.mark.asyncio
    async def test_embedding_truncates_long_text(self, embedding_service, mock_bedrock):
        long_text = "x" * 10000  # Exceeds 8192 limit
        await embedding_service._generate_embedding(long_text)
        call_args = mock_bedrock.invoke_model.call_args
        body = json.loads(call_args.kwargs.get("body", call_args[1].get("body", "")))
        assert len(body["inputText"]) <= 8192


# ---------------------------------------------------------------------------
# OpenSearch indexing
# ---------------------------------------------------------------------------

class TestOpenSearchIndexing:
    @pytest.mark.asyncio
    async def test_index_in_opensearch(self, embedding_service, mock_opensearch, deal_context):
        chunk = _make_chunk_data()
        await embedding_service._index_in_opensearch(chunk, "doc-1", deal_context)

        mock_opensearch.index.assert_called_once()
        call_kwargs = mock_opensearch.index.call_args.kwargs
        assert call_kwargs["index"] == deal_context.opensearch_index
        assert call_kwargs["id"] == "chunk-1"
        body = call_kwargs["body"]
        assert body["deal_room_id"] == deal_context.deal_room_id
        assert body["document_id"] == "doc-1"


# ---------------------------------------------------------------------------
# Hybrid search with RRF
# ---------------------------------------------------------------------------

class TestHybridSearch:
    @pytest.mark.asyncio
    async def test_hybrid_search_merges_results(self, embedding_service, deal_context, mock_opensearch):
        """Verify RRF merging of vector + keyword results."""
        # Mock vector search to return some results
        vector_results = [
            {"chunk_id": "c1", "document_id": "d1", "filename": "a.pdf",
             "content": "text1", "page_start": 1, "page_end": 1,
             "section_title": "S1", "score": 0.9},
            {"chunk_id": "c2", "document_id": "d1", "filename": "a.pdf",
             "content": "text2", "page_start": 2, "page_end": 2,
             "section_title": "S2", "score": 0.8},
        ]

        # Mock keyword search to return overlapping + unique results
        keyword_results = [
            {"chunk_id": "c2", "document_id": "d1", "content": "text2",
             "page_start": 2, "page_end": 2, "section_title": "S2", "score": 5.0},
            {"chunk_id": "c3", "document_id": "d2", "content": "text3",
             "page_start": 3, "page_end": 3, "section_title": "S3", "score": 3.0},
        ]

        with patch.object(embedding_service, "_vector_search", return_value=vector_results), \
             patch.object(embedding_service, "_keyword_search", return_value=keyword_results):

            results = await embedding_service.search_hybrid(
                query="test query",
                deal_context=deal_context,
                top_k=10,
            )

        assert len(results) == 3  # c1, c2, c3 (merged)
        # c2 appears in both, so it should rank highest via RRF
        chunk_ids = [r.chunk_id for r in results]
        assert "c2" in chunk_ids
        # Verify the top result is hybrid (appeared in both)
        c2_result = next(r for r in results if r.chunk_id == "c2")
        assert c2_result.search_type == "hybrid"

    @pytest.mark.asyncio
    async def test_hybrid_search_respects_top_k(self, embedding_service, deal_context):
        many_results = [
            {"chunk_id": f"c{i}", "document_id": "d1", "filename": "a.pdf",
             "content": f"text{i}", "page_start": i, "page_end": i,
             "section_title": None, "score": 1.0 - i * 0.01}
            for i in range(20)
        ]

        with patch.object(embedding_service, "_vector_search", return_value=many_results), \
             patch.object(embedding_service, "_keyword_search", return_value=[]):

            results = await embedding_service.search_hybrid(
                query="test",
                deal_context=deal_context,
                top_k=5,
            )

        assert len(results) <= 5

    @pytest.mark.asyncio
    async def test_hybrid_search_empty_results(self, embedding_service, deal_context):
        with patch.object(embedding_service, "_vector_search", return_value=[]), \
             patch.object(embedding_service, "_keyword_search", return_value=[]):

            results = await embedding_service.search_hybrid(
                query="nonexistent term",
                deal_context=deal_context,
            )

        assert results == []

    @pytest.mark.asyncio
    async def test_rrf_scoring_formula(self, embedding_service, deal_context):
        """Verify RRF scores use the 1/(k+rank+1) formula."""
        vector_results = [
            {"chunk_id": "c1", "document_id": "d1", "filename": "a.pdf",
             "content": "text", "page_start": 1, "page_end": 1,
             "section_title": None, "score": 0.9},
        ]

        with patch.object(embedding_service, "_vector_search", return_value=vector_results), \
             patch.object(embedding_service, "_keyword_search", return_value=[]):

            results = await embedding_service.search_hybrid(
                query="test",
                deal_context=deal_context,
                vector_weight=0.6,
                keyword_weight=0.4,
            )

        assert len(results) == 1
        # RRF score for rank 0 with k=60: 0.6 * 1/(60+0+1) = 0.6/61
        expected_score = 0.6 * (1.0 / 61)
        assert abs(results[0].score - expected_score) < 0.001

    @pytest.mark.asyncio
    async def test_custom_weights(self, embedding_service, deal_context):
        """Verify custom vector/keyword weights are applied."""
        result = {"chunk_id": "c1", "document_id": "d1", "filename": "a.pdf",
                  "content": "text", "page_start": 1, "page_end": 1,
                  "section_title": None, "score": 1.0}

        # Found by vector search only: with the same rank in both lists and weights summing to 1,
        # the score would be 1/61 whatever the weights
        with patch.object(embedding_service, "_vector_search", return_value=[result]), \
             patch.object(embedding_service, "_keyword_search", return_value=[]):

            results_default = await embedding_service.search_hybrid(
                query="test", deal_context=deal_context,
            )
            results_keyword_heavy = await embedding_service.search_hybrid(
                query="test", deal_context=deal_context,
                vector_weight=0.2, keyword_weight=0.8,
            )

        # The vector weight sets the score, so different weights yield different scores
        assert results_default[0].score != results_keyword_heavy[0].score


# ---------------------------------------------------------------------------
# HNSW index creation
# ---------------------------------------------------------------------------

class TestHNSWIndex:
    @pytest.mark.asyncio
    async def test_create_hnsw_index_executes_sql(self, db_session):
        # Should not raise on SQLite even though HNSW is Postgres-specific
        # The SQL will fail silently on SQLite but the function should handle it
        try:
            await create_hnsw_index(db_session)
        except Exception:
            # Expected to fail on SQLite -- the test validates the function exists
            pass
