"""Tests for MCP server handlers -- 17 tests."""

import uuid
import pytest

# Import handlers directly since they use the same service layer
from app.tools.classify_relevance import classify_relevance
from app.tools.detect_privilege import detect_privilege
from app.tools.extract_entities import extract_entities
from app.tools.analyze_thread import analyze_thread
from app.tools.find_similar import find_similar
from app.tools.generate_privilege_log import generate_privilege_log
from app.tools.assess_confidentiality import assess_confidentiality
from app.tools.calculate_tar_metrics import calculate_tar_metrics


class TestMCPClassifyRelevance:
    @pytest.mark.asyncio
    async def test_basic_classification(self):
        result = await classify_relevance(
            document_id=str(uuid.uuid4()),
            text="The contract was breached on March 15.",
            issues=["breach of contract"],
        )
        assert "relevance" in result
        assert "confidence" in result

    @pytest.mark.asyncio
    async def test_empty_text(self):
        result = await classify_relevance(
            document_id=str(uuid.uuid4()),
            text="",
            issues=["fraud"],
        )
        assert result["relevance"] == "not_relevant"

    @pytest.mark.asyncio
    async def test_auto_code_flag(self):
        result = await classify_relevance(
            document_id=str(uuid.uuid4()),
            text="Some text about contracts",
            issues=["contracts"],
        )
        assert "should_auto_code" in result
        assert "needs_manual_review" in result


class TestMCPDetectPrivilege:
    @pytest.mark.asyncio
    async def test_basic_detection(self):
        result = await detect_privilege(
            document_id=str(uuid.uuid4()),
            text="Privileged and confidential attorney-client communication.",
        )
        assert "privilege_code" in result
        assert "confidence" in result

    @pytest.mark.asyncio
    async def test_with_metadata(self):
        result = await detect_privilege(
            document_id=str(uuid.uuid4()),
            text="Legal advice regarding the matter.",
            metadata={"from": "lawyer@lawfirm.com", "to": ["client@corp.com"]},
            attorney_domains=["lawfirm.com"],
        )
        assert "privilege_code" in result


class TestMCPExtractEntities:
    @pytest.mark.asyncio
    async def test_basic_extraction(self):
        result = await extract_entities(
            document_id=str(uuid.uuid4()),
            text="Mr. John Smith at Acme Corp on 03/15/2024 for $1,000,000.",
        )
        assert len(result["entities"]) >= 1
        assert len(result["key_terms"]) >= 0


class TestMCPAnalyzeThread:
    @pytest.mark.asyncio
    async def test_basic_thread(self):
        docs = [
            {"id": str(uuid.uuid4()), "subject": "Test", "from": "a@x.com", "to": ["b@x.com"], "cc": [], "date": "2024-01-01", "message_id": "<1@x>", "in_reply_to": None, "references": [], "text": "hi"},
            {"id": str(uuid.uuid4()), "subject": "Re: Test", "from": "b@x.com", "to": ["a@x.com"], "cc": [], "date": "2024-01-02", "message_id": "<2@x>", "in_reply_to": "<1@x>", "references": ["<1@x>"], "text": "hello"},
        ]
        result = await analyze_thread(documents=docs)
        assert result["total_threads"] >= 1


class TestMCPFindSimilar:
    @pytest.mark.asyncio
    async def test_identical_documents(self):
        text = "the quick brown fox jumps over the lazy dog " * 10
        result = await find_similar(
            source_text=text,
            candidate_texts=[{"id": "doc1", "text": text}],
        )
        assert result["near_duplicates_found"] == 1

    @pytest.mark.asyncio
    async def test_different_documents(self):
        result = await find_similar(
            source_text="legal contract breach " * 10,
            candidate_texts=[{"id": "doc1", "text": "cooking recipe chocolate " * 10}],
        )
        assert result["near_duplicates_found"] == 0

    @pytest.mark.asyncio
    async def test_empty_candidates(self):
        result = await find_similar(
            source_text="some text",
            candidate_texts=[],
        )
        assert result["total_candidates"] == 0

    @pytest.mark.asyncio
    async def test_custom_threshold(self):
        text = "the quick brown fox " * 10
        result = await find_similar(
            source_text=text,
            candidate_texts=[{"id": "doc1", "text": text}],
            threshold=0.99,
        )
        assert result["threshold"] == 0.99


class TestMCPGeneratePrivilegeLog:
    @pytest.mark.asyncio
    async def test_basic_generation(self):
        result = await generate_privilege_log(
            document_id=str(uuid.uuid4()),
            text="Privileged communication.",
            metadata={"from": "lawyer@firm.com", "to": ["client@corp.com"], "subject": "Legal Advice", "date": "2024-01-01"},
            privilege_code="attorney_client",
        )
        assert "privilege_basis" in result
        assert "description" in result
        assert "attorney_client" in result["privilege_basis"]


class TestMCPAssessConfidentiality:
    @pytest.mark.asyncio
    async def test_with_pii(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="SSN: 123-45-6789, Phone: 555-123-4567",
        )
        assert result["pii_count"] >= 2


class TestMCPCalculateTARMetrics:
    @pytest.mark.asyncio
    async def test_basic_calculation(self):
        result = await calculate_tar_metrics(
            total_documents=10000,
            total_reviewed=2000,
            total_relevant_found=500,
        )
        assert result["richness"] == 0.25
        assert "recommendation" in result

    @pytest.mark.asyncio
    async def test_with_elusion(self):
        result = await calculate_tar_metrics(
            total_documents=10000,
            total_reviewed=3000,
            total_relevant_found=600,
            elusion_sample_size=50,
            elusion_relevant_found=2,
        )
        assert result["elusion_rate"] > 0
        assert result["adjusted_recall"] >= 0
