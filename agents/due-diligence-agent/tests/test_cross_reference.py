"""
Tests for analysis/cross_reference.py -- 5 standard cross-document checks.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from analysis.cross_reference import (
    CROSS_REFERENCE_CHECKS,
    CrossReference,
    CrossReferenceEngine,
)
from auth.deal_isolation import DealIsolationContext
from models.schemas import (
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)
from pipeline.embeddings import EmbeddingService
from tests.conftest import (
    bedrock_json_response,
    make_deal_room,
    make_finding,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def deal_context():
    deal = make_deal_room()  # deal ids are UUID columns, so use a real UUID
    return DealIsolationContext(deal)


@pytest.fixture
def mock_embedding_service():
    svc = AsyncMock(spec=EmbeddingService)
    svc.search_hybrid.return_value = [
        MagicMock(
            chunk_id="chunk-a1",
            document_id="doc-a1",
            filename="Contract.pdf",
            content="Annual fee of $2,000,000 payable quarterly.",
            page_start=15,
            page_end=15,
            section_title="Payment Terms",
            score=0.82,
        ),
    ]
    return svc


@pytest.fixture
def engine(db_session, mock_embedding_service, mock_bedrock):
    return CrossReferenceEngine(
        db=db_session,
        embedding_service=mock_embedding_service,
        bedrock_client=mock_bedrock,
    )


# ---------------------------------------------------------------------------
# Check configuration
# ---------------------------------------------------------------------------

class TestCrossReferenceChecks:
    def test_five_standard_checks_defined(self):
        assert len(CROSS_REFERENCE_CHECKS) == 5

    def test_check_names(self):
        names = {c["name"] for c in CROSS_REFERENCE_CHECKS}
        expected = {
            "contract_vs_financial",
            "litigation_vs_reserves",
            "ip_schedule_vs_assignments",
            "insurance_vs_risks",
            "employment_vs_disclosures",
        }
        assert names == expected

    def test_each_check_has_queries(self):
        for check in CROSS_REFERENCE_CHECKS:
            assert len(check["search_queries_a"]) > 0
            assert len(check["search_queries_b"]) > 0

    def test_each_check_has_prompt(self):
        for check in CROSS_REFERENCE_CHECKS:
            assert "prompt" in check
            assert len(check["prompt"]) > 50

    def test_contract_vs_financial_doc_types(self):
        check = next(c for c in CROSS_REFERENCE_CHECKS if c["name"] == "contract_vs_financial")
        assert check["doc_type_a"] == "contract"
        assert check["doc_type_b"] == "financial_statement"


# ---------------------------------------------------------------------------
# Cross-reference analysis
# ---------------------------------------------------------------------------

class TestCrossReferenceAnalysis:
    @pytest.mark.asyncio
    async def test_run_single_check(self, engine, mock_bedrock, deal_context):
        mock_bedrock.converse.return_value = bedrock_json_response({
            "cross_references": [
                {
                    "title": "Unaccrued Contract Obligation",
                    "description": "$2M annual fee not reflected in accrued liabilities.",
                    "relationship": "unsupported",
                    "severity": "high",
                    "evidence_pairs": [
                        {
                            "document_a": {
                                "filename": "Contract.pdf",
                                "page": 15,
                                "quote": "Annual fee of $2,000,000",
                            },
                            "document_b": {
                                "filename": "Financials_2024.pdf",
                                "page": 42,
                                "quote": "No material accrued liabilities",
                            },
                            "inconsistency": "Contract fee not accrued",
                        }
                    ],
                    "financial_impact_low": 2_000_000,
                    "financial_impact_high": 2_000_000,
                    "recommended_action": "Request updated financial schedules.",
                }
            ]
        })

        check = CROSS_REFERENCE_CHECKS[0]  # contract_vs_financial
        refs = await engine._run_check(check, deal_context)

        assert len(refs) == 1
        assert refs[0].relationship == "unsupported"
        assert refs[0].severity == FindingSeverity.HIGH
        assert len(refs[0].evidence_pairs) == 1

    @pytest.mark.asyncio
    async def test_run_all_checks(self, engine, mock_bedrock, deal_context, db_session):
        mock_bedrock.converse.return_value = bedrock_json_response({"cross_references": []})

        refs = await engine.run_all_checks(deal_context)

        # Should have run all 5 checks + finding cross-reference
        assert isinstance(refs, list)

    @pytest.mark.asyncio
    async def test_empty_results_produces_no_refs(self, engine, deal_context, mock_embedding_service):
        mock_embedding_service.search_hybrid.return_value = []

        check = CROSS_REFERENCE_CHECKS[0]
        refs = await engine._run_check(check, deal_context)
        assert refs == []

    @pytest.mark.asyncio
    async def test_malformed_json_handled(self, engine, mock_bedrock, deal_context):
        mock_bedrock.converse.return_value = {
            "output": {"message": {"content": [{"text": "not json"}]}},
            "stopReason": "end_turn",
        }

        check = CROSS_REFERENCE_CHECKS[0]
        refs = await engine._run_check(check, deal_context)
        assert refs == []

    @pytest.mark.asyncio
    async def test_relationship_types_mapping(self, engine, mock_bedrock, deal_context):
        for relationship in ["contradicts", "unsupported", "gap", "inconsistent"]:
            mock_bedrock.converse.return_value = bedrock_json_response({
                "cross_references": [{
                    "title": f"Test {relationship}",
                    "description": "Test",
                    "relationship": relationship,
                    "severity": "medium",
                    "evidence_pairs": [],
                }]
            })

            refs = await engine._run_check(CROSS_REFERENCE_CHECKS[0], deal_context)
            assert refs[0].relationship == relationship


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDeduplication:
    def test_deduplicate_results(self, engine):
        results = [
            MagicMock(chunk_id="c1"),
            MagicMock(chunk_id="c2"),
            MagicMock(chunk_id="c1"),  # duplicate
            MagicMock(chunk_id="c3"),
        ]
        deduped = engine._deduplicate_results(results)
        assert len(deduped) == 3
        assert [r.chunk_id for r in deduped] == ["c1", "c2", "c3"]


# ---------------------------------------------------------------------------
# Finding creation from cross-references
# ---------------------------------------------------------------------------

class TestCreateFindingsFromCrossRefs:
    @pytest.mark.asyncio
    async def test_creates_findings_with_citations(self, engine, deal_context, db_session):
        refs = [
            CrossReference(
                title="Unaccrued Obligation",
                description="$2M not accrued.",
                relationship="unsupported",
                severity=FindingSeverity.HIGH,
                source_findings=[],
                evidence_pairs=[
                    {
                        "document_a": {"filename": "Contract.pdf", "page": 15, "quote": "$2M annual fee"},
                        "document_b": {"filename": "Financials.pdf", "page": 42, "quote": "No accrual"},
                    }
                ],
                financial_impact_low=2_000_000,
                financial_impact_high=2_000_000,
                recommended_action="Update accruals.",
            ),
        ]

        findings = await engine.create_findings_from_cross_refs(refs, deal_context)

        assert len(findings) == 1
        f = findings[0]
        assert f.title.startswith("[Cross-Ref]")
        assert f.status == FindingStatus.DRAFT
        assert len(f.citations) == 2  # One from each side of the evidence pair
        assert f.financial_impact_high == 2_000_000

    @pytest.mark.asyncio
    async def test_empty_refs_creates_nothing(self, engine, deal_context):
        findings = await engine.create_findings_from_cross_refs([], deal_context)
        assert findings == []
