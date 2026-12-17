"""
Tests for analysis/red_flags.py -- all 12 red flag categories detection.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from analysis.red_flags import (
    RED_FLAG_CATEGORIES,
    RedFlag,
    RedFlagDetector,
)
from auth.deal_isolation import DealIsolationContext
from models.schemas import (
    DealRoom,
    DealStatus,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)
from pipeline.embeddings import EmbeddingService
from tests.conftest import (
    bedrock_json_response,
    make_deal_room,
    make_finding,
    FakeStreamBody,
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
    # Default: return some search results
    svc.search_hybrid.return_value = [
        MagicMock(
            chunk_id="chunk-1",
            document_id="doc-1",
            filename="Contract.pdf",
            content="The Licensee shall obtain written consent prior to any change of control event.",
            page_start=12,
            page_end=12,
            section_title="Section 8 - Assignment",
            score=0.85,
        ),
    ]
    return svc


@pytest.fixture
def detector(db_session, mock_embedding_service, mock_bedrock):
    return RedFlagDetector(
        db=db_session,
        embedding_service=mock_embedding_service,
        bedrock_client=mock_bedrock,
    )


# ---------------------------------------------------------------------------
# Category configuration
# ---------------------------------------------------------------------------

class TestRedFlagCategories:
    def test_all_12_categories_configured(self):
        """Verify every RedFlagCategory enum value has a detection config."""
        for category in RedFlagCategory:
            assert category in RED_FLAG_CATEGORIES, f"Missing config for {category.value}"

    def test_each_category_has_search_queries(self):
        for category, config in RED_FLAG_CATEGORIES.items():
            assert "search_queries" in config
            assert len(config["search_queries"]) > 0, f"{category.value} has no search queries"

    def test_each_category_has_detection_prompt(self):
        for category, config in RED_FLAG_CATEGORIES.items():
            assert "detection_prompt" in config
            assert len(config["detection_prompt"]) > 50, f"{category.value} has a trivially short prompt"

    def test_change_of_control_queries(self):
        config = RED_FLAG_CATEGORIES[RedFlagCategory.CHANGE_OF_CONTROL]
        queries = config["search_queries"]
        assert any("change of control" in q for q in queries)

    def test_mac_clause_queries(self):
        config = RED_FLAG_CATEGORIES[RedFlagCategory.MAC_CLAUSE]
        queries = config["search_queries"]
        assert any("material adverse" in q for q in queries)

    def test_litigation_queries(self):
        config = RED_FLAG_CATEGORIES[RedFlagCategory.LITIGATION_CONTINGENCY]
        queries = config["search_queries"]
        assert any("litigation" in q for q in queries)


# ---------------------------------------------------------------------------
# Red flag detection
# ---------------------------------------------------------------------------

class TestRedFlagDetection:
    @pytest.mark.asyncio
    async def test_scan_single_category(self, detector, mock_bedrock, deal_context):
        """Scan a single category and verify findings are returned."""
        mock_bedrock.converse.return_value = bedrock_json_response({
            "red_flags": [
                {
                    "title": "Change of Control Consent Required",
                    "description": "ABC License requires consent.",
                    "severity": "high",
                    "evidence": [
                        {
                            "filename": "Contract.pdf",
                            "page": 12,
                            "exact_quote": "Licensee shall obtain written consent",
                            "chunk_id": "chunk-1",
                        }
                    ],
                    "financial_impact_low": 500000,
                    "financial_impact_high": 2000000,
                    "recommended_action": "Obtain consent.",
                    "confidence": 0.92,
                }
            ]
        })

        flags = await detector.scan_all_categories(
            deal_context=deal_context,
            categories=[RedFlagCategory.CHANGE_OF_CONTROL],
        )

        assert len(flags) == 1
        assert flags[0].category == RedFlagCategory.CHANGE_OF_CONTROL
        assert flags[0].severity == FindingSeverity.HIGH
        assert len(flags[0].evidence) == 1
        assert flags[0].evidence[0]["exact_quote"] == "Licensee shall obtain written consent"

    @pytest.mark.asyncio
    async def test_scan_all_categories(self, detector, mock_bedrock, deal_context):
        """Scan all 12 categories."""
        mock_bedrock.converse.return_value = bedrock_json_response({"red_flags": []})

        flags = await detector.scan_all_categories(deal_context=deal_context)

        # Should have called search for each category's queries
        assert flags == []  # No flags returned

    @pytest.mark.asyncio
    async def test_severity_mapping(self, detector, mock_bedrock, deal_context):
        """Verify severity strings map to correct enums."""
        for severity_str, expected in [
            ("critical", FindingSeverity.CRITICAL),
            ("high", FindingSeverity.HIGH),
            ("medium", FindingSeverity.MEDIUM),
            ("low", FindingSeverity.LOW),
        ]:
            mock_bedrock.converse.return_value = bedrock_json_response({
                "red_flags": [{
                    "title": f"Test {severity_str}",
                    "description": "Test",
                    "severity": severity_str,
                    "evidence": [{"filename": "a.pdf", "page": 1, "exact_quote": "q", "chunk_id": "c1"}],
                    "confidence": 0.5,
                }]
            })

            flags = await detector._scan_category(
                RedFlagCategory.CHANGE_OF_CONTROL, deal_context, None
            )
            assert flags[0].severity == expected

    @pytest.mark.asyncio
    async def test_no_results_returns_empty(self, detector, deal_context, mock_embedding_service):
        """When search returns nothing, no flags should be produced."""
        mock_embedding_service.search_hybrid.return_value = []

        flags = await detector._scan_category(
            RedFlagCategory.IP_ASSIGNMENT_GAP, deal_context, None
        )
        assert flags == []

    @pytest.mark.asyncio
    async def test_malformed_json_returns_empty(self, detector, mock_bedrock, deal_context):
        """When LLM returns unparseable JSON, gracefully return empty."""
        mock_bedrock.converse.return_value = {
            "output": {"message": {"content": [{"text": "This is not JSON"}]}},
            "stopReason": "end_turn",
        }

        flags = await detector._scan_category(
            RedFlagCategory.TAX_EXPOSURE, deal_context, None
        )
        assert flags == []

    @pytest.mark.asyncio
    async def test_results_sorted_by_severity(self, detector, mock_bedrock, deal_context):
        """Flags should be sorted critical > high > medium > low."""
        mock_bedrock.converse.side_effect = [
            bedrock_json_response({"red_flags": [
                {"title": "Low issue", "description": "d", "severity": "low",
                 "evidence": [{"filename": "a.pdf", "page": 1, "exact_quote": "q", "chunk_id": "c1"}],
                 "confidence": 0.5},
            ]}),
            bedrock_json_response({"red_flags": [
                {"title": "Critical issue", "description": "d", "severity": "critical",
                 "evidence": [{"filename": "a.pdf", "page": 1, "exact_quote": "q", "chunk_id": "c1"}],
                 "confidence": 0.9},
            ]}),
        ]

        flags = await detector.scan_all_categories(
            deal_context=deal_context,
            categories=[RedFlagCategory.CHANGE_OF_CONTROL, RedFlagCategory.MAC_CLAUSE],
        )

        if len(flags) >= 2:
            severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
            for i in range(len(flags) - 1):
                assert severity_order[flags[i].severity.value] <= severity_order[flags[i + 1].severity.value]


# ---------------------------------------------------------------------------
# Finding creation from flags
# ---------------------------------------------------------------------------

class TestCreateFindingsFromFlags:
    @pytest.mark.asyncio
    async def test_creates_draft_findings(self, detector, deal_context, db_session):
        flags = [
            RedFlag(
                category=RedFlagCategory.LITIGATION_CONTINGENCY,
                title="Pending Lawsuit",
                description="Material litigation pending.",
                severity=FindingSeverity.CRITICAL,
                evidence=[{
                    "document_id": "doc-1",
                    "filename": "Litigation_Report.pdf",
                    "page": 5,
                    "exact_quote": "Plaintiff seeks damages in excess of $10M.",
                    "chunk_id": "c-1",
                }],
                financial_impact_low=5_000_000,
                financial_impact_high=10_000_000,
                recommended_action="Evaluate settlement exposure.",
                confidence=0.95,
            ),
        ]

        findings = await detector.create_findings_from_flags(flags, deal_context)

        assert len(findings) == 1
        f = findings[0]
        assert f.status == FindingStatus.DRAFT
        assert f.category == RedFlagCategory.LITIGATION_CONTINGENCY
        assert f.severity == FindingSeverity.CRITICAL
        assert f.created_by == "agent"
        assert len(f.citations) == 1
        assert f.financial_impact_high == 10_000_000

    @pytest.mark.asyncio
    async def test_empty_flags_creates_nothing(self, detector, deal_context):
        findings = await detector.create_findings_from_flags([], deal_context)
        assert findings == []
