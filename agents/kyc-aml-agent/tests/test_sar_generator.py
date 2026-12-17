"""Tests for SAR (Suspicious Activity Report) generation."""

import pytest
from datetime import date

from auth.case_workflow import CaseWorkflow
from integrations.screening_db import db
from models.schemas import (
    Case,
    CaseStatus,
    Customer,
    RiskLevel,
    SAR,
    SARStatus,
    SanctionsMatch,
    SanctionsListType,
    ScreeningResult,
    ScreeningStatus,
    TransactionPattern,
    TransactionFlag,
)
from risk.sar_generator import SARGenerator


@pytest.fixture
def generator():
    return SARGenerator()


@pytest.fixture
async def case_with_screening():
    """Create a case with associated screening result."""
    customer = Customer(
        id="sar-cust-1",
        full_name="Test Subject",
        nationality="RU",
        country_of_residence="RU",
        address="123 Test St, Moscow",
        business_type="Trading Company",
        industry="arms_defense",
    )
    await db.create_customer(customer)

    result = ScreeningResult(
        screening_id="sar-screening-1",
        customer=customer,
        status=ScreeningStatus.COMPLETED,
        sanctions_matches=[
            SanctionsMatch(
                list_type=SanctionsListType.OFAC_SDN,
                list_entry_id="SDN-TEST",
                matched_name="Test Subject",
                match_score=0.96,
                entry_type="individual",
                program="SDGT",
            ),
        ],
        transaction_analysis=TransactionPattern(
            customer_id="sar-cust-1",
            analysis_period_start="2024-01-01T00:00:00",
            analysis_period_end="2024-03-31T00:00:00",
            total_transactions=45,
            total_volume_usd=567890.00,
            average_transaction_usd=12619.78,
            max_transaction_usd=49800.00,
            unique_counterparties=8,
            high_risk_country_transactions=12,
            flags=[TransactionFlag.STRUCTURING, TransactionFlag.HIGH_RISK_GEOGRAPHY],
            structuring_indicators=[{"type": "structuring", "total_amount": 29500}],
        ),
    )
    await db.save_screening_result(result)

    case = Case(
        id="sar-case-1",
        customer_id="sar-cust-1",
        customer_name="Test Subject",
        risk_level=RiskLevel.CRITICAL,
        summary="Critical risk requiring SAR",
        status=CaseStatus.INVESTIGATING,
        screening_ids=["sar-screening-1"],
    )
    await db.create_case(case)

    return case


class TestSARGeneration:
    async def test_generate_sar(self, generator, case_with_screening):
        sar = await generator.generate(
            case_id="sar-case-1",
            analyst_id="analyst-1",
        )
        assert sar.status == SARStatus.DRAFT
        assert sar.case_id == "sar-case-1"
        assert sar.customer_name == "Test Subject"

    async def test_sar_has_narrative(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert sar.narrative is not None
        assert sar.narrative.who != ""
        assert sar.narrative.what != ""
        assert sar.narrative.when != ""
        assert sar.narrative.where != ""
        assert sar.narrative.why != ""
        assert sar.narrative.how != ""

    async def test_full_narrative_has_sections(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        narrative = sar.narrative.full_narrative
        assert "WHO IS CONDUCTING" in narrative
        assert "WHAT INSTRUMENTS" in narrative
        assert "WHEN DID" in narrative
        assert "WHERE DID" in narrative
        assert "WHY IS THE ACTIVITY SUSPICIOUS" in narrative
        assert "HOW WAS THE ACTIVITY CONDUCTED" in narrative

    async def test_sar_has_activity_types(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert len(sar.suspicious_activity_types) > 0
        assert "sanctions_violation" in sar.suspicious_activity_types

    async def test_sar_with_custom_activity_types(self, generator, case_with_screening):
        sar = await generator.generate(
            case_id="sar-case-1",
            analyst_id="analyst-1",
            suspicious_activity_types=["terrorist_financing", "structuring"],
        )
        assert "terrorist_financing" in sar.suspicious_activity_types

    async def test_sar_with_amount(self, generator, case_with_screening):
        sar = await generator.generate(
            case_id="sar-case-1",
            analyst_id="analyst-1",
            amount_involved=1500000.00,
        )
        assert sar.amount_involved == 1500000.00

    async def test_sar_auto_calculates_amount(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert sar.amount_involved is not None
        assert sar.amount_involved > 0

    async def test_sar_with_dates(self, generator, case_with_screening):
        sar = await generator.generate(
            case_id="sar-case-1",
            analyst_id="analyst-1",
            activity_start_date=date(2024, 1, 1),
            activity_end_date=date(2024, 3, 31),
        )
        assert sar.activity_start_date == date(2024, 1, 1)
        assert sar.activity_end_date == date(2024, 3, 31)

    async def test_sar_stored_in_db(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        stored = await db.get_sar(sar.id)
        assert stored is not None
        assert stored.id == sar.id

    async def test_case_updated_with_sar_ref(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        case = await db.get_case("sar-case-1")
        assert case.sar_id == sar.id

    async def test_nonexistent_case_raises(self, generator):
        with pytest.raises(ValueError, match="not found"):
            await generator.generate(case_id="nonexistent", analyst_id="analyst-1")


class TestSARStatusTransitions:
    async def test_draft_to_review(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        updated = await generator.update_status(sar.id, SARStatus.REVIEW, "reviewer-1")
        assert updated.status == SARStatus.REVIEW

    async def test_review_to_approved(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        await generator.update_status(sar.id, SARStatus.REVIEW, "reviewer-1")
        updated = await generator.update_status(sar.id, SARStatus.APPROVED, "bsa-officer")
        assert updated.status == SARStatus.APPROVED

    async def test_approved_to_filed(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        await generator.update_status(sar.id, SARStatus.REVIEW, "reviewer-1")
        await generator.update_status(sar.id, SARStatus.APPROVED, "bsa-officer")
        updated = await generator.update_status(sar.id, SARStatus.FILED, "filing-clerk")
        assert updated.status == SARStatus.FILED
        assert updated.fincen_confirmation is not None

    async def test_invalid_transition_raises(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        with pytest.raises(ValueError, match="Invalid SAR status"):
            await generator.update_status(sar.id, SARStatus.FILED, "analyst-1")

    async def test_nonexistent_sar_raises(self, generator):
        with pytest.raises(ValueError, match="not found"):
            await generator.update_status("nonexistent", SARStatus.REVIEW, "analyst-1")


class TestSARNarrativeContent:
    async def test_who_includes_customer_info(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert "Test Subject" in sar.narrative.who

    async def test_what_includes_sanctions(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert "sanctions" in sar.narrative.what.lower() or "OFAC" in sar.narrative.what

    async def test_where_includes_country(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert "RU" in sar.narrative.where

    async def test_why_gives_reasons(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert len(sar.narrative.why) > 20

    async def test_narrative_includes_bsa_reference(self, generator, case_with_screening):
        sar = await generator.generate(case_id="sar-case-1", analyst_id="analyst-1")
        assert "Bank Secrecy Act" in sar.narrative.full_narrative
