"""Tests for Pydantic request/response schemas (models/schemas.py).

Validates correct parsing, enum enforcement, field constraints, optional
fields, and error messages for invalid data.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from models.schemas import (
    ActionItemPriority,
    ActionItemStatus,
    AnalyzeRequest,
    AnalyzeResponse,
    ApproveRequest,
    AssessmentOut,
    AssessmentStatus,
    AuditEntryOut,
    Authority,
    ComplianceStatusOut,
    HealthResponse,
    Jurisdiction,
    PaginatedResponse,
    ReasoningStep,
    RegulationOut,
    RegulationSearchParams,
    RegulatoryTimelineEntry,
)


# ---------------------------------------------------------------------------
# Jurisdiction enum
# ---------------------------------------------------------------------------

class TestJurisdiction:
    def test_all_jurisdictions_defined(self):
        assert set(Jurisdiction) == {
            Jurisdiction.US,
            Jurisdiction.UK,
            Jurisdiction.EU,
            Jurisdiction.SG,
            Jurisdiction.AU,
            Jurisdiction.HK,
            Jurisdiction.GLOBAL,
        }

    def test_jurisdiction_values_are_uppercase(self):
        for j in Jurisdiction:
            assert j.value == j.value.upper()


# ---------------------------------------------------------------------------
# Authority enum
# ---------------------------------------------------------------------------

class TestAuthority:
    def test_all_authorities_defined(self):
        expected = {"SEC", "FCA", "ESMA", "MAS", "APRA", "HKMA", "OTHER"}
        assert {a.value for a in Authority} == expected

    def test_invalid_authority_rejected(self):
        with pytest.raises(ValueError):
            Authority("INVALID")


# ---------------------------------------------------------------------------
# ReasoningStep
# ---------------------------------------------------------------------------

class TestReasoningStep:
    def test_valid_reasoning_step(self):
        step = ReasoningStep(step=1, description="Initial review", confidence=0.85)
        assert step.step == 1
        assert step.evidence is None

    def test_reasoning_step_with_evidence(self):
        step = ReasoningStep(
            step=2,
            description="Policy impact",
            evidence="Section 4.2.1 of the regulation",
            confidence=0.92,
        )
        assert step.evidence == "Section 4.2.1 of the regulation"

    def test_confidence_below_zero_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            ReasoningStep(step=1, description="Test", confidence=-0.1)
        assert "confidence" in str(exc_info.value)

    def test_confidence_above_one_rejected(self):
        with pytest.raises(ValidationError):
            ReasoningStep(step=1, description="Test", confidence=1.1)

    def test_confidence_boundary_zero(self):
        step = ReasoningStep(step=1, description="Test", confidence=0.0)
        assert step.confidence == 0.0

    def test_confidence_boundary_one(self):
        step = ReasoningStep(step=1, description="Test", confidence=1.0)
        assert step.confidence == 1.0


# ---------------------------------------------------------------------------
# AnalyzeRequest
# ---------------------------------------------------------------------------

class TestAnalyzeRequest:
    def test_valid_minimal_request(self):
        req = AnalyzeRequest(title="New SEC Rule", user="alice")
        assert req.jurisdiction == Jurisdiction.US  # default
        assert req.authority == Authority.SEC  # default
        assert req.regulation_url is None
        assert req.regulation_text is None
        assert req.focus_areas is None

    def test_valid_full_request(self):
        req = AnalyzeRequest(
            regulation_url="https://sec.gov/rule-123",
            regulation_text="Full text of regulation...",
            jurisdiction=Jurisdiction.UK,
            authority=Authority.FCA,
            title="FCA Consumer Duty",
            focus_areas=["Wealth Management", "Retail Banking"],
            user="bob",
        )
        assert req.jurisdiction == Jurisdiction.UK
        assert len(req.focus_areas) == 2

    def test_missing_title_rejected(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest(user="alice")  # type: ignore[call-arg]

    def test_missing_user_rejected(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest(title="Test")  # type: ignore[call-arg]

    def test_title_max_length(self):
        req = AnalyzeRequest(title="A" * 500, user="alice")
        assert len(req.title) == 500

    def test_title_exceeds_max_length_rejected(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest(title="A" * 501, user="alice")

    def test_invalid_jurisdiction_rejected(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest(
                title="Test",
                user="alice",
                jurisdiction="INVALID",  # type: ignore[arg-type]
            )

    def test_invalid_authority_rejected(self):
        with pytest.raises(ValidationError):
            AnalyzeRequest(
                title="Test",
                user="alice",
                authority="INVALID",  # type: ignore[arg-type]
            )


# ---------------------------------------------------------------------------
# AnalyzeResponse
# ---------------------------------------------------------------------------

class TestAnalyzeResponse:
    def test_default_status(self):
        resp = AnalyzeResponse(assessment_id=uuid.uuid4())
        assert resp.status == "processing"

    def test_custom_message(self):
        resp = AnalyzeResponse(
            assessment_id=uuid.uuid4(),
            status="completed",
            message="Done!",
        )
        assert resp.message == "Done!"


# ---------------------------------------------------------------------------
# ApproveRequest
# ---------------------------------------------------------------------------

class TestApproveRequest:
    def test_valid_request(self):
        req = ApproveRequest(reviewer="senior_reviewer")
        assert req.comment is None

    def test_with_comment(self):
        req = ApproveRequest(reviewer="senior_reviewer", comment="Looks good")
        assert req.comment == "Looks good"

    def test_missing_reviewer_rejected(self):
        with pytest.raises(ValidationError):
            ApproveRequest()  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# AssessmentOut (from_attributes)
# ---------------------------------------------------------------------------

class TestAssessmentOut:
    def test_valid_assessment_out(self):
        now = datetime.now(timezone.utc)
        data = {
            "id": uuid.uuid4(),
            "regulation_id": uuid.uuid4(),
            "business_area": "Trading",
            "impact_score": 4,
            "reasoning_chain": [
                {"step": 1, "description": "Test", "confidence": 0.8}
            ],
            "status": AssessmentStatus.DRAFT,
            "created_by": "analyst_alice",
            "reviewed_by": None,
            "created_at": now,
            "updated_at": now,
        }
        out = AssessmentOut(**data)
        assert out.status == AssessmentStatus.DRAFT
        assert out.impact_score == 4

    def test_impact_score_too_low_rejected(self):
        now = datetime.now(timezone.utc)
        with pytest.raises(ValidationError):
            AssessmentOut(
                id=uuid.uuid4(),
                regulation_id=uuid.uuid4(),
                business_area="Trading",
                impact_score=0,  # invalid
                reasoning_chain=[],
                status=AssessmentStatus.DRAFT,
                created_by="alice",
                created_at=now,
                updated_at=now,
            )

    def test_impact_score_too_high_rejected(self):
        now = datetime.now(timezone.utc)
        with pytest.raises(ValidationError):
            AssessmentOut(
                id=uuid.uuid4(),
                regulation_id=uuid.uuid4(),
                business_area="Trading",
                impact_score=6,  # invalid
                reasoning_chain=[],
                status=AssessmentStatus.DRAFT,
                created_by="alice",
                created_at=now,
                updated_at=now,
            )


# ---------------------------------------------------------------------------
# RegulationOut
# ---------------------------------------------------------------------------

class TestRegulationOut:
    def test_valid_regulation_out(self):
        out = RegulationOut(
            id=uuid.uuid4(),
            authority=Authority.SEC,
            jurisdiction=Jurisdiction.US,
            title="Test Regulation",
            created_at=datetime.now(timezone.utc),
        )
        assert out.summary is None
        assert out.effective_date is None

    def test_with_all_optional_fields(self):
        out = RegulationOut(
            id=uuid.uuid4(),
            authority=Authority.FCA,
            jurisdiction=Jurisdiction.UK,
            title="FCA Rule",
            summary="A summary",
            effective_date=date(2025, 6, 1),
            full_text_url="https://fca.org.uk/rule",
            sections={"part1": "content"},
            created_at=datetime.now(timezone.utc),
        )
        assert out.sections == {"part1": "content"}


# ---------------------------------------------------------------------------
# ComplianceStatusOut
# ---------------------------------------------------------------------------

class TestComplianceStatusOut:
    def test_valid_status(self):
        status = ComplianceStatusOut(
            jurisdiction=Jurisdiction.US,
            total_actions=10,
            open_actions=5,
            overdue_actions=2,
            critical_actions=1,
        )
        assert status.total_actions == 10

    def test_negative_counts_allowed(self):
        # Pydantic does not add ge=0 constraint by default
        status = ComplianceStatusOut(
            jurisdiction=Jurisdiction.UK,
            total_actions=-1,
            open_actions=0,
            overdue_actions=0,
            critical_actions=0,
        )
        assert status.total_actions == -1


# ---------------------------------------------------------------------------
# HealthResponse
# ---------------------------------------------------------------------------

class TestHealthResponse:
    def test_defaults(self):
        resp = HealthResponse()
        assert resp.status == "ok"
        assert resp.version == "1.0.0"
        assert resp.database == "connected"
        assert resp.redis == "connected"

    def test_degraded_state(self):
        resp = HealthResponse(status="degraded", database="disconnected")
        assert resp.status == "degraded"


# ---------------------------------------------------------------------------
# PaginatedResponse
# ---------------------------------------------------------------------------

class TestPaginatedResponse:
    def test_empty_page(self):
        resp = PaginatedResponse(items=[], total=0, page=1, page_size=20)
        assert len(resp.items) == 0

    def test_with_items(self):
        resp = PaginatedResponse(items=["a", "b"], total=2, page=1, page_size=20)
        assert resp.total == 2


# ---------------------------------------------------------------------------
# RegulationSearchParams
# ---------------------------------------------------------------------------

class TestRegulationSearchParams:
    def test_all_none_defaults(self):
        params = RegulationSearchParams()
        assert params.jurisdiction is None
        assert params.authority is None
        assert params.topic is None

    def test_with_date_range(self):
        params = RegulationSearchParams(
            date_from=date(2025, 1, 1),
            date_to=date(2025, 12, 31),
        )
        assert params.date_from == date(2025, 1, 1)


# ---------------------------------------------------------------------------
# AuditEntryOut
# ---------------------------------------------------------------------------

class TestAuditEntryOut:
    def test_valid_entry(self):
        entry = AuditEntryOut(
            id=uuid.uuid4(),
            entity_type="regulation",
            entity_id=uuid.uuid4(),
            action="submit_analysis",
            actor="alice",
            timestamp=datetime.now(timezone.utc),
            previous_hash=None,
            current_hash="abc123def456",
        )
        assert entry.details is None
        assert entry.previous_hash is None

    def test_with_details(self):
        entry = AuditEntryOut(
            id=uuid.uuid4(),
            entity_type="assessment",
            entity_id=uuid.uuid4(),
            action="approve",
            actor="reviewer_bob",
            timestamp=datetime.now(timezone.utc),
            previous_hash="prev_hash",
            current_hash="curr_hash",
            details={"comment": "Approved after review"},
        )
        assert entry.details["comment"] == "Approved after review"


# ---------------------------------------------------------------------------
# RegulatoryTimelineEntry
# ---------------------------------------------------------------------------

class TestRegulatoryTimelineEntry:
    def test_valid_entry(self):
        entry = RegulatoryTimelineEntry(
            regulation_id=uuid.uuid4(),
            title="Basel 3.1",
            authority=Authority.FCA,
            jurisdiction=Jurisdiction.UK,
            effective_date=date(2026, 1, 1),
            days_until_effective=365,
        )
        assert entry.days_until_effective == 365
