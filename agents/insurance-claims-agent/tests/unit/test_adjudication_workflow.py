"""
Tests for the adjudication workflow — authority limits, status transitions, settlement calculation.
"""

import pytest
from decimal import Decimal

from auth.adjudication_workflow import (
    determine_authority_level,
    check_authority,
    validate_status_transition,
    get_workflow_stage,
    calculate_settlement_offer,
    AUTHORITY_LIMITS,
    VALID_TRANSITIONS,
)
from models.schemas import AuthorityLevel, ClaimStatus


class TestAuthorityLevels:
    def test_auto_under_10k(self):
        assert determine_authority_level(Decimal("5000")) == AuthorityLevel.AUTO

    def test_auto_at_10k(self):
        assert determine_authority_level(Decimal("10000")) == AuthorityLevel.AUTO

    def test_supervisor_over_10k(self):
        assert determine_authority_level(Decimal("10001")) == AuthorityLevel.SUPERVISOR

    def test_supervisor_at_50k(self):
        assert determine_authority_level(Decimal("50000")) == AuthorityLevel.SUPERVISOR

    def test_manager_over_50k(self):
        assert determine_authority_level(Decimal("50001")) == AuthorityLevel.MANAGER

    def test_manager_at_250k(self):
        assert determine_authority_level(Decimal("250000")) == AuthorityLevel.MANAGER

    def test_director_over_250k(self):
        assert determine_authority_level(Decimal("250001")) == AuthorityLevel.DIRECTOR

    def test_director_large_amount(self):
        assert determine_authority_level(Decimal("5000000")) == AuthorityLevel.DIRECTOR


class TestAuthorityCheck:
    def test_adjuster_can_approve_small(self):
        result = check_authority(amount=Decimal("5000"), approver_level=AuthorityLevel.ADJUSTER)
        assert result["authorized"]

    def test_adjuster_cannot_approve_large(self):
        result = check_authority(amount=Decimal("25000"), approver_level=AuthorityLevel.ADJUSTER)
        assert not result["authorized"]

    def test_supervisor_can_approve_mid(self):
        result = check_authority(amount=Decimal("30000"), approver_level=AuthorityLevel.SUPERVISOR)
        assert result["authorized"]

    def test_manager_can_approve_large(self):
        result = check_authority(amount=Decimal("150000"), approver_level=AuthorityLevel.MANAGER)
        assert result["authorized"]

    def test_director_can_approve_anything(self):
        result = check_authority(amount=Decimal("1000000"), approver_level=AuthorityLevel.DIRECTOR)
        assert result["authorized"]

    def test_higher_authority_can_approve_lower(self):
        result = check_authority(amount=Decimal("5000"), approver_level=AuthorityLevel.DIRECTOR)
        assert result["authorized"]


class TestStatusTransitions:
    def test_fnol_to_investigation(self):
        result = validate_status_transition(ClaimStatus.FNOL, ClaimStatus.UNDER_INVESTIGATION)
        assert result["valid"]

    def test_fnol_to_denied(self):
        result = validate_status_transition(ClaimStatus.FNOL, ClaimStatus.DENIED)
        assert result["valid"]

    def test_fnol_cannot_skip_to_settled(self):
        result = validate_status_transition(ClaimStatus.FNOL, ClaimStatus.SETTLED)
        assert not result["valid"]

    def test_investigation_to_evaluation(self):
        result = validate_status_transition(ClaimStatus.UNDER_INVESTIGATION, ClaimStatus.EVALUATION)
        assert result["valid"]

    def test_evaluation_to_negotiation(self):
        result = validate_status_transition(ClaimStatus.EVALUATION, ClaimStatus.NEGOTIATION)
        assert result["valid"]

    def test_negotiation_to_settled(self):
        result = validate_status_transition(ClaimStatus.NEGOTIATION, ClaimStatus.SETTLED)
        assert result["valid"]

    def test_closed_to_reopened(self):
        result = validate_status_transition(ClaimStatus.CLOSED, ClaimStatus.REOPENED)
        assert result["valid"]

    def test_closed_cannot_go_to_fnol(self):
        result = validate_status_transition(ClaimStatus.CLOSED, ClaimStatus.FNOL)
        assert not result["valid"]

    def test_valid_transitions_lists_options(self):
        result = validate_status_transition(ClaimStatus.FNOL, ClaimStatus.SETTLED)
        assert len(result["valid_transitions"]) > 0

    def test_all_statuses_have_transitions(self):
        for status in ClaimStatus:
            assert status in VALID_TRANSITIONS


class TestWorkflowStage:
    def test_fnol_stage(self):
        stage = get_workflow_stage(ClaimStatus.FNOL)
        assert stage["stage"] == 1
        assert len(stage["required_actions"]) > 0

    def test_investigation_stage(self):
        stage = get_workflow_stage(ClaimStatus.UNDER_INVESTIGATION)
        assert stage["stage"] == 2
        assert "Collect all relevant documents" in stage["required_actions"]

    def test_evaluation_stage(self):
        stage = get_workflow_stage(ClaimStatus.EVALUATION)
        assert stage["stage"] == 3

    def test_closed_stage(self):
        stage = get_workflow_stage(ClaimStatus.CLOSED)
        assert stage["stage"] == 7

    def test_all_statuses_have_stage_info(self):
        for status in ClaimStatus:
            stage = get_workflow_stage(status)
            assert "name" in stage
            assert "required_actions" in stage


class TestSettlementCalculation:
    def test_basic_calculation(self):
        result = calculate_settlement_offer(total_damages=Decimal("50000"))
        offer = Decimal(result["offer_amount"])
        assert offer > 0
        assert offer <= Decimal("50000")

    def test_liability_reduction(self):
        full = calculate_settlement_offer(total_damages=Decimal("50000"), liability_pct=100)
        partial = calculate_settlement_offer(total_damages=Decimal("50000"), liability_pct=70)
        assert Decimal(partial["offer_amount"]) < Decimal(full["offer_amount"])

    def test_deductible_applied(self):
        without = calculate_settlement_offer(total_damages=Decimal("50000"), deductible=Decimal("0"))
        with_ded = calculate_settlement_offer(total_damages=Decimal("50000"), deductible=Decimal("500"))
        assert Decimal(with_ded["offer_amount"]) < Decimal(without["offer_amount"])

    def test_coverage_limit_cap(self):
        result = calculate_settlement_offer(
            total_damages=Decimal("200000"),
            coverage_limit=Decimal("100000"),
        )
        # After negotiation factor, should be less than limit
        assert Decimal(result["capped_amount"]) <= Decimal("100000")

    def test_subrogation_credit(self):
        without = calculate_settlement_offer(total_damages=Decimal("50000"))
        with_subro = calculate_settlement_offer(
            total_damages=Decimal("50000"),
            subrogation_credit=Decimal("10000"),
        )
        assert Decimal(with_subro["offer_amount"]) < Decimal(without["offer_amount"])

    def test_authority_determined(self):
        small = calculate_settlement_offer(total_damages=Decimal("5000"))
        assert small["auto_approvable"]

        large = calculate_settlement_offer(total_damages=Decimal("100000"))
        assert not large["auto_approvable"]
        assert large["authority_required"] in ("supervisor", "manager", "director")

    def test_negotiation_factor(self):
        result = calculate_settlement_offer(
            total_damages=Decimal("50000"),
            negotiation_factor=Decimal("1.0"),
        )
        # With factor of 1.0, offer should equal after-deductible amount
        assert Decimal(result["offer_amount"]) == Decimal(result["after_subrogation"])

    def test_zero_damages(self):
        result = calculate_settlement_offer(total_damages=Decimal("0"))
        assert Decimal(result["offer_amount"]) == Decimal("0")
