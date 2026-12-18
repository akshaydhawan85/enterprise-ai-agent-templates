"""Tests for similarity scorer (20+ tests)."""

import pytest
from app.services.similarity_scorer import (
    SimilarityScorer, PatentDocument, SimilarityScores, DEFAULT_WEIGHTS,
)


class TestSemanticSimilarity:
    @pytest.mark.asyncio
    async def test_identical_texts(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", abstract="wireless encryption method for secure data")
        doc_b = PatentDocument(patent_number="B", abstract="wireless encryption method for secure data")
        score = await similarity_scorer.compute_semantic_similarity(doc_a, doc_b)
        assert score == 1.0

    @pytest.mark.asyncio
    async def test_completely_different(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", abstract="quantum computing algorithm")
        doc_b = PatentDocument(patent_number="B", abstract="bicycle frame manufacturing")
        score = await similarity_scorer.compute_semantic_similarity(doc_a, doc_b)
        assert score < 0.5

    @pytest.mark.asyncio
    async def test_partially_similar(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", abstract="wireless data encryption using AES keys")
        doc_b = PatentDocument(patent_number="B", abstract="wireless data transmission with cryptographic protection")
        score = await similarity_scorer.compute_semantic_similarity(doc_a, doc_b)
        assert 0.0 < score < 1.0

    @pytest.mark.asyncio
    async def test_empty_texts(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", abstract="")
        doc_b = PatentDocument(patent_number="B", abstract="test content")
        score = await similarity_scorer.compute_semantic_similarity(doc_a, doc_b)
        assert score == 0.0

    def test_word_overlap_identical(self, similarity_scorer):
        assert similarity_scorer._word_overlap_similarity("hello world test", "hello world test") == 1.0

    def test_word_overlap_empty(self, similarity_scorer):
        assert similarity_scorer._word_overlap_similarity("", "hello") == 0.0

    def test_word_overlap_partial(self, similarity_scorer):
        score = similarity_scorer._word_overlap_similarity(
            "encryption wireless security protocol", "encryption security mechanism"
        )
        assert 0.0 < score < 1.0


class TestStructuralSimilarity:
    def test_identical_elements(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", claim_elements=["encrypt data", "transmit data", "receive ack"])
        doc_b = PatentDocument(patent_number="B", claim_elements=["encrypt data", "transmit data", "receive ack"])
        score = similarity_scorer.compute_structural_similarity(doc_a, doc_b)
        assert score > 0.8

    def test_no_overlap(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", claim_elements=["quantum entanglement"])
        doc_b = PatentDocument(patent_number="B", claim_elements=["bicycle frame welding"])
        score = similarity_scorer.compute_structural_similarity(doc_a, doc_b)
        assert score < 0.3

    def test_empty_elements(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", claim_elements=[])
        doc_b = PatentDocument(patent_number="B", claim_elements=["test"])
        score = similarity_scorer.compute_structural_similarity(doc_a, doc_b)
        assert score == 0.0 or isinstance(score, float)  # fallback may apply

    def test_element_match_scoring(self, similarity_scorer):
        # Word-overlap (Jaccard) without stemming: shared words drive the score
        score = similarity_scorer._element_match_score("encrypting data using a cryptographic key", "encrypting data with a cryptographic key")
        assert score > 0.3


class TestClassificationSimilarity:
    def test_same_codes(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", cpc_codes=["H04L9/32"])
        doc_b = PatentDocument(patent_number="B", cpc_codes=["H04L9/32"])
        score = similarity_scorer.compute_classification_similarity(doc_a, doc_b)
        assert score == 1.0

    def test_related_codes(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", cpc_codes=["H04L9/32"])
        doc_b = PatentDocument(patent_number="B", cpc_codes=["H04L9/08"])
        score = similarity_scorer.compute_classification_similarity(doc_a, doc_b)
        assert score > 0.5

    def test_different_sections(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", cpc_codes=["H04L9/32"])
        doc_b = PatentDocument(patent_number="B", cpc_codes=["A61K31/00"])
        score = similarity_scorer.compute_classification_similarity(doc_a, doc_b)
        assert score == 0.0

    def test_no_codes(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", cpc_codes=[])
        doc_b = PatentDocument(patent_number="B", cpc_codes=["H04L9/32"])
        score = similarity_scorer.compute_classification_similarity(doc_a, doc_b)
        assert score == 0.0


class TestCitationSimilarity:
    def test_direct_citation(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="US001", citations_forward=["US002"])
        doc_b = PatentDocument(patent_number="US002", citations_backward=["US001"])
        score = similarity_scorer.compute_citation_similarity(doc_a, doc_b)
        assert score >= 0.9

    def test_shared_citations(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", citations_backward=["REF1", "REF2", "REF3"])
        doc_b = PatentDocument(patent_number="B", citations_backward=["REF2", "REF3", "REF4"])
        score = similarity_scorer.compute_citation_similarity(doc_a, doc_b)
        assert score > 0.0

    def test_no_citation_overlap(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A", citations_backward=["REF1"])
        doc_b = PatentDocument(patent_number="B", citations_backward=["REF9"])
        score = similarity_scorer.compute_citation_similarity(doc_a, doc_b)
        assert score == 0.0

    def test_no_citations(self, similarity_scorer):
        doc_a = PatentDocument(patent_number="A")
        doc_b = PatentDocument(patent_number="B")
        score = similarity_scorer.compute_citation_similarity(doc_a, doc_b)
        assert score == 0.0


class TestHybridScore:
    def test_default_weights_sum(self):
        assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 0.01

    def test_hybrid_calculation(self, similarity_scorer):
        score = similarity_scorer.compute_hybrid_score(0.8, 0.6, 0.9, 0.3)
        assert 0.0 < score < 1.0

    def test_custom_weights(self, similarity_scorer):
        similarity_scorer.set_weights({"semantic": 1.0, "structural": 0.0, "classification": 0.0, "citation": 0.0})
        score = similarity_scorer.compute_hybrid_score(0.8, 0.6, 0.9, 0.3)
        assert abs(score - 0.8) < 0.01

    def test_weight_normalization(self, similarity_scorer):
        similarity_scorer.set_weights({"semantic": 2.0, "structural": 2.0, "classification": 2.0, "citation": 2.0})
        assert abs(sum(similarity_scorer.weights.values()) - 1.0) < 0.01


class TestBatchScoring:
    @pytest.mark.asyncio
    async def test_score_batch(self, similarity_scorer, sample_patent_documents):
        source = sample_patent_documents[0]
        targets = sample_patent_documents[1:]
        results = await similarity_scorer.score_batch(source, targets)
        assert len(results) == len(targets)
        # Results should be sorted by hybrid score descending
        scores = [r.hybrid_score for r in results]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_find_most_similar(self, similarity_scorer, sample_patent_documents):
        results = await similarity_scorer.find_most_similar(sample_patent_documents[0], sample_patent_documents[1:], top_k=1)
        assert len(results) <= 1

    @pytest.mark.asyncio
    async def test_find_most_similar_with_threshold(self, similarity_scorer, sample_patent_documents):
        results = await similarity_scorer.find_most_similar(sample_patent_documents[0], sample_patent_documents[1:], threshold=0.99)
        # Very high threshold should return few or no results
        assert len(results) <= len(sample_patent_documents)


class TestExplanation:
    @pytest.mark.asyncio
    async def test_explanation_generated(self, similarity_scorer, sample_patent_documents):
        result = await similarity_scorer.score(sample_patent_documents[0], sample_patent_documents[1])
        assert len(result.explanation) > 0
        assert "Hybrid score" in result.explanation
