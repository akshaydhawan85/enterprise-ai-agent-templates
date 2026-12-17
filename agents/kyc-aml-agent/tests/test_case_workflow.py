"""Tests for case management state machine."""

import pytest
from auth.case_workflow import CaseWorkflow, InvalidTransitionError, VALID_TRANSITIONS
from models.schemas import Case, CaseStatus, RiskLevel
from integrations.screening_db import db


@pytest.fixture
def workflow():
    return CaseWorkflow()


class TestValidTransitions:
    def test_new_to_investigating(self, workflow):
        assert workflow.can_transition(CaseStatus.NEW, CaseStatus.INVESTIGATING)

    def test_new_to_closed(self, workflow):
        assert workflow.can_transition(CaseStatus.NEW, CaseStatus.CLOSED)

    def test_investigating_to_escalated(self, workflow):
        assert workflow.can_transition(CaseStatus.INVESTIGATING, CaseStatus.ESCALATED)

    def test_investigating_to_resolved(self, workflow):
        assert workflow.can_transition(CaseStatus.INVESTIGATING, CaseStatus.RESOLVED)

    def test_investigating_to_sar_filed(self, workflow):
        assert workflow.can_transition(CaseStatus.INVESTIGATING, CaseStatus.SAR_FILED)

    def test_escalated_back_to_investigating(self, workflow):
        assert workflow.can_transition(CaseStatus.ESCALATED, CaseStatus.INVESTIGATING)

    def test_resolved_to_closed(self, workflow):
        assert workflow.can_transition(CaseStatus.RESOLVED, CaseStatus.CLOSED)

    def test_sar_filed_to_closed(self, workflow):
        assert workflow.can_transition(CaseStatus.SAR_FILED, CaseStatus.CLOSED)

    def test_closed_is_terminal(self, workflow):
        transitions = workflow.get_valid_transitions(CaseStatus.CLOSED)
        assert len(transitions) == 0

    def test_invalid_new_to_resolved(self, workflow):
        assert not workflow.can_transition(CaseStatus.NEW, CaseStatus.RESOLVED)

    def test_invalid_new_to_sar_filed(self, workflow):
        assert not workflow.can_transition(CaseStatus.NEW, CaseStatus.SAR_FILED)

    def test_get_valid_transitions_from_new(self, workflow):
        transitions = workflow.get_valid_transitions(CaseStatus.NEW)
        assert CaseStatus.INVESTIGATING in transitions
        assert CaseStatus.CLOSED in transitions


class TestCaseCreation:
    async def test_create_case(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1",
            customer_name="Test Customer",
            risk_level=RiskLevel.HIGH,
            summary="Test case",
            actor="analyst-1",
        )
        assert case.status == CaseStatus.NEW
        assert case.customer_name == "Test Customer"
        assert case.risk_level == RiskLevel.HIGH

    async def test_create_case_with_alerts(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1",
            customer_name="Test",
            risk_level=RiskLevel.MEDIUM,
            summary="Test",
            alert_ids=["a-1", "a-2"],
            actor="system",
        )
        assert len(case.alert_ids) == 2

    async def test_create_case_audit_entry(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1",
            customer_name="Test",
            risk_level=RiskLevel.HIGH,
            summary="Test",
            actor="analyst-1",
        )
        entries = await db.get_audit_trail("case", case.id)
        assert len(entries) == 1
        assert entries[0].action == "created"


class TestCaseTransitions:
    async def test_investigate(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        updated = await workflow.investigate(case.id, actor="analyst-1")
        assert updated.status == CaseStatus.INVESTIGATING

    async def test_escalate(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        await workflow.investigate(case.id, actor="analyst-1")
        updated = await workflow.escalate(
            case.id, escalated_to="bsa-officer", reason="Critical findings", actor="analyst-1"
        )
        assert updated.status == CaseStatus.ESCALATED

    async def test_resolve(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.MEDIUM, summary="Test", actor="system",
        )
        await workflow.investigate(case.id, actor="analyst-1")
        updated = await workflow.resolve(case.id, "False positive confirmed", actor="analyst-1")
        assert updated.status == CaseStatus.RESOLVED

    async def test_file_sar(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.CRITICAL, summary="Test", actor="system",
        )
        await workflow.investigate(case.id, actor="analyst-1")
        updated = await workflow.file_sar(case.id, sar_id="sar-001", actor="analyst-1")
        assert updated.status == CaseStatus.SAR_FILED

    async def test_close(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        await workflow.investigate(case.id, actor="analyst-1")
        await workflow.resolve(case.id, "Done", actor="analyst-1")
        updated = await workflow.close(case.id, "Case concluded", actor="analyst-1")
        assert updated.status == CaseStatus.CLOSED

    async def test_invalid_transition_raises(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        with pytest.raises(InvalidTransitionError):
            await workflow.resolve(case.id, "Cannot resolve from new", actor="analyst-1")

    async def test_nonexistent_case_raises(self, workflow):
        with pytest.raises(ValueError, match="not found"):
            await workflow.investigate("nonexistent-id", actor="analyst-1")


class TestCaseEvidence:
    async def test_add_evidence(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        updated = await workflow.add_evidence(
            case.id, evidence_type="screening_result", title="Screening #1",
            content={"score": 85}, actor="analyst-1",
        )
        assert len(updated.evidence) == 1
        assert updated.evidence[0].evidence_type == "screening_result"

    async def test_add_note(self, workflow):
        case = await workflow.create_case(
            customer_id="c-1", customer_name="Test",
            risk_level=RiskLevel.HIGH, summary="Test", actor="system",
        )
        updated = await workflow.add_note(case.id, "Initial review note", actor="analyst-1")
        assert len(updated.notes) == 1
        assert "Initial review note" in updated.notes[0]
