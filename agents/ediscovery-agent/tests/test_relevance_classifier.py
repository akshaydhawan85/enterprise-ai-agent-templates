"""Tests for relevance_classifier.py -- 28 tests."""

import uuid
import pytest

from app.services.relevance_classifier import (
    ClassificationConfig,
    RelevanceClassifier,
    RelevanceResult,
)


@pytest.fixture
def classifier():
    config = ClassificationConfig(
        issues=["breach of contract", "fraud", "IP theft"],
        high_confidence_threshold=0.85,
        low_confidence_threshold=0.50,
    )
    return RelevanceClassifier(config=config)


class TestClassificationConfig:
    def test_default_config(self):
        c = ClassificationConfig()
        assert c.high_confidence_threshold == 0.85
        assert c.low_confidence_threshold == 0.50
        assert "destroy" in c.hot_document_keywords

    def test_custom_issues(self):
        c = ClassificationConfig(issues=["antitrust"])
        assert "antitrust" in c.issues

    def test_custom_thresholds(self):
        c = ClassificationConfig(high_confidence_threshold=0.9)
        assert c.high_confidence_threshold == 0.9


class TestRelevanceResult:
    def test_default_result(self):
        r = RelevanceResult(document_id=uuid.uuid4(), relevance="relevant", confidence=0.8)
        assert r.issues == []
        assert r.is_hot is False

    def test_hot_result(self):
        r = RelevanceResult(document_id=uuid.uuid4(), relevance="hot", confidence=0.95, is_hot=True)
        assert r.is_hot is True


class TestRelevanceClassifier:
    @pytest.mark.asyncio
    async def test_classify_empty_document(self, classifier, document_id):
        result = await classifier.classify_document(document_id, "", issues=["fraud"])
        assert result.relevance == "not_relevant"
        assert result.confidence > 0.9

    @pytest.mark.asyncio
    async def test_classify_whitespace_document(self, classifier, document_id):
        result = await classifier.classify_document(document_id, "   \n  \t  ", issues=["fraud"])
        assert result.relevance == "not_relevant"

    @pytest.mark.asyncio
    async def test_classify_returns_result_type(self, classifier, document_id):
        result = await classifier.classify_document(document_id, "Some contract breach discussion", issues=["breach of contract"])
        assert isinstance(result, RelevanceResult)
        assert result.document_id == document_id

    @pytest.mark.asyncio
    async def test_classify_with_metadata(self, classifier, document_id, email_metadata):
        result = await classifier.classify_document(
            document_id, "Discussing the contract terms", issues=["breach of contract"], metadata=email_metadata
        )
        assert result.relevance in ("relevant", "not_relevant", "further_review", "hot")

    @pytest.mark.asyncio
    async def test_classify_batch(self, classifier):
        docs = [
            {"id": uuid.uuid4(), "text": "Contract was breached on March 1st"},
            {"id": uuid.uuid4(), "text": "Recipe for chocolate cake"},
        ]
        results = await classifier.classify_batch(docs, issues=["breach of contract"])
        assert len(results) == 2

    def test_compute_issue_relevance_match(self, classifier):
        score, terms = classifier.compute_issue_relevance(
            "The breach of contract occurred on March 15", "breach of contract"
        )
        assert score > 0.0
        assert "breach of contract" in terms

    def test_compute_issue_relevance_no_match(self, classifier):
        score, terms = classifier.compute_issue_relevance(
            "This is about cooking recipes", "breach of contract"
        )
        assert score == 0.0
        assert terms == []

    def test_compute_issue_relevance_with_keywords(self, classifier):
        score, terms = classifier.compute_issue_relevance(
            "The damages exceeded the agreement terms", "breach of contract", keywords=["damages", "agreement"]
        )
        assert score > 0.0

    def test_compute_issue_relevance_empty_text(self, classifier):
        score, terms = classifier.compute_issue_relevance("", "fraud")
        assert score == 0.0

    def test_extract_key_passages(self, classifier):
        text = "First sentence. The breach of contract was clear. Another sentence. The fraud was evident."
        passages = classifier.extract_key_passages(text, ["breach of contract", "fraud"])
        assert len(passages) > 0
        assert any("breach" in p["text"].lower() for p in passages)

    def test_extract_key_passages_no_match(self, classifier):
        passages = classifier.extract_key_passages("Nothing relevant here.", ["fraud"])
        assert len(passages) == 0

    def test_extract_key_passages_max_limit(self, classifier):
        text = ". ".join([f"breach of contract issue number {i}" for i in range(20)])
        passages = classifier.extract_key_passages(text, ["breach of contract"], max_passages=3)
        assert len(passages) <= 3

    def test_hot_document_detection(self, classifier):
        text = "Please destroy all records of this transaction. Cover up the evidence."
        is_hot, passages = classifier._check_hot_indicators(text)
        assert is_hot is True
        assert len(passages) >= 1

    def test_hot_document_no_indicators(self, classifier):
        text = "Regular business meeting notes about quarterly planning."
        is_hot, passages = classifier._check_hot_indicators(text)
        assert is_hot is False

    def test_hot_document_off_the_record(self, classifier):
        text = "This is off the record, but the product has safety issues."
        is_hot, passages = classifier._check_hot_indicators(text)
        assert is_hot is True

    def test_should_auto_code_high_confidence(self, classifier):
        assert classifier.should_auto_code(0.90) is True

    def test_should_auto_code_low_confidence(self, classifier):
        assert classifier.should_auto_code(0.60) is False

    def test_needs_manual_review_low(self, classifier):
        assert classifier.needs_manual_review(0.30) is True

    def test_needs_manual_review_high(self, classifier):
        assert classifier.needs_manual_review(0.80) is False

    def test_concept_clusters_empty(self, classifier):
        clusters = classifier.compute_concept_clusters([])
        assert clusters == {}

    def test_concept_clusters_single(self, classifier):
        docs = [{"id": uuid.uuid4(), "text": "contract breach damages"}]
        clusters = classifier.compute_concept_clusters(docs)
        assert len(clusters) >= 1

    def test_concept_clusters_multiple(self, classifier):
        docs = [
            {"id": uuid.uuid4(), "text": "contract breach damages lawsuit " * 10},
            {"id": uuid.uuid4(), "text": "contract breach damages lawsuit " * 10},
            {"id": uuid.uuid4(), "text": "cooking recipe chocolate cake flour " * 10},
        ]
        clusters = classifier.compute_concept_clusters(docs, num_clusters=5)
        assert len(clusters) >= 1

    def test_parse_classification_response_valid(self, classifier, document_id):
        response = '{"relevance": "relevant", "confidence": 0.88, "issues": ["fraud"], "key_passages": ["important"], "explanation": "test"}'
        result = classifier._parse_classification_response(response, document_id)
        assert result.relevance == "relevant"
        assert result.confidence == 0.88
        assert "fraud" in result.issues

    def test_parse_classification_response_invalid(self, classifier, document_id):
        result = classifier._parse_classification_response("not json at all", document_id)
        assert result.relevance == "further_review"
        assert result.confidence == 0.0

    def test_parse_classification_response_embedded_json(self, classifier, document_id):
        response = 'Here is my analysis:\n{"relevance": "not_relevant", "confidence": 0.92, "issues": [], "key_passages": [], "explanation": "not relevant"}\n'
        result = classifier._parse_classification_response(response, document_id)
        assert result.relevance == "not_relevant"

    def test_employment_scenario(self, classifier, document_id, employment_email):
        is_hot, _ = classifier._check_hot_indicators(employment_email)
        # "do not forward" and "confidential" should trigger
        assert is_hot is True

    def test_securities_scenario(self, classifier, document_id, securities_email):
        is_hot, _ = classifier._check_hot_indicators(securities_email)
        # "confidential" should trigger
        assert is_hot is True
