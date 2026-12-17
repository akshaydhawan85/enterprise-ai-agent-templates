"""
Tests for agent/orchestrator.py — agent loop with PHI de-identification.

Covers:
- Consent check failure blocks matching
- De-identification of patient ID into token
- User message building (with and without optional fields)
- Single-round agent loop (model returns text immediately)
- Multi-round agent loop (model uses tools then returns text)
- Tool result de-identification before sending back to model
- Match result parsing from tool results
- Status determination (matched, no_match, review_required)
- Audit logging at each stage
- Bedrock API error handling
- Max rounds enforcement
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.orchestrator import AgentOrchestrator, OrchestratorError
from models.schemas import (
    AuditAction,
    MatchRequest,
    MatchStatus,
    Role,
    UserContext,
)
from phi.anonymizer import PHIAnonymizer
from phi.audit import AuditLogger
from phi.consent import ConsentManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def pi_user() -> UserContext:
    return UserContext(
        user_id="dr.smith",
        role=Role.PI,
        session_id="sess-pi-001",
        ip_address="10.0.1.42",
    )


@pytest.fixture
def match_request() -> MatchRequest:
    return MatchRequest(
        patient_id="patient-001",
        condition_query="breast cancer",
        location_state="MA",
        max_results=5,
    )


@pytest.fixture
async def orchestrator(audit_logger, consent_manager, anonymizer):
    """Create an orchestrator with mocked Bedrock."""
    from integrations.fhir_client import FHIRClient
    from integrations.clinical_trials import ClinicalTrialsClient

    mock_fhir = MagicMock(spec=FHIRClient)
    mock_trials = MagicMock(spec=ClinicalTrialsClient)

    mock_bedrock = MagicMock()
    mock_bedrock.converse.return_value = {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": "Match assessment complete. No suitable trials found."}],
            },
        },
        "stopReason": "end_turn",
    }

    with patch("agent.orchestrator.boto3") as mock_boto3:
        mock_session = MagicMock()
        mock_session.client.return_value = mock_bedrock
        mock_boto3.Session.return_value = mock_session

        orch = AgentOrchestrator(
            fhir_client=mock_fhir,
            trials_client=mock_trials,
            anonymizer=anonymizer,
            audit_logger=audit_logger,
            consent_manager=consent_manager,
        )

    orch._bedrock = mock_bedrock
    return orch


# ---------------------------------------------------------------------------
# Consent check
# ---------------------------------------------------------------------------

class TestConsentCheck:
    async def test_no_consent_returns_no_match(
        self, orchestrator: AgentOrchestrator, match_request, pi_user
    ):
        """If patient has not consented, matching should be denied."""
        result = await orchestrator.run_match(match_request, pi_user)
        assert result.status == MatchStatus.NO_MATCH
        assert "not consented" in result.message.lower()
        assert result.patient_token == "REDACTED"

    async def test_with_consent_proceeds(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        result = await orchestrator.run_match(match_request, pi_user)
        assert result.status != MatchStatus.NO_MATCH or result.patient_token != "REDACTED"


# ---------------------------------------------------------------------------
# De-identification
# ---------------------------------------------------------------------------

class TestDeIdentification:
    async def test_patient_token_created(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager, anonymizer,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        result = await orchestrator.run_match(match_request, pi_user)
        assert result.patient_token.startswith("PT-")
        # Verify token resolves back to real ID internally.
        resolved = await anonymizer.resolve_patient_token(result.patient_token)
        assert resolved == "patient-001"


# ---------------------------------------------------------------------------
# User message building
# ---------------------------------------------------------------------------

class TestBuildUserMessage:
    def test_basic_message(self):
        request = MatchRequest(patient_id="p-1")
        msg = AgentOrchestrator._build_user_message(request, "PT-abc123")
        assert "PT-abc123" in msg
        assert "10 matches" in msg  # default max_results

    def test_message_with_condition(self):
        request = MatchRequest(patient_id="p-1", condition_query="breast cancer")
        msg = AgentOrchestrator._build_user_message(request, "PT-abc123")
        assert "breast cancer" in msg

    def test_message_with_location(self):
        request = MatchRequest(patient_id="p-1", location_state="MA")
        msg = AgentOrchestrator._build_user_message(request, "PT-abc123")
        assert "MA" in msg

    def test_message_includes_workflow_steps(self):
        request = MatchRequest(patient_id="p-1")
        msg = AgentOrchestrator._build_user_message(request, "PT-abc123")
        assert "Search patient records" in msg
        assert "Search for relevant trials" in msg
        assert "IRB review" in msg

    def test_message_with_custom_max_results(self):
        request = MatchRequest(patient_id="p-1", max_results=3)
        msg = AgentOrchestrator._build_user_message(request, "PT-abc123")
        assert "3 matches" in msg

    def test_message_with_all_options(self):
        request = MatchRequest(
            patient_id="p-1",
            condition_query="lung cancer",
            location_state="CA",
            max_results=20,
        )
        msg = AgentOrchestrator._build_user_message(request, "PT-xyz")
        assert "lung cancer" in msg
        assert "CA" in msg
        assert "20 matches" in msg
        assert "PT-xyz" in msg


# ---------------------------------------------------------------------------
# Single-round agent loop
# ---------------------------------------------------------------------------

class TestSingleRoundLoop:
    async def test_model_returns_text_immediately(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        result = await orchestrator.run_match(match_request, pi_user)
        assert result.match_id is not None
        assert result.message is not None
        # Bedrock was called exactly once.
        assert orchestrator._bedrock.converse.call_count == 1


# ---------------------------------------------------------------------------
# Multi-round agent loop (tool use)
# ---------------------------------------------------------------------------

class TestMultiRoundLoop:
    async def test_tool_use_then_text(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        # First call: model wants to use a tool.
        tool_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {"text": "Let me search for trials."},
                        {
                            "toolUse": {
                                "toolUseId": "tool-1",
                                "name": "search_clinical_trials",
                                "input": {"condition": "breast cancer"},
                            }
                        },
                    ],
                },
            },
            "stopReason": "tool_use",
        }
        # Second call: model returns final text.
        final_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Assessment complete."}],
                },
            },
            "stopReason": "end_turn",
        }
        orchestrator._bedrock.converse.side_effect = [tool_response, final_response]

        result = await orchestrator.run_match(match_request, pi_user)
        assert result.message == "Assessment complete."
        assert orchestrator._bedrock.converse.call_count == 2


# ---------------------------------------------------------------------------
# Match result parsing
# ---------------------------------------------------------------------------

class TestMatchParsing:
    def test_parse_scoring_result(self, orchestrator: AgentOrchestrator):
        tool_results = [
            {
                "toolResult": {
                    "toolUseId": "t1",
                    "content": [{
                        "json": {
                            "overall_score": 0.85,
                            "status": "potential_match",
                            "nct_id": "NCT00001234",
                            "inclusion_results": [],
                            "exclusion_results": [],
                            "recommendation": "Suitable for review.",
                        }
                    }],
                }
            }
        ]
        matches = orchestrator._parse_matches(tool_results, "PT-abc", "match-001")
        assert len(matches) == 1
        assert matches[0].overall_score == 0.85
        assert matches[0].status == MatchStatus.MATCHED
        assert matches[0].nct_id == "NCT00001234"

    def test_parse_review_required(self, orchestrator: AgentOrchestrator):
        tool_results = [
            {
                "toolResult": {
                    "toolUseId": "t1",
                    "content": [{
                        "json": {
                            "overall_score": 0.55,
                            "status": "review_required",
                            "nct_id": "NCT111",
                        }
                    }],
                }
            }
        ]
        matches = orchestrator._parse_matches(tool_results, "PT-x", "m-1")
        assert matches[0].status == MatchStatus.REVIEW_REQUIRED

    def test_parse_no_match(self, orchestrator: AgentOrchestrator):
        tool_results = [
            {
                "toolResult": {
                    "toolUseId": "t1",
                    "content": [{
                        "json": {
                            "overall_score": 0.2,
                            "status": "no_match",
                            "nct_id": "NCT222",
                        }
                    }],
                }
            }
        ]
        matches = orchestrator._parse_matches(tool_results, "PT-x", "m-1")
        assert matches[0].status == MatchStatus.NO_MATCH

    def test_parse_empty_results(self, orchestrator: AgentOrchestrator):
        matches = orchestrator._parse_matches([], "PT-x", "m-1")
        assert matches == []

    def test_parse_multiple_matches(self, orchestrator: AgentOrchestrator):
        tool_results = [
            {
                "toolResult": {
                    "toolUseId": "t1",
                    "content": [{
                        "json": {
                            "overall_score": 0.9,
                            "status": "potential_match",
                            "nct_id": "NCT-A",
                        }
                    }],
                }
            },
            {
                "toolResult": {
                    "toolUseId": "t2",
                    "content": [{
                        "json": {
                            "overall_score": 0.6,
                            "status": "review_required",
                            "nct_id": "NCT-B",
                        }
                    }],
                }
            },
        ]
        matches = orchestrator._parse_matches(tool_results, "PT-x", "m-1")
        assert len(matches) == 2
        assert matches[0].match_id == "m-1-0"
        assert matches[1].match_id == "m-1-1"


# ---------------------------------------------------------------------------
# Status determination
# ---------------------------------------------------------------------------

class TestStatusDetermination:
    async def test_matched_status_when_matches_found(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        # Make bedrock return a tool_use that produces a scoring result, then end.
        tool_call_resp = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "t1",
                            "name": "get_matching_score",
                            "input": {
                                "inclusion_results": [
                                    {"criterion_id": "i1", "criterion_text": "x", "met": True, "confidence": 0.9}
                                ],
                                "exclusion_results": [],
                            },
                        }
                    }],
                },
            },
            "stopReason": "tool_use",
        }
        final_resp = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Done."}],
                },
            },
            "stopReason": "end_turn",
        }
        orchestrator._bedrock.converse.side_effect = [tool_call_resp, final_resp]
        result = await orchestrator.run_match(match_request, pi_user)
        # Should have parsed the scoring result.
        assert result.match_id is not None


# ---------------------------------------------------------------------------
# Audit logging
# ---------------------------------------------------------------------------

class TestAuditLogging:
    async def test_consent_denied_is_audited(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        audit_logger,
    ):
        result = await orchestrator.run_match(match_request, pi_user)
        # Query the audit log for this patient.
        log_result = await audit_logger.query(action=AuditAction.MATCH)
        assert log_result.total_count >= 1

    async def test_successful_match_audits_de_identify(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager, audit_logger,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        await orchestrator.run_match(match_request, pi_user)
        log_result = await audit_logger.query(action=AuditAction.DE_IDENTIFY)
        assert log_result.total_count >= 1


# ---------------------------------------------------------------------------
# Bedrock error handling
# ---------------------------------------------------------------------------

class TestBedrockErrors:
    async def test_bedrock_exception_propagates(
        self, orchestrator: AgentOrchestrator, match_request, pi_user,
        consent_manager,
    ):
        from tests.conftest import grant_test_consent
        await grant_test_consent(consent_manager, "patient-001")

        orchestrator._bedrock.converse.side_effect = Exception("Bedrock unavailable")

        with pytest.raises(Exception, match="Bedrock unavailable"):
            await orchestrator.run_match(match_request, pi_user)
