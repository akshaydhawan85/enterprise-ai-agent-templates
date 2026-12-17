"""Tests for the Bedrock Converse orchestrator."""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from agent.orchestrator import KYCAMLOrchestrator
from agent.system_prompt import SYSTEM_PROMPT
from agent.tools import TOOL_SPECS


class TestOrchestratorInit:
    def test_default_model(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = KYCAMLOrchestrator()
            assert orch.model_id == "anthropic.claude-sonnet-4-20250514"
            assert orch.max_rounds == 8

    def test_custom_model(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = KYCAMLOrchestrator(model_id="custom-model", max_rounds=5)
            assert orch.model_id == "custom-model"
            assert orch.max_rounds == 5

    def test_system_prompt_default(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = KYCAMLOrchestrator()
            assert orch.system_prompt == SYSTEM_PROMPT

    def test_graceful_bedrock_failure(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS credentials")
            orch = KYCAMLOrchestrator()
            assert orch.bedrock is None


class TestOrchestratorMessages:
    def test_build_messages_simple(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = KYCAMLOrchestrator()
            messages = orch._build_messages("Hello")
            assert len(messages) == 1
            assert messages[0]["role"] == "user"
            assert messages[0]["content"][0]["text"] == "Hello"

    def test_build_messages_with_history(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = KYCAMLOrchestrator()
            history = [
                {"role": "user", "content": [{"text": "Previous"}]},
                {"role": "assistant", "content": [{"text": "Response"}]},
            ]
            messages = orch._build_messages("New message", history)
            assert len(messages) == 3
            assert messages[2]["content"][0]["text"] == "New message"


class TestOrchestratorMockMode:
    async def test_mock_mode_runs_screening(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = KYCAMLOrchestrator()

            result = await orch.run("Screen Viktor Bout")
            assert "response" in result
            assert result["mock_mode"] is True
            assert len(result["tool_use_log"]) > 0

    async def test_mock_mode_returns_risk_info(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = KYCAMLOrchestrator()

            result = await orch.run("Screen John Smith")
            assert "Risk Score" in result["response"] or "risk_score" in str(result["tool_use_log"])

    async def test_mock_mode_handles_various_prompts(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = KYCAMLOrchestrator()

            # Different prompt formats
            result1 = await orch.run("check Viktor Bout")
            assert result1["mock_mode"] is True

            result2 = await orch.run("analyze Vladimir Putin")
            assert result2["mock_mode"] is True


class TestOrchestratorWithBedrock:
    async def test_end_turn_response(self, mock_bedrock):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = KYCAMLOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Hello")
            assert result["response"] == "Mock screening analysis completed."
            assert result["rounds"] == 1

    async def test_tool_use_loop(self, mock_bedrock):
        # First call returns tool_use, second returns end_turn
        tool_use_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "tool-1",
                            "name": "check_sanctions",
                            "input": {"name": "Viktor Bout"},
                        }
                    }],
                }
            },
            "stopReason": "tool_use",
        }
        end_turn_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Analysis complete."}],
                }
            },
            "stopReason": "end_turn",
            "usage": {"inputTokens": 100, "outputTokens": 200},
        }

        mock_bedrock.converse.side_effect = [tool_use_response, end_turn_response]

        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = KYCAMLOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Screen Viktor Bout")
            assert result["rounds"] == 2
            assert len(result["tool_use_log"]) == 1
            assert result["tool_use_log"][0]["tool"] == "check_sanctions"

    async def test_max_rounds_reached(self, mock_bedrock):
        # Always return tool_use to force max rounds
        tool_use_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "tool-1",
                            "name": "check_sanctions",
                            "input": {"name": "Test"},
                        }
                    }],
                }
            },
            "stopReason": "tool_use",
        }
        mock_bedrock.converse.return_value = tool_use_response

        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = KYCAMLOrchestrator(max_rounds=3)
            orch.bedrock = mock_bedrock

            result = await orch.run("Test")
            assert result["rounds"] == 3
            assert result["max_rounds_reached"] is True

    async def test_api_error_returns_mock(self, mock_bedrock):
        from botocore.exceptions import ClientError

        mock_bedrock.converse.side_effect = ClientError(
            {"Error": {"Code": "ThrottlingException", "Message": "Rate exceeded"}},
            "Converse"
        )

        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = KYCAMLOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Test")
            # Should fall back to mock mode
            assert result["mock_mode"] is True

    async def test_tool_execution_error_handled(self, mock_bedrock):
        tool_use_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "tool-1",
                            "name": "generate_sar",
                            "input": {"case_id": "nonexistent"},
                        }
                    }],
                }
            },
            "stopReason": "tool_use",
        }
        end_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Error handled."}],
                }
            },
            "stopReason": "end_turn",
        }
        mock_bedrock.converse.side_effect = [tool_use_response, end_response]

        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = KYCAMLOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Generate SAR")
            assert len(result["tool_use_log"]) == 1
            assert result["tool_use_log"][0]["status"] == "error"
