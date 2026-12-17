"""Tests for the review workflow state machine."""

import pytest
from auth.review_workflow import InvalidTransitionError, review_workflow
from integrations.auth_db import db
from models.schemas import AuthStatus


class TestValidTransitions:
    def test_draft_can_submit(self):
        assert review_workflow.can_transition(AuthStatus.DRAFT, AuthStatus.SUBMITTED)

    def test_draft_can_cancel(self):
        assert review_workflow.can_transition(AuthStatus.DRAFT, AuthStatus.CANCELLED)

    def test_submitted_can_approve(self):
        assert review_workflow.can_transition(AuthStatus.SUBMITTED, AuthStatus.APPROVED)

    def test_submitted_can_deny(self):
        assert review_workflow.can_transition(AuthStatus.SUBMITTED, AuthStatus.DENIED)

    def test_denied_can_appeal(self):
        assert review_workflow.can_transition(AuthStatus.DENIED, AuthStatus.APPEAL)

    def test_appeal_can_approve(self):
        assert review_workflow.can_transition(AuthStatus.APPEAL, AuthStatus.APPROVED)

    def test_cancelled_is_terminal(self):
        transitions = review_workflow.get_valid_transitions(AuthStatus.CANCELLED)
        assert len(transitions) == 0

    def test_expired_is_terminal(self):
        transitions = review_workflow.get_valid_transitions(AuthStatus.EXPIRED)
        assert len(transitions) == 0


class TestInvalidTransitions:
    def test_cannot_approve_draft(self):
        assert not review_workflow.can_transition(AuthStatus.DRAFT, AuthStatus.APPROVED)

    def test_cannot_deny_draft(self):
        assert not review_workflow.can_transition(AuthStatus.DRAFT, AuthStatus.DENIED)

    def test_cannot_submit_approved(self):
        assert not review_workflow.can_transition(AuthStatus.APPROVED, AuthStatus.SUBMITTED)


class TestWorkflowActions:
    async def test_submit_draft(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await review_workflow.submit(sample_auth_request.id, "analyst")
        assert result.status == AuthStatus.SUBMITTED
        assert result.submitted_at is not None

    async def test_approve_submitted(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await review_workflow.submit(sample_auth_request.id, "analyst")
        result = await review_workflow.approve(sample_auth_request.id, "payer")
        assert result.status == AuthStatus.APPROVED

    async def test_deny_submitted(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await review_workflow.submit(sample_auth_request.id, "analyst")
        result = await review_workflow.deny(sample_auth_request.id, "payer", "Not medically necessary")
        assert result.status == AuthStatus.DENIED

    async def test_cancel_draft(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        result = await review_workflow.cancel(sample_auth_request.id, "provider")
        assert result.status == AuthStatus.CANCELLED

    async def test_invalid_transition_raises(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        with pytest.raises(InvalidTransitionError):
            await review_workflow.approve(sample_auth_request.id, "payer")

    async def test_nonexistent_request_raises(self):
        with pytest.raises(ValueError, match="not found"):
            await review_workflow.submit("nonexistent", "analyst")

    async def test_full_workflow(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await review_workflow.submit(sample_auth_request.id, "analyst")
        await review_workflow.start_review(sample_auth_request.id, "payer")
        result = await review_workflow.approve(sample_auth_request.id, "payer")
        assert result.status == AuthStatus.APPROVED

    async def test_denial_appeal_workflow(self, sample_auth_request):
        await db.create_auth_request(sample_auth_request)
        await review_workflow.submit(sample_auth_request.id, "analyst")
        await review_workflow.deny(sample_auth_request.id, "payer")

        # Transition to appeal
        req = await db.get_auth_request(sample_auth_request.id)
        await review_workflow.transition(
            sample_auth_request.id, AuthStatus.APPEAL, "provider", "Appealing denial"
        )
        req = await db.get_auth_request(sample_auth_request.id)
        assert req.status == AuthStatus.APPEAL
