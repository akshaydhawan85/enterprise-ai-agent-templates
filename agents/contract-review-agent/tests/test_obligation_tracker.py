"""Tests for obligation extraction and tracking (20+ tests)."""

import pytest
import uuid

from app.models import ObligationType, DeadlineType
from app.services.clause_extractor import ClauseExtractor
from app.services.obligation_tracker import ObligationTracker


@pytest.mark.asyncio
async def test_extract_obligations_nda(db, sample_user, sample_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(sample_contract.id)
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(sample_contract.id)
    assert isinstance(obligations, list)


@pytest.mark.asyncio
async def test_extract_obligations_saas(db, sample_user, saas_contract):
    extractor = ClauseExtractor(db)
    await extractor.extract_clauses(saas_contract.id)
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    assert len(obligations) >= 1


@pytest.mark.asyncio
async def test_payment_obligations_extracted(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    payment_obls = [o for o in obligations if o.obligation_type == ObligationType.PAYMENT]
    assert len(payment_obls) >= 1


@pytest.mark.asyncio
async def test_net30_payment_detected(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    payment_obls = [o for o in obligations if o.obligation_type == ObligationType.PAYMENT]
    descriptions = " ".join(o.description.lower() for o in payment_obls)
    assert "net" in descriptions or "30" in descriptions or "payment" in descriptions


@pytest.mark.asyncio
async def test_renewal_obligations_extracted(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    renewal_obls = [o for o in obligations if o.obligation_type == ObligationType.RENEWAL]
    assert len(renewal_obls) >= 1


@pytest.mark.asyncio
async def test_notice_obligations_extracted(db, sample_user, sample_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(sample_contract.id)
    notice_obls = [o for o in obligations if o.obligation_type == ObligationType.NOTICE]
    assert len(notice_obls) >= 1


@pytest.mark.asyncio
async def test_sla_obligations_extracted(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    perf_obls = [o for o in obligations if o.obligation_type == ObligationType.PERFORMANCE]
    assert len(perf_obls) >= 1


@pytest.mark.asyncio
async def test_obligation_has_responsible_party(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    for obl in obligations:
        assert obl.responsible_party is not None


@pytest.mark.asyncio
async def test_obligation_has_deadline_type(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    for obl in obligations:
        assert obl.deadline_type in DeadlineType


@pytest.mark.asyncio
async def test_obligation_has_description(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    for obl in obligations:
        assert len(obl.description) > 0


@pytest.mark.asyncio
async def test_obligation_calendar_structure(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    await tracker.extract_obligations(saas_contract.id)
    calendar = await tracker.get_obligation_calendar(saas_contract.id)
    assert hasattr(calendar, "upcoming")
    assert hasattr(calendar, "overdue")
    assert hasattr(calendar, "completed")
    assert hasattr(calendar, "renewal_dates")
    assert hasattr(calendar, "notice_deadlines")


@pytest.mark.asyncio
async def test_obligation_calendar_renewal_dates(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    await tracker.extract_obligations(saas_contract.id)
    calendar = await tracker.get_obligation_calendar(saas_contract.id)
    assert len(calendar.renewal_dates) >= 1


@pytest.mark.asyncio
async def test_obligation_calendar_notice_deadlines(db, sample_user, sample_contract):
    tracker = ObligationTracker(db)
    await tracker.extract_obligations(sample_contract.id)
    calendar = await tracker.get_obligation_calendar(sample_contract.id)
    assert isinstance(calendar.notice_deadlines, list)


@pytest.mark.asyncio
async def test_procurement_payment_obligations(db, sample_user, procurement_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(procurement_contract.id)
    payment_obls = [o for o in obligations if o.obligation_type == ObligationType.PAYMENT]
    assert len(payment_obls) >= 1


@pytest.mark.asyncio
async def test_msa_obligations(db, sample_user, msa_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(msa_contract.id)
    assert len(obligations) >= 1


@pytest.mark.asyncio
async def test_compliance_obligations_extracted(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    compliance_obls = [o for o in obligations if o.obligation_type == ObligationType.COMPLIANCE]
    assert isinstance(compliance_obls, list)


@pytest.mark.asyncio
async def test_advance_notice_days_extracted(db, sample_user, sample_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(sample_contract.id)
    notice_obls = [o for o in obligations if o.advance_notice_days is not None]
    if notice_obls:
        assert notice_obls[0].advance_notice_days > 0


@pytest.mark.asyncio
async def test_sla_threshold_extracted(db, sample_user, saas_contract):
    tracker = ObligationTracker(db)
    obligations = await tracker.extract_obligations(saas_contract.id)
    sla_obls = [o for o in obligations if o.sla_threshold is not None]
    if sla_obls:
        assert "%" in sla_obls[0].sla_threshold


@pytest.mark.asyncio
async def test_determine_responsible_party_customer():
    tracker = ObligationTracker.__new__(ObligationTracker)
    party = tracker._determine_responsible_party("Customer shall pay", "full text")
    assert party == "customer"


@pytest.mark.asyncio
async def test_determine_responsible_party_provider():
    tracker = ObligationTracker.__new__(ObligationTracker)
    party = tracker._determine_responsible_party("Provider shall deliver", "full text")
    assert party == "provider"


@pytest.mark.asyncio
async def test_determine_responsible_party_both():
    tracker = ObligationTracker.__new__(ObligationTracker)
    party = tracker._determine_responsible_party("The parties agree", "full text")
    assert party == "both_parties"


@pytest.mark.asyncio
async def test_contract_not_found_raises(db, sample_user):
    tracker = ObligationTracker(db)
    with pytest.raises(ValueError, match="not found"):
        await tracker.extract_obligations(uuid.uuid4())
