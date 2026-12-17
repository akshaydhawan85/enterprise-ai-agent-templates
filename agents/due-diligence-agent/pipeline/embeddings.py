"""
Embedding pipeline using Amazon Bedrock Titan and pgvector.

Provides:
- Bedrock Titan v2 embeddings (1024 dimensions)
- pgvector storage with HNSW indexing
- OpenSearch BM25 keyword indexing
- Hybrid search combining vector similarity + keyword relevance
  using reciprocal rank fusion (RRF)
"""

from __future__ import annotations

import json
from typing import Optional

import boto3
import structlog
from opensearchpy import AsyncOpenSearch
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import Chunk, SearchResult
from pipeline.ingestion import ChunkData

logger = structlog.get_logger()


class EmbeddingService:
    """Generates embeddings via Bedrock Titan and stores them in pgvector."""

    def __init__(
        self,
        db: AsyncSession,
        bedrock_client=None,
        opensearch_client: AsyncOpenSearch | None = None,
        model_id: str | None = None,
    ):
        self.db = db
        self.bedrock = bedrock_client or boto3.client("bedrock-runtime", region_name=settings.aws_region)
        self.opensearch = opensearch_client or AsyncOpenSearch(
            hosts=[{"host": settings.opensearch_host, "port": settings.opensearch_port}],
            use_ssl=settings.opensearch_use_ssl,
        )
        self.model_id = model_id or settings.bedrock_embedding_model_id
        self.embedding_dim = settings.embedding_dimensions

    async def embed_and_store(
        self,
        document_id: str,
        chunks: list[ChunkData],
        deal_context: DealIsolationContext,
    ) -> list[Chunk]:
        """Embed all chunks and store in both pgvector and OpenSearch."""
        stored_chunks: list[Chunk] = []

        # Batch embed (Titan supports single-text calls; batch by chunking)
        for chunk_data in chunks:
            embedding = await self._generate_embedding(chunk_data.content)

            # Store in PostgreSQL with pgvector
            db_chunk = Chunk(
                id=chunk_data.chunk_id,
                document_id=document_id,
                deal_room_id=deal_context.deal_room_id,
                chunk_index=chunks.index(chunk_data),
                content=chunk_data.content,
                page_start=chunk_data.page_start,
                page_end=chunk_data.page_end,
                paragraph_start=chunk_data.paragraph_start,
                paragraph_end=chunk_data.paragraph_end,
                char_offset_start=chunk_data.char_offset_start,
                char_offset_end=chunk_data.char_offset_end,
                section_title=chunk_data.section_title,
                chunk_type=chunk_data.chunk_type,
                token_count=chunk_data.token_count,
                embedding=embedding,
                chunk_metadata=chunk_data.metadata,
            )
            self.db.add(db_chunk)
            stored_chunks.append(db_chunk)

            # Index in OpenSearch for BM25 keyword search
            await self._index_in_opensearch(chunk_data, document_id, deal_context)

        await self.db.commit()

        logger.info(
            "chunks_embedded_and_stored",
            document_id=document_id,
            chunk_count=len(stored_chunks),
            deal_room_id=deal_context.deal_room_id,
        )
        return stored_chunks

    async def _generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using Bedrock Titan Embed v2."""
        body = json.dumps({
            "inputText": text[:8192],  # Titan v2 max input
            "dimensions": self.embedding_dim,
            "normalize": True,
        })

        response = self.bedrock.invoke_model(
            modelId=self.model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )

        result = json.loads(response["body"].read())
        return result["embedding"]

    async def _index_in_opensearch(
        self,
        chunk: ChunkData,
        document_id: str,
        deal_context: DealIsolationContext,
    ) -> None:
        """Index a chunk in OpenSearch for BM25 keyword search."""
        doc_body = {
            "content": chunk.content,
            "document_id": document_id,
            "chunk_id": chunk.chunk_id,
            "deal_room_id": deal_context.deal_room_id,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "section_title": chunk.section_title or "",
            "chunk_type": chunk.chunk_type,
        }

        await self.opensearch.index(
            index=deal_context.opensearch_index,
            id=chunk.chunk_id,
            body=doc_body,
            refresh=False,
        )

    async def search_hybrid(
        self,
        query: str,
        deal_context: DealIsolationContext,
        doc_type: str | None = None,
        document_ids: list[str] | None = None,
        top_k: int = 20,
        vector_weight: float | None = None,
        keyword_weight: float | None = None,
    ) -> list[SearchResult]:
        """Hybrid search combining pgvector cosine similarity and OpenSearch BM25.

        Results from both sources are normalized and combined using reciprocal
        rank fusion (RRF) to produce a unified ranked list.
        """
        vw = vector_weight if vector_weight is not None else settings.hybrid_vector_weight
        kw = keyword_weight if keyword_weight is not None else settings.hybrid_keyword_weight

        # Run vector and keyword searches in parallel
        vector_results = await self._vector_search(
            query, deal_context, doc_type, document_ids, top_k=top_k * 2
        )
        keyword_results = await self._keyword_search(
            query, deal_context, doc_type, document_ids, top_k=top_k * 2
        )

        # Reciprocal Rank Fusion
        rrf_k = settings.rrf_k  # standard RRF constant
        scored: dict[str, dict] = {}

        for rank, result in enumerate(vector_results):
            chunk_id = result["chunk_id"]
            rrf_score = vw * (1.0 / (rrf_k + rank + 1))
            if chunk_id not in scored:
                scored[chunk_id] = {**result, "rrf_score": 0.0, "search_type": "vector"}
            scored[chunk_id]["rrf_score"] += rrf_score

        for rank, result in enumerate(keyword_results):
            chunk_id = result["chunk_id"]
            rrf_score = kw * (1.0 / (rrf_k + rank + 1))
            if chunk_id not in scored:
                scored[chunk_id] = {**result, "rrf_score": 0.0, "search_type": "keyword"}
            else:
                scored[chunk_id]["search_type"] = "hybrid"
            scored[chunk_id]["rrf_score"] += rrf_score

        # Sort by RRF score descending, take top_k
        ranked = sorted(scored.values(), key=lambda x: x["rrf_score"], reverse=True)[:top_k]

        return [
            SearchResult(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                filename=r.get("filename", ""),
                content=r["content"],
                page_start=r["page_start"],
                page_end=r["page_end"],
                section_title=r.get("section_title"),
                score=r["rrf_score"],
                search_type=r["search_type"],
            )
            for r in ranked
        ]

    async def _vector_search(
        self,
        query: str,
        deal_context: DealIsolationContext,
        doc_type: str | None = None,
        document_ids: list[str] | None = None,
        top_k: int = 40,
    ) -> list[dict]:
        """Search pgvector using cosine distance with HNSW index."""
        query_embedding = await self._generate_embedding(query)

        # Build the SQL with deal isolation
        params = {
            "embedding": str(query_embedding),
            "deal_room_id": deal_context.deal_room_id,
            "limit": top_k,
        }

        where_clauses = ["c.deal_room_id = :deal_room_id"]
        if doc_type:
            where_clauses.append("d.doc_type = :doc_type")
            params["doc_type"] = doc_type
        if document_ids:
            where_clauses.append("c.document_id = ANY(:document_ids)")
            params["document_ids"] = document_ids

        where_sql = " AND ".join(where_clauses)

        sql = text(f"""
            SELECT
                c.id as chunk_id,
                c.document_id,
                d.filename,
                c.content,
                c.page_start,
                c.page_end,
                c.section_title,
                1 - (c.embedding <=> :embedding::vector) as similarity
            FROM chunks c
            JOIN documents d ON c.document_id = d.id
            WHERE {where_sql}
            ORDER BY c.embedding <=> :embedding::vector
            LIMIT :limit
        """)

        result = await self.db.execute(sql, params)
        rows = result.fetchall()

        return [
            {
                "chunk_id": row.chunk_id,
                "document_id": row.document_id,
                "filename": row.filename,
                "content": row.content,
                "page_start": row.page_start,
                "page_end": row.page_end,
                "section_title": row.section_title,
                "score": float(row.similarity),
            }
            for row in rows
        ]

    async def _keyword_search(
        self,
        query: str,
        deal_context: DealIsolationContext,
        doc_type: str | None = None,
        document_ids: list[str] | None = None,
        top_k: int = 40,
    ) -> list[dict]:
        """Search OpenSearch using BM25 with legal-domain analyzer."""
        must_clauses = [
            {"match": {"content": {"query": query, "analyzer": "legal_analyzer"}}},
            {"term": {"deal_room_id": deal_context.deal_room_id}},
        ]

        if doc_type:
            must_clauses.append({"term": {"doc_type": doc_type}})
        if document_ids:
            must_clauses.append({"terms": {"document_id": document_ids}})

        search_body = {
            "query": {"bool": {"must": must_clauses}},
            "size": top_k,
            "_source": [
                "content",
                "document_id",
                "chunk_id",
                "page_start",
                "page_end",
                "section_title",
            ],
        }

        response = await self.opensearch.search(
            index=deal_context.opensearch_index,
            body=search_body,
        )

        results = []
        for hit in response["hits"]["hits"]:
            source = hit["_source"]
            results.append({
                "chunk_id": source.get("chunk_id", hit["_id"]),
                "document_id": source["document_id"],
                "content": source["content"],
                "page_start": source["page_start"],
                "page_end": source["page_end"],
                "section_title": source.get("section_title"),
                "score": hit["_score"],
            })

        return results


async def create_hnsw_index(db: AsyncSession) -> None:
    """Create the HNSW index on the chunks table for fast approximate nearest neighbor search.

    Call once during initial database setup or migration.
    HNSW provides better recall than IVFFlat at the cost of higher memory usage and
    slower inserts -- appropriate for diligence workloads where search quality matters
    more than write throughput.
    """
    await db.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
        ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 256);
    """))
    await db.commit()
    logger.info("hnsw_index_created")
