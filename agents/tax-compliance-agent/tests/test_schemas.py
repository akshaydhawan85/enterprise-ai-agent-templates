"""Tests for Pydantic schemas and enum definitions in models/schemas.py."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from models.schemas import (
    ApprovalRequest,
    ApprovalTier,
    AuthorityType,
    DelegationCreate,
    DelegationStatus,
    EvidenceChainOut,
    EvidenceOut,
    EvidenceUpload,
    FilingDeadlineOut,
    HealthCheck,
    JurisdictionOut,
    JurisdictionRequirementsOut,
    ResearchRequest,
    ResearchResponse,
    ReviewSubmit,
    RiskLevel,
    TaxType,
    WorkpaperCreate,
    WorkpaperOut,
    WorkpaperStatus,
)


# ---------------------------------------------------------------------------
# Enum membership
# ---------------------------------------------------------------------------
class TestEnums:
    def test_workpaper_status_values(self):
        assert set(WorkpaperStatus) == {
            WorkpaperStatus.DRAFT,
            WorkpaperStatus.PREPARED,
            WorkpaperStatus.SUBMITTED,
            WorkpaperStatus.UNDER_REVIEW,
            WorkpaperStatus.APPROVED,
            WorkpaperStatus.RETURNED,
            WorkpaperStatus.FILED,
        }

    def test_risk_level_values(self):
        assert set(RiskLevel) == {
            RiskLevel.LOW,
            RiskLevel.MEDIUM,
            RiskLevel.HIGH,
            RiskLevel.CRITICAL,
        }

    def test_authority_type_values(self):
        assert len(AuthorityType) == 6
        assert AuthorityType.STATUTE.value == "statute"

    def test_tax_type_values(self):
        assert len(TaxType) == 8
        assert TaxType.CORPORATE_INCOME.value == "corporate_income"

    def test_approval_tier_ordering(self):
        """Tiers are associate < manager < partner by materiality."""
        tiers = [ApprovalTier.ASSOCIATE, ApprovalTier.MANAGER, ApprovalTier.PARTNER]
        assert tiers[0].value == "associate"
        assert tiers[2].value == "partner"

    def test_delegation_status_values(self):
        assert set(DelegationStatus) == {
            DelegationStatus.ACTIVE,
            DelegationStatus.EXPIRED,
            DelegationStatus.REVOKED,
        }


# ---------------------------------------------------------------------------
# ResearchRequest validation
# ---------------------------------------------------------------------------
class TestResearchRequest:
    def test_valid_request(self):
        r = ResearchRequest(
            query="What is the GILTI inclusion for a SG subsidiary?",
            jurisdiction_codes=["us-fed", "sg"],
        )
        assert r.jurisdiction_codes == ["US-FED", "SG"]  # auto upper

    def test_query_too_short(self):
        with pytest.raises(ValidationError):
            ResearchRequest(query="short")

    def test_query_max_length(self):
        with pytest.raises(ValidationError):
            ResearchRequest(query="x" * 5001)

    def test_optional_fields(self):
        r = ResearchRequest(
            query="Test query at least ten characters",
        )
        assert r.jurisdiction_codes == []
        assert r.engagement_id is None


# ---------------------------------------------------------------------------
# WorkpaperCreate validation
# ---------------------------------------------------------------------------
class TestWorkpaperCreate:
    def test_valid_create(self):
        w = WorkpaperCreate(
            title="GILTI Analysis",
            engagement_id="ENG-001",
            entity_name="Corp",
            tax_year=2025,
            jurisdiction_code="us-fed",
            purpose="Determine GILTI inclusion.",
            preparer_id="user1",
        )
        assert w.jurisdiction_code == "US-FED"

    def test_title_too_short(self):
        with pytest.raises(ValidationError):
            WorkpaperCreate(
                title="Hi",
                engagement_id="E1",
                entity_name="C",
                tax_year=2025,
                jurisdiction_code="US",
                purpose="Purpose text.",
                preparer_id="u",
            )

    def test_tax_year_range(self):
        with pytest.raises(ValidationError):
            WorkpaperCreate(
                title="Valid Title Here",
                engagement_id="E1",
                entity_name="C",
                tax_year=1999,  # < 2000
                jurisdiction_code="US",
                purpose="Purpose text.",
                preparer_id="u",
            )


# ---------------------------------------------------------------------------
# ApprovalRequest validation
# ---------------------------------------------------------------------------
class TestApprovalRequest:
    def test_valid_approve(self):
        a = ApprovalRequest(reviewer_id="rev1", decision="approve")
        assert a.decision == "approve"

    def test_valid_return(self):
        a = ApprovalRequest(reviewer_id="rev1", decision="return", comment="Needs fix")
        assert a.decision == "return"

    def test_invalid_decision(self):
        with pytest.raises(ValidationError):
            ApprovalRequest(reviewer_id="rev1", decision="reject")


# ---------------------------------------------------------------------------
# JurisdictionOut
# ---------------------------------------------------------------------------
class TestJurisdictionOut:
    def test_from_dict(self):
        j = JurisdictionOut(
            code="UK",
            name="United Kingdom",
            country_code="GB",
            tax_types={"corporate_income": {"rate": "25%"}},
        )
        assert j.parent_code is None
        assert j.tax_types["corporate_income"]["rate"] == "25%"


# ---------------------------------------------------------------------------
# FilingDeadlineOut
# ---------------------------------------------------------------------------
class TestFilingDeadlineOut:
    def test_deadline_with_extension(self):
        d = FilingDeadlineOut(
            id=uuid.uuid4(),
            jurisdiction_code="US-FED",
            entity_name="Corp",
            engagement_id="E1",
            tax_type=TaxType.CORPORATE_INCOME,
            tax_year=2025,
            original_due_date=date(2026, 4, 15),
            extended_due_date=date(2026, 10, 15),
            extension_filed=True,
            filed=False,
            filed_date=None,
            days_until_due=30,
            alert_level="warning",
        )
        assert d.extension_filed is True
        assert d.alert_level == "warning"


# ---------------------------------------------------------------------------
# HealthCheck
# ---------------------------------------------------------------------------
class TestHealthCheck:
    def test_defaults(self):
        h = HealthCheck(version="1.0.0")
        assert h.status == "ok"
        assert h.database == "unknown"
        assert h.redis == "unknown"


# ---------------------------------------------------------------------------
# EvidenceUpload
# ---------------------------------------------------------------------------
class TestEvidenceUpload:
    def test_defaults(self):
        e = EvidenceUpload(
            engagement_id="E1",
            filename="doc.pdf",
            content_type="application/pdf",
            uploaded_by="user1",
        )
        assert e.link_type == "supporting"
        assert e.tags == {}
