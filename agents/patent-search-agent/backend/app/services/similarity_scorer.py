"""Semantic, structural, and hybrid similarity scoring between patent documents.

Combines embedding-based semantic similarity, claim element structural
overlap, CPC classification tree distance, and citation network proximity.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from .prior_art_searcher import CPCCode

logger = logging.getLogger(__name__)


@dataclass
class PatentDocument:
    """A patent document for similarity comparison."""
    patent_number: str
    title: str = ""
    abstract: str = ""
    claims_text: str = ""
    description_text: str = ""
    cpc_codes: List[str] = field(default_factory=list)
    ipc_codes: List[str] = field(default_factory=list)
    citations_forward: List[str] = field(default_factory=list)
    citations_backward: List[str] = field(default_factory=list)
    claim_elements: List[str] = field(default_factory=list)  # parsed key elements


@dataclass
class SimilarityScores:
    """Composite similarity scores between two patent documents."""
    source_patent: str
    target_patent: str
    semantic_score: float = 0.0
    structural_score: float = 0.0
    classification_score: float = 0.0
    citation_score: float = 0.0
    hybrid_score: float = 0.0
    explanation: str = ""


DEFAULT_WEIGHTS = {
    "semantic": 0.40,
    "structural": 0.25,
    "classification": 0.20,
    "citation": 0.15,
}


class SimilarityScorer:
    """Computes multi-dimensional similarity between patent documents."""

    def __init__(
        self,
        bedrock_client: Optional[Any] = None,
        weights: Optional[Dict[str, float]] = None,
    ):
        self.bedrock_client = bedrock_client
        self.weights = weights or DEFAULT_WEIGHTS.copy()

    # -------------------------------------------------------------------
    # Main scoring
    # -------------------------------------------------------------------
    async def score(
        self,
        source: PatentDocument,
        target: PatentDocument,
    ) -> SimilarityScores:
        """Compute all similarity dimensions between two patent documents."""
        result = SimilarityScores(
            source_patent=source.patent_number,
            target_patent=target.patent_number,
        )

        result.semantic_score = await self.compute_semantic_similarity(source, target)
        result.structural_score = self.compute_structural_similarity(source, target)
        result.classification_score = self.compute_classification_similarity(source, target)
        result.citation_score = self.compute_citation_similarity(source, target)

        result.hybrid_score = self.compute_hybrid_score(
            result.semantic_score,
            result.structural_score,
            result.classification_score,
            result.citation_score,
        )

        result.explanation = self._generate_explanation(result)
        return result

    async def score_batch(
        self,
        source: PatentDocument,
        targets: List[PatentDocument],
    ) -> List[SimilarityScores]:
        """Score a source document against multiple targets."""
        results: List[SimilarityScores] = []
        for target in targets:
            result = await self.score(source, target)
            results.append(result)
        results.sort(key=lambda r: r.hybrid_score, reverse=True)
        return results

    # -------------------------------------------------------------------
    # Semantic similarity (embedding-based)
    # -------------------------------------------------------------------
    async def compute_semantic_similarity(
        self, source: PatentDocument, target: PatentDocument
    ) -> float:
        """Compute semantic similarity using text embeddings."""
        source_text = self._prepare_text_for_embedding(source)
        target_text = self._prepare_text_for_embedding(target)

        if self.bedrock_client:
            try:
                source_embedding = await self._get_embedding(source_text)
                target_embedding = await self._get_embedding(target_text)
                return self._cosine_similarity(source_embedding, target_embedding)
            except Exception as exc:
                logger.error("Embedding computation failed: %s", exc)

        # Fallback: TF-IDF-like word overlap
        return self._word_overlap_similarity(source_text, target_text)

    def _prepare_text_for_embedding(self, doc: PatentDocument) -> str:
        """Prepare document text for embedding generation."""
        parts = []
        if doc.title:
            parts.append(doc.title)
        if doc.abstract:
            parts.append(doc.abstract)
        if doc.claims_text:
            parts.append(doc.claims_text[:2000])
        return " ".join(parts)[:4000]

    async def _get_embedding(self, text: str) -> List[float]:
        """Get embedding vector from Bedrock."""
        import json
        response = self.bedrock_client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            body=json.dumps({"inputText": text}),
        )
        result = json.loads(response["body"].read())
        return result.get("embedding", [])

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0

        dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
        mag_a = math.sqrt(sum(a * a for a in vec_a))
        mag_b = math.sqrt(sum(b * b for b in vec_b))

        if mag_a == 0 or mag_b == 0:
            return 0.0
        return dot_product / (mag_a * mag_b)

    def _word_overlap_similarity(self, text_a: str, text_b: str) -> float:
        """Fallback word overlap similarity (TF-IDF-inspired)."""
        if not text_a or not text_b:
            return 0.0

        stop_words = {
            "the", "a", "an", "of", "in", "to", "for", "and", "or", "is", "are",
            "was", "were", "be", "been", "being", "have", "has", "had", "having",
            "do", "does", "did", "will", "would", "could", "should", "may", "might",
            "shall", "can", "this", "that", "these", "those", "it", "its", "with",
            "from", "by", "at", "on", "as", "not", "but", "which", "said", "wherein",
        }

        words_a = set(text_a.lower().split()) - stop_words
        words_b = set(text_b.lower().split()) - stop_words

        # Filter short words
        words_a = {w for w in words_a if len(w) > 3}
        words_b = {w for w in words_b if len(w) > 3}

        if not words_a or not words_b:
            return 0.0

        intersection = words_a & words_b
        union = words_a | words_b
        jaccard = len(intersection) / len(union)

        # Boost for longer matching terms (more specific)
        specificity_bonus = sum(len(w) for w in intersection) / max(sum(len(w) for w in union), 1)

        return min(1.0, (jaccard + specificity_bonus) / 2)

    # -------------------------------------------------------------------
    # Structural similarity (claim element overlap)
    # -------------------------------------------------------------------
    def compute_structural_similarity(
        self, source: PatentDocument, target: PatentDocument
    ) -> float:
        """Compute structural similarity based on claim element overlap."""
        source_elements = source.claim_elements or self._extract_elements(source.claims_text)
        target_elements = target.claim_elements or self._extract_elements(target.claims_text)

        if not source_elements or not target_elements:
            # Fallback to text comparison
            return self._word_overlap_similarity(source.claims_text, target.claims_text) * 0.8

        # Element-by-element matching
        matched = 0
        total = len(source_elements)

        for s_elem in source_elements:
            best_match = 0.0
            for t_elem in target_elements:
                overlap = self._element_match_score(s_elem, t_elem)
                best_match = max(best_match, overlap)
            if best_match > 0.5:
                matched += best_match

        return matched / max(total, 1)

    def _extract_elements(self, claims_text: str) -> List[str]:
        """Extract claim elements from claims text."""
        if not claims_text:
            return []
        # Split by semicolons and newlines
        parts = claims_text.replace(";", "\n").split("\n")
        elements = [p.strip() for p in parts if len(p.strip()) > 10]
        return elements[:50]

    def _element_match_score(self, element_a: str, element_b: str) -> float:
        """Score how well two claim elements match."""
        words_a = set(element_a.lower().split())
        words_b = set(element_b.lower().split())
        stop = {"the", "a", "an", "of", "in", "to", "for", "and", "or", "said", "wherein"}
        words_a -= stop
        words_b -= stop

        if not words_a or not words_b:
            return 0.0
        return len(words_a & words_b) / max(len(words_a | words_b), 1)

    # -------------------------------------------------------------------
    # Classification similarity (CPC tree distance)
    # -------------------------------------------------------------------
    def compute_classification_similarity(
        self, source: PatentDocument, target: PatentDocument
    ) -> float:
        """Compute similarity based on CPC classification tree distance."""
        if not source.cpc_codes or not target.cpc_codes:
            return 0.0

        best_similarities: List[float] = []
        for s_code_str in source.cpc_codes:
            s_code = CPCCode(s_code_str)
            best = 0.0
            for t_code_str in target.cpc_codes:
                t_code = CPCCode(t_code_str)
                distance = s_code.hierarchy_distance(t_code)
                similarity = 1.0 - distance
                best = max(best, similarity)
            best_similarities.append(best)

        return sum(best_similarities) / max(len(best_similarities), 1)

    # -------------------------------------------------------------------
    # Citation similarity (shared citation networks)
    # -------------------------------------------------------------------
    def compute_citation_similarity(
        self, source: PatentDocument, target: PatentDocument
    ) -> float:
        """Compute similarity based on shared citation networks."""
        # Combine forward and backward citations
        source_citations = set(source.citations_forward + source.citations_backward)
        target_citations = set(target.citations_forward + target.citations_backward)

        if not source_citations and not target_citations:
            return 0.0

        # Direct citation
        if source.patent_number in target_citations or target.patent_number in source_citations:
            return 0.9

        # Shared citations (bibliographic coupling / co-citation)
        if not source_citations or not target_citations:
            return 0.0

        shared = source_citations & target_citations
        union = source_citations | target_citations

        jaccard = len(shared) / max(len(union), 1)

        # Boost for direct relationships
        return min(1.0, jaccard * 2)  # Scale up since citation overlap tends to be sparse

    # -------------------------------------------------------------------
    # Hybrid score
    # -------------------------------------------------------------------
    def compute_hybrid_score(
        self,
        semantic: float,
        structural: float,
        classification: float,
        citation: float,
    ) -> float:
        """Compute weighted hybrid similarity score."""
        return (
            self.weights["semantic"] * semantic
            + self.weights["structural"] * structural
            + self.weights["classification"] * classification
            + self.weights["citation"] * citation
        )

    def set_weights(self, weights: Dict[str, float]) -> None:
        """Update scoring weights (must sum to approximately 1.0)."""
        total = sum(weights.values())
        if abs(total - 1.0) > 0.01:
            # Normalize
            for key in weights:
                weights[key] /= total
        self.weights = weights

    # -------------------------------------------------------------------
    # Explanation generation
    # -------------------------------------------------------------------
    def _generate_explanation(self, scores: SimilarityScores) -> str:
        """Generate human-readable explanation of similarity scores."""
        parts: List[str] = []

        if scores.semantic_score > 0.7:
            parts.append("highly similar technical content")
        elif scores.semantic_score > 0.4:
            parts.append("moderately similar technical content")
        elif scores.semantic_score > 0.2:
            parts.append("somewhat related technical content")
        else:
            parts.append("dissimilar technical content")

        if scores.structural_score > 0.6:
            parts.append("significant claim element overlap")
        elif scores.structural_score > 0.3:
            parts.append("partial claim element overlap")

        if scores.classification_score > 0.8:
            parts.append("same technology classification")
        elif scores.classification_score > 0.5:
            parts.append("related technology classification")

        if scores.citation_score > 0.5:
            parts.append("strong citation network connection")
        elif scores.citation_score > 0.2:
            parts.append("some citation overlap")

        return f"Hybrid score {scores.hybrid_score:.3f}: " + "; ".join(parts) + "."

    # -------------------------------------------------------------------
    # Clustering support
    # -------------------------------------------------------------------
    async def find_most_similar(
        self,
        query: PatentDocument,
        corpus: List[PatentDocument],
        top_k: int = 10,
        threshold: float = 0.0,
    ) -> List[SimilarityScores]:
        """Find the most similar documents from a corpus."""
        results = await self.score_batch(query, corpus)
        return [r for r in results if r.hybrid_score >= threshold][:top_k]

    async def compute_similarity_matrix(
        self, documents: List[PatentDocument]
    ) -> List[List[float]]:
        """Compute pairwise similarity matrix for clustering."""
        n = len(documents)
        matrix = [[0.0] * n for _ in range(n)]

        for i in range(n):
            matrix[i][i] = 1.0
            for j in range(i + 1, n):
                scores = await self.score(documents[i], documents[j])
                matrix[i][j] = scores.hybrid_score
                matrix[j][i] = scores.hybrid_score

        return matrix
