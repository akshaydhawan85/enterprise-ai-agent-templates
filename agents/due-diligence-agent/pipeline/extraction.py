"""
Clause extraction using Amazon Bedrock Claude.

Extracts structured clause data from document chunks with:
- Clause type classification (20 types)
- Party identification
- Obligation/right extraction
- Date and amount extraction
- Exact source citations (page, paragraph, quote)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

import boto3
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import Chunk, Document, SearchResult
from pipeline.embeddings import EmbeddingService
from model_gateway import create_client

logger = structlog.get_logger()


@dataclass
class ExtractedClause:
    """A clause extracted from a document with full citation."""
    clause_type: str
    title: str
    summary: str
    full_text: str
    parties: list[str]
    obligations: list[str]
    rights: list[str]
    conditions: list[str]
    dates: list[dict]  # [{"type": "effective_date", "value": "2024-01-15"}]
    amounts: list[dict]  # [{"type": "cap", "value": 5000000, "currency": "USD"}]
    # Citation chain
    document_id: str
    filename: str
    page: int
    paragraph: int | None
    exact_quote: str
    chunk_id: str
    confidence: float


@dataclass
class ExtractionResult:
    """Result of extracting clauses from a document or set of chunks."""
    document_id: str
    filename: str
    clauses: list[ExtractedClause]
    doc_type: str | None
    parties: list[str]
    effective_date: str | None
    expiration_date: str | None
    governing_law: str | None
    total_value: dict | None  # {"value": ..., "currency": ...}


EXTRACTION_SYSTEM_PROMPT = """You are a senior M&A attorney performing due diligence document review.
Your task is to extract structured clause information from document text.

For each clause you identify, you MUST provide:
1. The exact type of clause (from the taxonomy below)
2. A concise title and summary
3. The full clause text as it appears in the document
4. All parties referenced
5. Obligations, rights, and conditions
6. Any dates and monetary amounts
7. The EXACT quote from the source text that supports your extraction

Clause taxonomy:
- change_of_control: Provisions triggered by ownership changes
- assignment: Restrictions or permissions on contract assignment
- termination: Termination rights, notice periods, termination for cause/convenience
- indemnification: Indemnification obligations, caps, baskets, survival periods
- limitation_of_liability: Liability caps, exclusions, consequential damages waivers
- representations_warranties: Reps and warranties by each party
- covenants: Affirmative and negative covenants
- conditions_precedent: Conditions that must be met before closing
- intellectual_property: IP ownership, licenses, assignments
- confidentiality: NDA terms, exclusions, duration
- non_compete: Non-competition and non-solicitation restrictions
- payment_terms: Payment schedules, milestones, earn-outs
- insurance: Insurance requirements and coverage obligations
- environmental: Environmental representations, remediation obligations
- employment: Employment terms, severance, retention agreements
- dispute_resolution: Arbitration, jurisdiction, governing law
- force_majeure: Force majeure provisions
- data_privacy: Data handling, GDPR compliance, breach notification
- material_adverse_change: MAC/MAE definitions and exceptions
- consent_required: Third-party consents needed for transaction

Return your analysis as valid JSON. Be precise with quotes -- copy them exactly from the source."""


class ClauseExtractor:
    """Extracts structured clauses from documents using Bedrock Claude."""

    def __init__(
        self,
        db: AsyncSession,
        embedding_service: EmbeddingService,
        bedrock_client=None,
        model_id: str | None = None,
    ):
        self.db = db
        self.embedding_service = embedding_service
        self.bedrock = bedrock_client or create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name=settings.aws_region))
        self.model_id = model_id or settings.bedrock_model_id

    async def extract_from_document(
        self,
        document: Document,
        deal_context: DealIsolationContext,
    ) -> ExtractionResult:
        """Extract all clauses from a document by processing its chunks."""
        from sqlalchemy import select

        # Fetch all chunks for this document
        result = await self.db.execute(
            select(Chunk)
            .where(
                Chunk.document_id == document.id,
                Chunk.deal_room_id == deal_context.deal_room_id,
            )
            .order_by(Chunk.chunk_index)
        )
        chunks = list(result.scalars())

        if not chunks:
            return ExtractionResult(
                document_id=document.id,
                filename=document.filename,
                clauses=[],
                doc_type=document.doc_type,
                parties=[],
                effective_date=None,
                expiration_date=None,
                governing_law=None,
                total_value=None,
            )

        all_clauses: list[ExtractedClause] = []

        # Process chunks in batches to stay within context limits
        batch_size = settings.max_extraction_batch_size
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            combined_text = "\n\n---\n\n".join(
                f"[Chunk {c.chunk_index} | Page {c.page_start}-{c.page_end} | "
                f"Section: {c.section_title or 'N/A'}]\n{c.content}"
                for c in batch
            )

            clauses = await self._extract_clauses_from_text(
                combined_text, document, batch
            )
            all_clauses.extend(clauses)

        # Extract document-level metadata
        doc_metadata = await self._extract_document_metadata(
            chunks, document
        )

        return ExtractionResult(
            document_id=document.id,
            filename=document.filename,
            clauses=all_clauses,
            doc_type=document.doc_type or doc_metadata.get("doc_type"),
            parties=doc_metadata.get("parties", []),
            effective_date=doc_metadata.get("effective_date"),
            expiration_date=doc_metadata.get("expiration_date"),
            governing_law=doc_metadata.get("governing_law"),
            total_value=doc_metadata.get("total_value"),
        )

    async def _extract_clauses_from_text(
        self,
        text: str,
        document: Document,
        source_chunks: list[Chunk],
    ) -> list[ExtractedClause]:
        """Use Bedrock Claude to extract clauses from a text segment."""
        user_message = f"""Analyze the following document text and extract all significant legal clauses.

Document: {document.filename}
Document type: {document.doc_type or 'Unknown'}

Text:
---
{text}
---

Return a JSON object with this structure:
{{
  "clauses": [
    {{
      "clause_type": "change_of_control",
      "title": "Change of Control Consent Requirement",
      "summary": "Requires written consent from Licensor for any change of control event",
      "full_text": "The exact clause text copied from the document",
      "parties": ["Licensor", "Licensee"],
      "obligations": ["Licensee must obtain written consent prior to any change of control"],
      "rights": ["Licensor may terminate upon unapproved change of control"],
      "conditions": ["Written consent must be obtained 30 days prior"],
      "dates": [{{"type": "notice_period", "value": "30 days"}}],
      "amounts": [],
      "exact_quote": "A short but precise quote from the text that is the key evidence",
      "page": 5,
      "confidence": 0.95
    }}
  ]
}}

Rules:
- Only extract clauses that are actually present in the text
- The exact_quote must be copied verbatim from the source text
- Page numbers should match the page annotations in the text
- Confidence should reflect your certainty (0.0-1.0)
- Include ALL significant clauses, not just the most obvious ones"""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": EXTRACTION_SYSTEM_PROMPT}],
            inferenceConfig={
                "maxTokens": 4096,
                "temperature": 0.1,  # Low temp for extraction precision
            },
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        # Parse the JSON response
        try:
            # Handle potential markdown code block wrapping
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]

            data = json.loads(response_text)
        except json.JSONDecodeError:
            logger.warning(
                "clause_extraction_json_parse_failed",
                document_id=document.id,
                response_preview=response_text[:200],
            )
            return []

        clauses: list[ExtractedClause] = []
        for clause_data in data.get("clauses", []):
            # Find the best matching source chunk for citation
            page_num = clause_data.get("page", source_chunks[0].page_start)
            matching_chunk = self._find_best_chunk(source_chunks, page_num)

            clauses.append(
                ExtractedClause(
                    clause_type=clause_data.get("clause_type", "unknown"),
                    title=clause_data.get("title", ""),
                    summary=clause_data.get("summary", ""),
                    full_text=clause_data.get("full_text", ""),
                    parties=clause_data.get("parties", []),
                    obligations=clause_data.get("obligations", []),
                    rights=clause_data.get("rights", []),
                    conditions=clause_data.get("conditions", []),
                    dates=clause_data.get("dates", []),
                    amounts=clause_data.get("amounts", []),
                    document_id=document.id,
                    filename=document.filename,
                    page=page_num,
                    paragraph=matching_chunk.paragraph_start if matching_chunk else None,
                    exact_quote=clause_data.get("exact_quote", ""),
                    chunk_id=matching_chunk.id if matching_chunk else "",
                    confidence=clause_data.get("confidence", 0.0),
                )
            )

        logger.info(
            "clauses_extracted",
            document_id=document.id,
            clause_count=len(clauses),
        )
        return clauses

    async def _extract_document_metadata(
        self, chunks: list[Chunk], document: Document
    ) -> dict:
        """Extract document-level metadata (parties, dates, governing law)."""
        # Use the first few chunks which typically contain the preamble
        preamble_text = "\n\n".join(c.content for c in chunks[:3])

        user_message = f"""Extract document-level metadata from this legal document preamble.

Document: {document.filename}

Text:
---
{preamble_text[:4000]}
---

Return JSON:
{{
  "doc_type": "purchase_agreement",
  "parties": ["Acme Corp", "Widget Inc"],
  "effective_date": "2024-01-15",
  "expiration_date": "2029-01-14",
  "governing_law": "State of Delaware",
  "total_value": {{"value": 50000000, "currency": "USD"}}
}}

Use null for any field you cannot determine from the text."""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": "You are a legal document analyst. Extract only what is explicitly stated. Return valid JSON."}],
            inferenceConfig={"maxTokens": 1024, "temperature": 0.0},
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        try:
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]
            return json.loads(response_text)
        except json.JSONDecodeError:
            return {}

    def _find_best_chunk(
        self, chunks: list[Chunk], page_number: int
    ) -> Chunk | None:
        """Find the chunk that best covers a given page number."""
        for chunk in chunks:
            if chunk.page_start <= page_number <= chunk.page_end:
                return chunk
        return chunks[0] if chunks else None

    async def search_and_extract(
        self,
        query: str,
        deal_context: DealIsolationContext,
        clause_types: list[str] | None = None,
        top_k: int = 10,
    ) -> list[ExtractedClause]:
        """Search for relevant chunks and extract specific clause types."""
        # Hybrid search for relevant content
        search_results = await self.embedding_service.search_hybrid(
            query=query,
            deal_context=deal_context,
            top_k=top_k,
        )

        if not search_results:
            return []

        # Build context from search results
        context_text = "\n\n---\n\n".join(
            f"[Document: {r.filename} | Page {r.page_start}-{r.page_end} | "
            f"Section: {r.section_title or 'N/A'} | Score: {r.score:.3f}]\n{r.content}"
            for r in search_results
        )

        type_filter = ""
        if clause_types:
            type_filter = f"\nFocus on these clause types: {', '.join(clause_types)}"

        user_message = f"""Extract clauses from the following search results for the query: "{query}"
{type_filter}

Search Results:
---
{context_text}
---

Return JSON with the same clause structure as before. Only include clauses that are actually
present in the text and directly relevant to the query. Include exact quotes."""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": EXTRACTION_SYSTEM_PROMPT}],
            inferenceConfig={"maxTokens": 4096, "temperature": 0.1},
        )

        response_text = response["output"]["message"]["content"][0]["text"]

        try:
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]
            data = json.loads(response_text)
        except json.JSONDecodeError:
            return []

        # Map results back to search result metadata for citations
        result_lookup = {r.chunk_id: r for r in search_results}

        clauses: list[ExtractedClause] = []
        for clause_data in data.get("clauses", []):
            # Try to match to a source chunk
            best_match = None
            exact_quote = clause_data.get("exact_quote", "")
            for r in search_results:
                if exact_quote and exact_quote[:50] in r.content:
                    best_match = r
                    break

            if not best_match and search_results:
                best_match = search_results[0]

            clauses.append(
                ExtractedClause(
                    clause_type=clause_data.get("clause_type", "unknown"),
                    title=clause_data.get("title", ""),
                    summary=clause_data.get("summary", ""),
                    full_text=clause_data.get("full_text", ""),
                    parties=clause_data.get("parties", []),
                    obligations=clause_data.get("obligations", []),
                    rights=clause_data.get("rights", []),
                    conditions=clause_data.get("conditions", []),
                    dates=clause_data.get("dates", []),
                    amounts=clause_data.get("amounts", []),
                    document_id=best_match.document_id if best_match else "",
                    filename=best_match.filename if best_match else "",
                    page=best_match.page_start if best_match else 0,
                    paragraph=None,
                    exact_quote=exact_quote,
                    chunk_id=best_match.chunk_id if best_match else "",
                    confidence=clause_data.get("confidence", 0.0),
                )
            )

        return clauses
