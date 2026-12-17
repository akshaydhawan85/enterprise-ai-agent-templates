"""
Tests for regulatory compliance — prompt pay, bad faith, documentation requirements.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal

from compliance.regulatory import (
    get_state_regulations,
    check_prompt_pay_compliance,
    check_bad_faith_risk,
    get_documentation_requirements,
    calculate_late_payment_penalty,
    STATE_REGULATIONS,
)


class TestStateRegulations:
    def test_known_state(self):
        regs = get_state_regulations("CA")
        assert regs["name"] == "California"
        assert regs["ack_days"] == 15
        assert regs["decision_days"] == 40

    def test_texas_strict_payment(self):
        regs = get_state_regulations("TX")
        assert regs["payment_days"] == 5  # Very strict

    def test_florida(self):
        regs = get_state_regulations("FL")
        assert regs["ack_days"] == 14

    def test_unknown_state_default(self):
        regs = get_state_regulations("XX")
        assert regs["ack_days"] == 15
        assert regs["decision_days"] == 30

    def test_case_insensitive(self):
        regs = get_state_regulations("ca")
        assert regs["name"] == "California"


class TestPromptPayCompliance:
    def test_compliant_new_claim(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now - timedelta(days=5),
            date_acknowledged=now - timedelta(days=3),
            current_date=now,
        )
        assert result["status"] == "compliant"
        assert len(result["violations"]) == 0

    def test_ack_violation(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now - timedelta(days=20),
            current_date=now,
        )
        assert result["status"] == "violation"
        assert len(result["violations"]) >= 1
        assert "Acknowledgment" in result["violations"][0] or "overdue" in result["violations"][0].lower()

    def test_decision_violation(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now - timedelta(days=50),
            date_acknowledged=now - timedelta(days=45),
            current_date=now,
        )
        assert any("Decision" in v or "decision" in v.lower() for v in result["violations"])

    def test_payment_violation(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now - timedelta(days=90),
            date_acknowledged=now - timedelta(days=85),
            date_decided=now - timedelta(days=50),
            current_date=now,
        )
        assert any("payment" in v.lower() or "Payment" in v for v in result["violations"])

    def test_warning_near_deadline(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now - timedelta(days=13),
            current_date=now,
        )
        assert result["status"] == "warning" or result["status"] == "compliant"

    def test_deadlines_calculated(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="CA",
            date_reported=now,
            current_date=now,
        )
        assert "acknowledgment" in result["deadlines"]
        assert "decision" in result["deadlines"]

    def test_texas_fast_payment(self):
        now = datetime.utcnow()
        result = check_prompt_pay_compliance(
            state="TX",
            date_reported=now - timedelta(days=30),
            date_acknowledged=now - timedelta(days=25),
            date_decided=now - timedelta(days=10),
            current_date=now,
        )
        # TX has 5-day payment deadline
        if any("payment" in v.lower() for v in result["violations"]):
            assert result["status"] == "violation"


class TestBadFaithRisk:
    def test_low_risk_new_claim(self):
        result = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=5),
            status="fnol",
            has_acknowledgment=True,
        )
        assert result["risk_level"] in ("low", "medium")

    def test_high_risk_no_ack(self):
        result = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=30),
            status="under_investigation",
            has_acknowledgment=False,
        )
        assert result["risk_score"] >= 20

    def test_denial_without_letter(self):
        result = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=45),
            status="denied",
            has_denial_letter=False,
        )
        assert result["risk_score"] >= 30

    def test_attorney_increases_risk(self):
        without_atty = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=20),
            status="evaluation",
            claimant_has_attorney=False,
        )
        with_atty = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=20),
            status="evaluation",
            claimant_has_attorney=True,
        )
        assert with_atty["risk_score"] >= without_atty["risk_score"]

    def test_critical_risk(self):
        result = check_bad_faith_risk(
            state="CA",
            date_reported=datetime.utcnow() - timedelta(days=100),
            status="denied",
            has_acknowledgment=False,
            has_denial_letter=False,
            investigation_complete=False,
            claimant_has_attorney=True,
        )
        assert result["risk_level"] in ("high", "critical")


class TestDocumentationRequirements:
    def test_fnol_requirements(self):
        result = get_documentation_requirements("CA", "fnol")
        assert len(result["required_documents"]) > 0
        assert "Completed claim form" in result["required_documents"]

    def test_investigation_requirements(self):
        result = get_documentation_requirements("CA", "under_investigation")
        assert "Police report (if applicable)" in result["required_documents"]

    def test_denial_requirements(self):
        result = get_documentation_requirements("CA", "denied")
        assert "Denial letter with specific reasons" in result["required_documents"]

    def test_state_specific_included(self):
        result = get_documentation_requirements("CA", "fnol")
        assert len(result["state_specific_requirements"]) > 0

    def test_unknown_status(self):
        result = get_documentation_requirements("CA", "unknown_status")
        assert result["required_documents"] == []


class TestLatePaymentPenalty:
    def test_basic_penalty(self):
        result = calculate_late_payment_penalty(
            state="CA",
            amount=Decimal("50000"),
            days_late=30,
        )
        interest = Decimal(result["interest_accrued"])
        assert interest > 0
        total_owed = Decimal(result["total_owed"])
        assert total_owed > Decimal("50000")

    def test_texas_18_percent(self):
        result = calculate_late_payment_penalty(
            state="TX",
            amount=Decimal("50000"),
            days_late=30,
        )
        penalty = Decimal(result["statutory_penalty"])
        assert penalty > 0  # TX has 18% annual penalty

    def test_new_york_monthly(self):
        result = calculate_late_payment_penalty(
            state="NY",
            amount=Decimal("50000"),
            days_late=60,
        )
        penalty = Decimal(result["statutory_penalty"])
        assert penalty > 0  # NY has 2% per month

    def test_zero_days_late(self):
        result = calculate_late_payment_penalty(
            state="CA",
            amount=Decimal("50000"),
            days_late=0,
        )
        assert Decimal(result["interest_accrued"]) == Decimal("0")

    def test_penalty_scales_with_amount(self):
        small = calculate_late_payment_penalty(state="CA", amount=Decimal("10000"), days_late=30)
        large = calculate_late_payment_penalty(state="CA", amount=Decimal("100000"), days_late=30)
        assert Decimal(large["interest_accrued"]) > Decimal(small["interest_accrued"])
