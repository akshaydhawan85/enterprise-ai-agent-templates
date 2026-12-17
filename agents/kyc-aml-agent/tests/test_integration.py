"""
Integration tests — Full flow: screen -> alert -> case -> investigate -> SAR.
"""

import pytest
from agent.tools import execute_tool
from auth.case_workflow import CaseWorkflow
from auth.audit_trail import AuditTrail
from integrations.screening_db import db
from models.schemas import (
    AlertStatus,
    CaseStatus,
    RiskLevel,
    SARStatus,
)
from risk.sar_generator import SARGenerator


@pytest.mark.integration
class TestFullComplianceFlow:
    """End-to-end flow: screen a high-risk customer through to SAR filing."""

    async def test_full_flow_sanctioned_entity(self):
        """Screen Viktor Bout -> Alert -> Case -> Investigate -> SAR."""
        workflow = CaseWorkflow()
        sar_gen = SARGenerator()
        audit = AuditTrail()

        # Step 1: Screen the customer
        screen_result = await execute_tool("screen_customer", {
            "full_name": "Viktor Bout",
            "nationality": "RU",
            "industry": "arms_defense",
        })
        assert screen_result["status"] == "completed"
        assert screen_result["sanctions_matches"] > 0
        assert screen_result["risk_level"] in ("high", "critical")
        screening_id = screen_result["screening_id"]
        customer_id = screen_result["customer_id"]

        # Step 2: Verify alert was auto-created
        alerts_created = screen_result.get("alerts_created", [])
        assert len(alerts_created) > 0
        alert_id = alerts_created[0]

        # Step 3: Acknowledge alert
        alert = await db.get_alert(alert_id)
        assert alert.status == AlertStatus.NEW
        await db.update_alert(alert_id, status=AlertStatus.ACKNOWLEDGED, acknowledged_by="analyst-1")
        alert = await db.get_alert(alert_id)
        assert alert.status == AlertStatus.ACKNOWLEDGED

        # Step 4: Create investigation case
        case_result = await execute_tool("create_case", {
            "customer_id": customer_id,
            "customer_name": "Viktor Bout",
            "risk_level": "high",
            "summary": "Sanctions match on OFAC SDN list requiring investigation",
            "screening_ids": [screening_id],
            "alert_ids": [alert_id],
        })
        case_id = case_result["case_id"]
        assert case_result["status"] == "new"

        # Step 5: Move to investigating
        case = await workflow.investigate(case_id, actor="analyst-1")
        assert case.status == CaseStatus.INVESTIGATING

        # Step 6: Add evidence
        case = await workflow.add_evidence(
            case_id,
            evidence_type="analyst_note",
            title="Initial Assessment",
            content={"note": "Confirmed strong sanctions match. Proceeding with SAR."},
            actor="analyst-1",
        )
        assert len(case.evidence) == 1

        # Step 7: Escalate to BSA officer
        case = await workflow.escalate(
            case_id,
            escalated_to="bsa-officer",
            reason="Confirmed OFAC SDN match requires BSA officer review",
            actor="analyst-1",
        )
        assert case.status == CaseStatus.ESCALATED

        # Step 8: BSA officer moves back to investigating for SAR prep
        case = await workflow.transition(
            case_id, CaseStatus.INVESTIGATING, actor="bsa-officer",
            reason="Preparing SAR filing",
        )
        assert case.status == CaseStatus.INVESTIGATING

        # Step 9: Generate SAR
        sar_result = await execute_tool("generate_sar", {
            "case_id": case_id,
            "filing_type": "initial",
        })
        sar_id = sar_result["sar_id"]
        assert sar_result["status"] == "draft"

        # Step 10: SAR review workflow
        sar = await sar_gen.update_status(sar_id, SARStatus.REVIEW, "bsa-officer")
        assert sar.status == SARStatus.REVIEW

        sar = await sar_gen.update_status(sar_id, SARStatus.APPROVED, "chief-compliance")
        assert sar.status == SARStatus.APPROVED

        sar = await sar_gen.update_status(sar_id, SARStatus.FILED, "filing-clerk")
        assert sar.status == SARStatus.FILED
        assert sar.fincen_confirmation is not None

        # Step 11: File SAR on the case
        case = await workflow.file_sar(case_id, sar_id=sar_id, actor="bsa-officer")
        assert case.status == CaseStatus.SAR_FILED

        # Step 12: Close the case
        case = await workflow.close(case_id, "SAR filed and acknowledged by FinCEN", actor="bsa-officer")
        assert case.status == CaseStatus.CLOSED

        # Step 13: Verify audit trail
        case_audit = await audit.get_trail("case", case_id)
        assert len(case_audit) >= 5  # created, investigating, escalated, etc.

        chain_verify = await audit.verify_chain("case", case_id)
        assert chain_verify["valid"] is True

    async def test_clean_customer_low_risk_flow(self):
        """Screen a clean customer -> no alert -> standard monitoring."""
        screen_result = await execute_tool("screen_customer", {
            "full_name": "Jane Doe",
            "nationality": "US",
            "industry": "technology",
        })
        assert screen_result["status"] == "completed"
        assert screen_result["sanctions_matches"] == 0
        assert screen_result["pep_matches"] == 0
        assert screen_result["risk_level"] == "low"
        assert len(screen_result.get("alerts_created", [])) == 0

    async def test_pep_customer_flow(self):
        """Screen a PEP -> alert -> case."""
        screen_result = await execute_tool("screen_customer", {
            "full_name": "Vladimir Putin",
            "nationality": "RU",
        })
        assert screen_result["pep_matches"] > 0
        assert screen_result["risk_level"] in ("high", "critical")

    async def test_media_customer_flow(self):
        """Screen a customer with adverse media hits."""
        screen_result = await execute_tool("screen_customer", {
            "full_name": "Najib Razak",
            "nationality": "MY",
        })
        assert screen_result["adverse_media_hits"] > 0

    async def test_multiple_screenings_tracked(self):
        """Multiple screenings should all be tracked."""
        names = ["John Smith", "Viktor Bout", "Vladimir Putin"]
        for name in names:
            await execute_tool("screen_customer", {"full_name": name})

        results, total = await db.list_screenings()
        assert total >= 3

    async def test_audit_trail_complete_for_screening(self):
        """Every screening generates audit entries."""
        audit = AuditTrail()

        screen_result = await execute_tool("screen_customer", {
            "full_name": "Test Audit User",
        })
        screening_id = screen_result["screening_id"]

        entries = await audit.get_trail("screening", screening_id)
        assert len(entries) >= 2  # created + completed
        actions = [e.action for e in entries]
        assert "created" in actions
        assert "completed" in actions

    async def test_concurrent_screenings_independent(self):
        """Two independent screenings don't interfere."""
        result1 = await execute_tool("screen_customer", {"full_name": "Person A"})
        result2 = await execute_tool("screen_customer", {"full_name": "Person B"})
        assert result1["screening_id"] != result2["screening_id"]
        assert result1["customer_id"] != result2["customer_id"]

    async def test_risk_score_tool_after_screening(self):
        """Calculate risk score using a completed screening."""
        screen = await execute_tool("screen_customer", {
            "full_name": "Viktor Bout",
            "nationality": "RU",
        })
        risk = await execute_tool("calculate_risk_score", {
            "customer_id": screen["customer_id"],
            "screening_id": screen["screening_id"],
        })
        assert "overall_score" in risk
        assert risk["overall_score"] >= 70

    async def test_transaction_analysis_standalone(self):
        """Run transaction analysis independently."""
        result = await execute_tool("analyze_transactions", {
            "customer_id": "standalone-test",
            "risk_profile": "suspicious",
            "period_days": 30,
        })
        assert result["total_transactions"] > 0
        assert result["customer_id"] == "standalone-test"
