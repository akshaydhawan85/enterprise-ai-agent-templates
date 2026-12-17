"""
Tests for the SupervisorAgent — multi-agent routing, classification,
dispatch, and merge.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.conftest import make_bedrock_response, make_bedrock_tool_use_response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _classification_response(specialists: list[str], priority: str = "high") -> dict:
    payload = {
        "specialists": specialists,
        "reasoning": "Test reasoning.",
        "priority": priority,
    }
    return make_bedrock_response(json.dumps(payload))


def _merge_response(text: str = "Merged executive summary.") -> dict:
    return make_bedrock_response(text)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestClassification:
    @pytest.mark.asyncio
    async def test_classify_routes_to_risk_analyst(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=_classification_response(["risk_analyst"])
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            result = await sup._classify("What is the risk of this typhoon?")
            assert "risk_analyst" in result["specialists"]

    @pytest.mark.asyncio
    async def test_classify_routes_to_multiple_specialists(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=_classification_response(
                    ["risk_analyst", "inventory_planner", "logistics_coordinator"]
                )
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            result = await sup._classify("Full supply chain disruption analysis")
            assert len(result["specialists"]) == 3

    @pytest.mark.asyncio
    async def test_classify_handles_parse_error(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=make_bedrock_response("not valid json {{{")
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            result = await sup._classify("test query")
            # Should default to all specialists
            assert len(result["specialists"]) == 3

    @pytest.mark.asyncio
    async def test_classify_filters_invalid_specialist_names(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            payload = {
                "specialists": ["risk_analyst", "bogus_agent"],
                "reasoning": "test",
                "priority": "low",
            }
            client.converse = MagicMock(
                return_value=make_bedrock_response(json.dumps(payload))
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            result = await sup._classify("test query")
            assert "risk_analyst" in result["specialists"]
            assert "bogus_agent" not in result["specialists"]


class TestDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_calls_specialist(self):
        with patch("agent.supervisor.boto3"):
            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            mock_specialist = AsyncMock()
            mock_specialist.analyse = AsyncMock(return_value={
                "analysis": "Risk is moderate.", "severity": 3,
            })
            sup.specialists = {"risk_analyst": mock_specialist}

            results = await sup._dispatch(["risk_analyst"], "test query")
            assert "risk_analyst" in results
            assert results["risk_analyst"]["analysis"] == "Risk is moderate."

    @pytest.mark.asyncio
    async def test_dispatch_handles_specialist_error(self):
        with patch("agent.supervisor.boto3"):
            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            mock_specialist = AsyncMock()
            mock_specialist.analyse = AsyncMock(side_effect=RuntimeError("API down"))
            sup.specialists = {"risk_analyst": mock_specialist}

            results = await sup._dispatch(["risk_analyst"], "test query")
            assert results["risk_analyst"]["error"] is True

    @pytest.mark.asyncio
    async def test_dispatch_skips_unknown_specialist(self):
        with patch("agent.supervisor.boto3"):
            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.specialists = {}

            results = await sup._dispatch(["nonexistent_specialist"], "test query")
            assert len(results) == 0


class TestMerge:
    @pytest.mark.asyncio
    async def test_merge_produces_response(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(
                return_value=_merge_response("Executive summary: moderate risk.")
            )
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            result = await sup._merge(
                "test query",
                {"specialists": ["risk_analyst"], "priority": "high"},
                {"risk_analyst": {"analysis": "Risk is moderate."}},
            )
            assert "Executive summary" in result


class TestHandleQuery:
    @pytest.mark.asyncio
    async def test_full_pipeline(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            # First call: classify. Second call: merge.
            client.converse = MagicMock(side_effect=[
                _classification_response(["risk_analyst"]),
                _merge_response("Full pipeline response."),
            ])
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"
            sup._sessions = {}

            mock_specialist = AsyncMock()
            mock_specialist.analyse = AsyncMock(return_value={"analysis": "Test."})
            sup.specialists = {"risk_analyst": mock_specialist}

            result = await sup.handle_query("What is the risk?")
            assert "response" in result
            assert "session_id" in result
            assert result["classification"]["specialists"] == ["risk_analyst"]

    @pytest.mark.asyncio
    async def test_session_history_preserved(self):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(side_effect=[
                _classification_response(["risk_analyst"]),
                _merge_response("First response."),
                _classification_response(["risk_analyst"]),
                _merge_response("Second response with context."),
            ])
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"
            sup._sessions = {}

            mock_specialist = AsyncMock()
            mock_specialist.analyse = AsyncMock(return_value={"analysis": "Test."})
            sup.specialists = {"risk_analyst": mock_specialist}

            r1 = await sup.handle_query("First question", session_id="sess-1")
            r2 = await sup.handle_query("Follow-up", session_id="sess-1")

            assert len(sup._sessions["sess-1"]) == 4  # 2 user + 2 assistant


class TestHandleDisruption:
    @pytest.mark.asyncio
    async def test_escalation_severity_4(self, sample_disruption_data):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            # risk analyse -> merge
            client.converse = MagicMock(return_value=_merge_response("Disruption response."))
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            risk = AsyncMock()
            risk.analyse = AsyncMock(return_value={
                "analysis": "Severity 4 - high impact.",
                "severity": 4,
                "recommendations": ["Activate alternatives"],
            })
            inv = AsyncMock()
            inv.analyse = AsyncMock(return_value={"analysis": "Inventory low."})
            log = AsyncMock()
            log.analyse = AsyncMock(return_value={"analysis": "Reroute needed."})

            sup.specialists = {
                "risk_analyst": risk,
                "inventory_planner": inv,
                "logistics_coordinator": log,
            }

            result = await sup.handle_disruption(sample_disruption_data)
            assert result["severity"] == 4
            # Severity 4 -> all 3 specialists
            assert "logistics_coordinator" in result["classification"]["specialists"]

    @pytest.mark.asyncio
    async def test_low_severity_only_risk(self, sample_disruption_data):
        with patch("agent.supervisor.boto3") as mock_boto:
            client = MagicMock()
            client.converse = MagicMock(return_value=_merge_response("Low impact."))
            mock_boto.client.return_value = client

            from agent.supervisor import SupervisorAgent

            sup = SupervisorAgent.__new__(SupervisorAgent)
            sup.bedrock = client
            sup.fast_model = "test-model"

            risk = AsyncMock()
            risk.analyse = AsyncMock(return_value={
                "analysis": "Severity 2 - low impact.",
                "severity": 2,
                "recommendations": ["Monitor situation"],
            })
            inv = AsyncMock()
            inv.analyse = AsyncMock(return_value={"analysis": "Not needed."})

            sup.specialists = {
                "risk_analyst": risk,
                "inventory_planner": inv,
                "logistics_coordinator": AsyncMock(),
            }

            result = await sup.handle_disruption(sample_disruption_data)
            assert result["severity"] == 2
            # Severity 2 -> only risk_analyst
            assert result["classification"]["specialists"] == ["risk_analyst"]
