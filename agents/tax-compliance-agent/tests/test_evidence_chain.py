"""Tests for evidence chain assembly and integrity verification (evidence/chain.py)."""

from __future__ import annotations

import hashlib
import json
import uuid

import pytest
import pytest_asyncio

from evidence.chain import EvidenceChain
from models.schemas import (
    AuthorityCitation,
    AuthorityType,
    EvidenceDocument,
    EvidenceLink,
    RiskLevel,
    TaxPosition,
    TaxType,
    Workpaper,
    WorkpaperStatus,
)


@pytest.fixture
def chain() -> EvidenceChain:
    return EvidenceChain()


# ---------------------------------------------------------------------------
# Chain hash computation
# ---------------------------------------------------------------------------
class TestChainHash:
    def test_deterministic_hash(self, chain: EvidenceChain):
        data = {"a": 1, "b": "hello", "c": [1, 2]}
        h1 = chain._compute_chain_hash(data)
        h2 = chain._compute_chain_hash(data)
        assert h1 == h2
        assert len(h1) == 64  # SHA-256 hex

    def test_different_data_different_hash(self, chain: EvidenceChain):
        h1 = chain._compute_chain_hash({"value": 1})
        h2 = chain._compute_chain_hash({"value": 2})
        assert h1 != h2

    def test_canonical_json_sort_keys(self, chain: EvidenceChain):
        h1 = chain._compute_chain_hash({"b": 2, "a": 1})
        h2 = chain._compute_chain_hash({"a": 1, "b": 2})
        assert h1 == h2  # sort_keys=True makes order irrelevant


# ---------------------------------------------------------------------------
# Completeness validation
# ---------------------------------------------------------------------------
class TestCompleteness:
    def test_complete_with_citations(self, chain: EvidenceChain):
        citations = [{"authority_type": "statute", "citation_ref": "IRC 11(b)", "title": "Rate"}]
        assert chain._validate_completeness(citations, []) is True

    def test_incomplete_without_citations(self, chain: EvidenceChain):
        assert chain._validate_completeness([], []) is False

    def test_completeness_report_no_citations(self, chain: EvidenceChain):
        report = chain._completeness_report([], [])
        assert report["has_citations"] is False
        assert len(report["issues"]) > 0
        assert "No authority citations" in report["issues"][0]

    def test_completeness_report_no_statute(self, chain: EvidenceChain):
        citations = [{"authority_type": "regulation", "citation_ref": "Treas. Reg. 1.482"}]
        report = chain._completeness_report(citations, [])
        assert any("statutory" in issue.lower() for issue in report["issues"])

    def test_completeness_report_full(self, chain: EvidenceChain):
        citations = [{"authority_type": "statute", "citation_ref": "IRC 11(b)"}]
        docs = [
            {"link_type": "supporting", "file_hash_sha256": "abc"},
            {"link_type": "calculation", "file_hash_sha256": "def"},
            {"link_type": "authority", "file_hash_sha256": "ghi"},
        ]
        report = chain._completeness_report(citations, docs)
        assert report["is_complete"] is True
        assert report["has_supporting_documents"] is True
        assert report["has_calculation_documents"] is True
        assert report["has_authority_documents"] is True

    def test_document_categorization(self, chain: EvidenceChain):
        docs = [
            {"link_type": "supporting"},
            {"link_type": "supporting"},
            {"link_type": "calculation"},
        ]
        report = chain._completeness_report(
            [{"authority_type": "statute", "citation_ref": "X"}], docs
        )
        assert report["total_documents"] == 3
        assert report["has_authority_documents"] is False


# ---------------------------------------------------------------------------
# Database integration (using in-memory SQLite)
# ---------------------------------------------------------------------------
class TestChainDatabaseIntegration:
    @pytest.mark.asyncio
    async def test_get_chain_not_found(self, chain: EvidenceChain, db_session):
        result = await chain.get_chain(db_session, uuid.uuid4())
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_chain_with_position(
        self, chain: EvidenceChain, db_session, make_workpaper, make_tax_position, make_citation
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos = make_tax_position(wp.id)
        db_session.add(pos)
        await db_session.flush()

        cit = make_citation(pos.id)
        db_session.add(cit)
        await db_session.flush()

        result = await chain.get_chain(db_session, pos.id)
        assert "error" not in result
        assert result["tax_position_id"] == str(pos.id)
        assert len(result["citations"]) == 1
        assert result["chain_complete"] is True
        assert len(result["chain_hash"]) == 64

    @pytest.mark.asyncio
    async def test_verify_chain_integrity_valid(
        self, chain: EvidenceChain, db_session, make_workpaper, make_tax_position, make_citation
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos = make_tax_position(wp.id)
        db_session.add(pos)
        await db_session.flush()

        cit = make_citation(pos.id)
        db_session.add(cit)
        await db_session.flush()

        # Get the chain hash
        chain_data = await chain.get_chain(db_session, pos.id)
        expected_hash = chain_data["chain_hash"]

        # Verify
        result = await chain.verify_chain_integrity(db_session, pos.id, expected_hash)
        assert result["integrity_valid"] is True

    @pytest.mark.asyncio
    async def test_verify_chain_integrity_invalid(
        self, chain: EvidenceChain, db_session, make_workpaper, make_tax_position, make_citation
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos = make_tax_position(wp.id)
        db_session.add(pos)
        await db_session.flush()

        cit = make_citation(pos.id)
        db_session.add(cit)
        await db_session.flush()

        result = await chain.verify_chain_integrity(db_session, pos.id, "wrong_hash")
        assert result["integrity_valid"] is False
        assert "INTEGRITY FAILURE" in result["note"]

    @pytest.mark.asyncio
    async def test_batch_validate_workpaper(
        self, chain: EvidenceChain, db_session, make_workpaper, make_tax_position, make_citation
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos1 = make_tax_position(wp.id)
        pos2 = make_tax_position(wp.id, description="Second position")
        db_session.add_all([pos1, pos2])
        await db_session.flush()

        # Only pos1 has a citation
        cit = make_citation(pos1.id)
        db_session.add(cit)
        await db_session.flush()

        result = await chain.batch_validate(db_session, wp.id)
        assert result["total_positions"] == 2
        assert result["complete_chains"] == 1
        assert result["incomplete_chains"] == 1
        assert result["all_chains_complete"] is False

    @pytest.mark.asyncio
    async def test_batch_validate_empty_workpaper(self, chain: EvidenceChain, db_session):
        result = await chain.batch_validate(db_session, uuid.uuid4())
        assert result["total_positions"] == 0


# ---------------------------------------------------------------------------
# Chain with evidence documents
# ---------------------------------------------------------------------------
class TestChainWithDocuments:
    @pytest.mark.asyncio
    async def test_chain_includes_documents(
        self,
        chain: EvidenceChain,
        db_session,
        make_workpaper,
        make_tax_position,
        make_citation,
        make_evidence_document,
        make_evidence_link,
    ):
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos = make_tax_position(wp.id)
        db_session.add(pos)
        await db_session.flush()

        cit = make_citation(pos.id)
        db_session.add(cit)
        await db_session.flush()

        doc = make_evidence_document()
        db_session.add(doc)
        await db_session.flush()

        link = make_evidence_link(pos.id, doc.id)
        db_session.add(link)
        await db_session.flush()

        result = await chain.get_chain(db_session, pos.id)
        assert len(result["supporting_documents"]) == 1
        assert result["supporting_documents"][0]["filename"] == "trial_balance.xlsx"
