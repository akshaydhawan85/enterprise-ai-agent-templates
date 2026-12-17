"""
Tests for models/schemas.py -- Pydantic schemas, enums, and ORM model validation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from models.schemas import (
    AnalysisRequest,
    CitationSchema,
    DealRoomCreate,
    DealRoomResponse,
    DealStatus,
    DocumentResponse,
    DocumentStatus,
    FindingCreate,
    FindingResponse,
    FindingSeverity,
    FindingStatus,
    FindingUpdate,
    RedFlagCategory,
    ReviewAction,
    ReviewCreate,
    SearchResult,
)


# ---------------------------------------------------------------------------
# Enum coverage
# ---------------------------------------------------------------------------

class TestEnums:
    def test_deal_status_values(self):
        assert DealStatus.ACTIVE.value == "active"
        assert DealStatus.CLOSED.value == "closed"
        assert DealStatus.ON_HOLD.value == "on_hold"
        assert DealStatus.TERMINATED.value == "terminated"

    def test_document_status_values(self):
        assert DocumentStatus.PENDING.value == "pending"
        assert DocumentStatus.PROCESSING.value == "processing"
        assert DocumentStatus.PROCESSED.value == "processed"
        assert DocumentStatus.FAILED.value == "failed"

    def test_finding_severity_ordering(self):
        severities = [s.value for s in FindingSeverity]
        assert "critical" in severities
        assert "informational" in severities

    def test_finding_status_lifecycle(self):
        statuses = [s.value for s in FindingStatus]
        for expected in ["draft", "in_review", "approved", "needs_revision", "final", "rejected"]:
            assert expected in statuses

    def test_all_12_red_flag_categories(self):
        categories = list(RedFlagCategory)
        assert len(categories) == 12
        expected_names = {
            "change_of_control", "mac_clause", "ip_assignment_gap",
            "consent_requirement", "litigation_contingency", "environmental_liability",
            "tax_exposure", "employment_obligation", "data_privacy",
            "anti_corruption", "insurance_gap", "guarantee_indemnity",
        }
        assert {c.value for c in categories} == expected_names

    def test_review_action_values(self):
        actions = [a.value for a in ReviewAction]
        for expected in ["submitted", "approved", "revision_requested", "rejected", "finalized"]:
            assert expected in actions


# ---------------------------------------------------------------------------
# Pydantic schema validation
# ---------------------------------------------------------------------------

class TestDealRoomCreate:
    def test_valid_creation(self):
        schema = DealRoomCreate(
            name="Project Alpha",
            deal_type="stock_purchase",
            target_company="TargetCo",
        )
        assert schema.name == "Project Alpha"
        assert schema.acquirer_company is None

    def test_missing_required_fields(self):
        with pytest.raises(ValidationError):
            DealRoomCreate(name="X")  # missing deal_type and target_company

    def test_name_max_length(self):
        with pytest.raises(ValidationError):
            DealRoomCreate(
                name="A" * 501,
                deal_type="merger",
                target_company="TC",
            )


class TestFindingCreate:
    def test_valid_finding(self):
        schema = FindingCreate(
            title="Test Finding",
            description="A detailed description.",
            category=RedFlagCategory.MAC_CLAUSE,
            severity=FindingSeverity.HIGH,
            citations=[
                CitationSchema(
                    document_id="doc-1",
                    filename="contract.pdf",
                    page=5,
                    exact_quote="material adverse change",
                )
            ],
        )
        assert schema.category == RedFlagCategory.MAC_CLAUSE
        assert len(schema.citations) == 1

    def test_missing_citations_list(self):
        with pytest.raises(ValidationError):
            FindingCreate(
                title="Bad",
                description="No citations",
                category=RedFlagCategory.TAX_EXPOSURE,
                severity=FindingSeverity.LOW,
                # citations omitted
            )

    def test_optional_financial_impact(self):
        schema = FindingCreate(
            title="IP Gap",
            description="Missing assignment.",
            category=RedFlagCategory.IP_ASSIGNMENT_GAP,
            severity=FindingSeverity.CRITICAL,
            citations=[
                CitationSchema(
                    document_id="d1", filename="f.pdf", page=1, exact_quote="q"
                )
            ],
            financial_impact_low=100_000,
            financial_impact_high=500_000,
        )
        assert schema.financial_impact_low == 100_000
        assert schema.financial_impact_high == 500_000


class TestFindingUpdate:
    def test_change_reason_required(self):
        with pytest.raises(ValidationError):
            FindingUpdate(title="New title")  # missing change_reason

    def test_partial_update(self):
        schema = FindingUpdate(
            severity=FindingSeverity.CRITICAL,
            change_reason="Upgraded after further analysis",
        )
        assert schema.title is None
        assert schema.severity == FindingSeverity.CRITICAL


class TestReviewCreate:
    def test_valid_review(self):
        schema = ReviewCreate(action=ReviewAction.APPROVED, comments="Looks good.")
        assert schema.action == ReviewAction.APPROVED

    def test_revision_with_instructions(self):
        schema = ReviewCreate(
            action=ReviewAction.REVISION_REQUESTED,
            revision_instructions="Clarify the MAC definition scope.",
        )
        assert schema.revision_instructions is not None


class TestSearchResult:
    def test_search_result_fields(self):
        sr = SearchResult(
            chunk_id="c1",
            document_id="d1",
            filename="doc.pdf",
            content="Some legal text...",
            page_start=1,
            page_end=2,
            section_title="ARTICLE 5",
            score=0.85,
            search_type="hybrid",
        )
        assert sr.score == 0.85
        assert sr.search_type == "hybrid"


class TestAnalysisRequest:
    def test_default_values(self):
        req = AnalysisRequest(deal_room_id="dr-1")
        assert req.document_ids is None
        assert req.categories is None
        assert req.force_reprocess is False

    def test_with_specific_categories(self):
        req = AnalysisRequest(
            deal_room_id="dr-1",
            categories=[RedFlagCategory.CHANGE_OF_CONTROL, RedFlagCategory.MAC_CLAUSE],
        )
        assert len(req.categories) == 2


class TestFindingResponseFromAttributes:
    def test_model_config(self):
        assert FindingResponse.model_config.get("from_attributes") is True

    def test_deal_room_response_config(self):
        assert DealRoomResponse.model_config.get("from_attributes") is True

    def test_document_response_config(self):
        assert DocumentResponse.model_config.get("from_attributes") is True
