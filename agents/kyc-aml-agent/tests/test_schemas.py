"""Tests for Pydantic models and enums."""

import pytest
from datetime import date, datetime
from pydantic import ValidationError

from models.schemas import (
    Customer,
    RiskLevel,
    AlertStatus,
    CaseStatus,
    SARStatus,
    ScreeningStatus,
    SanctionsMatch,
    SanctionsListType,
    PEPMatch,
    AdverseMediaHit,
    TransactionPattern,
    TransactionFlag,
    RiskScoreBreakdown,
    Screening,
    ScreeningResult,
    Alert,
    Case,
    CaseEvidence,
    SAR,
    SARNarrative,
    AuditEntry,
    CustomerScreeningRequest,
    HealthResponse,
    PaginationParams,
)


class TestEnums:
    def test_risk_level_values(self):
        assert RiskLevel.LOW == "low"
        assert RiskLevel.MEDIUM == "medium"
        assert RiskLevel.HIGH == "high"
        assert RiskLevel.CRITICAL == "critical"

    def test_alert_status_values(self):
        assert len(AlertStatus) == 6
        assert AlertStatus.NEW == "new"
        assert AlertStatus.FALSE_POSITIVE == "false_positive"

    def test_case_status_values(self):
        assert len(CaseStatus) == 6
        assert CaseStatus.SAR_FILED == "sar_filed"

    def test_sar_status_values(self):
        assert len(SARStatus) == 5
        assert SARStatus.ACKNOWLEDGED == "acknowledged"

    def test_screening_status_values(self):
        assert ScreeningStatus.PENDING == "pending"
        assert ScreeningStatus.COMPLETED == "completed"

    def test_transaction_flag_values(self):
        assert TransactionFlag.STRUCTURING == "structuring"
        assert TransactionFlag.LAYERING == "layering"
        assert len(TransactionFlag) == 7

    def test_sanctions_list_type(self):
        assert SanctionsListType.OFAC_SDN == "ofac_sdn"
        assert SanctionsListType.EU_SANCTIONS == "eu_sanctions"


class TestCustomer:
    def test_create_minimal_customer(self):
        c = Customer(full_name="Jane Doe")
        assert c.full_name == "Jane Doe"
        assert c.id is not None
        assert c.nationality is None

    def test_create_full_customer(self):
        c = Customer(
            full_name="Jane Doe",
            date_of_birth=date(1990, 1, 1),
            nationality="US",
            country_of_residence="GB",
            business_type="LLC",
            industry="technology",
        )
        assert c.nationality == "US"
        assert c.country_of_residence == "GB"

    def test_customer_name_too_short(self):
        with pytest.raises(ValidationError):
            Customer(full_name="X")

    def test_customer_nationality_too_long(self):
        with pytest.raises(ValidationError):
            Customer(full_name="Jane Doe", nationality="USA")

    def test_customer_default_created_at(self):
        c = Customer(full_name="Test")
        assert isinstance(c.created_at, datetime)


class TestSanctionsMatch:
    def test_create_sanctions_match(self):
        m = SanctionsMatch(
            list_type=SanctionsListType.OFAC_SDN,
            list_entry_id="SDN-001",
            matched_name="Test Name",
            match_score=0.95,
            entry_type="individual",
        )
        assert m.match_score == 0.95

    def test_match_score_bounds(self):
        with pytest.raises(ValidationError):
            SanctionsMatch(
                list_type=SanctionsListType.OFAC_SDN,
                list_entry_id="X",
                matched_name="X",
                match_score=1.5,
                entry_type="individual",
            )

    def test_sanctions_match_with_aliases(self):
        m = SanctionsMatch(
            list_type=SanctionsListType.EU_SANCTIONS,
            list_entry_id="EU-001",
            matched_name="Test",
            match_score=0.9,
            entry_type="entity",
            aliases=["Alias1", "Alias2"],
        )
        assert len(m.aliases) == 2


class TestRiskScoreBreakdown:
    def test_create_breakdown(self):
        b = RiskScoreBreakdown(
            overall_score=85,
            risk_level=RiskLevel.HIGH,
            sanctions_score=90,
            pep_score=0,
            adverse_media_score=70,
        )
        assert b.overall_score == 85
        assert b.risk_level == RiskLevel.HIGH

    def test_score_bounds(self):
        with pytest.raises(ValidationError):
            RiskScoreBreakdown(overall_score=150, risk_level=RiskLevel.LOW)

    def test_default_weights(self):
        b = RiskScoreBreakdown(overall_score=50, risk_level=RiskLevel.MEDIUM)
        assert sum(b.weights.values()) == pytest.approx(1.0)


class TestScreeningRequest:
    def test_valid_request(self):
        r = CustomerScreeningRequest(full_name="Test User")
        assert r.full_name == "Test User"
        assert r.analyst_id == "system"

    def test_request_with_all_fields(self):
        r = CustomerScreeningRequest(
            full_name="Test User",
            nationality="US",
            industry="banking",
            analyst_id="analyst-42",
        )
        assert r.nationality == "US"
        assert r.analyst_id == "analyst-42"

    def test_empty_name_rejected(self):
        with pytest.raises(ValidationError):
            CustomerScreeningRequest(full_name="")


class TestHealthResponse:
    def test_health_response(self):
        h = HealthResponse(status="healthy", version="1.0", database="ok", redis="ok")
        assert h.status == "healthy"
        assert isinstance(h.timestamp, datetime)


class TestPaginationParams:
    def test_defaults(self):
        p = PaginationParams()
        assert p.page == 1
        assert p.page_size == 20
        assert p.sort_order == "desc"

    def test_invalid_page(self):
        with pytest.raises(ValidationError):
            PaginationParams(page=0)

    def test_page_size_max(self):
        with pytest.raises(ValidationError):
            PaginationParams(page_size=200)
