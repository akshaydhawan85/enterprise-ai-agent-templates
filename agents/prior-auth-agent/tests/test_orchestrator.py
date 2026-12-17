"""Tests for the Bedrock Converse orchestrator."""

import pytest
from unittest.mock import MagicMock, patch

from agent.orchestrator import PriorAuthOrchestrator
from agent.system_prompt import SYSTEM_PROMPT
from agent.tools import TOOL_SPECS


class TestOrchestratorInit:
    def test_default_model(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = PriorAuthOrchestrator()
            assert orch.model_id == "anthropic.claude-sonnet-4-20250514"
            assert orch.max_rounds == 8

    def test_custom_model(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = PriorAuthOrchestrator(model_id="custom-model", max_rounds=5)
            assert orch.model_id == "custom-model"
            assert orch.max_rounds == 5

    def test_system_prompt_default(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = PriorAuthOrchestrator()
            assert orch.system_prompt == SYSTEM_PROMPT

    def test_graceful_bedrock_failure(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS credentials")
            orch = PriorAuthOrchestrator()
            assert orch.bedrock is None


class TestOrchestratorMessages:
    def test_build_messages_simple(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = PriorAuthOrchestrator()
            messages = orch._build_messages("Hello")
            assert len(messages) == 1
            assert messages[0]["role"] == "user"
            assert messages[0]["content"][0]["text"] == "Hello"

    def test_build_messages_with_history(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = MagicMock()
            orch = PriorAuthOrchestrator()
            history = [
                {"role": "user", "content": [{"text": "Previous"}]},
                {"role": "assistant", "content": [{"text": "Response"}]},
            ]
            messages = orch._build_messages("New message", history)
            assert len(messages) == 3
            assert messages[2]["content"][0]["text"] == "New message"


class TestOrchestratorMockMode:
    async def test_mock_mode_runs(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = PriorAuthOrchestrator()

            result = await orch.run("Review patient PAT-004 Robert Williams")
            assert "response" in result
            assert result["mock_mode"] is True
            assert len(result["tool_use_log"]) > 0

    async def test_mock_mode_identifies_patient(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = PriorAuthOrchestrator()

            result = await orch.run("Review Maria Garcia PAT-001")
            assert "Garcia" in result["response"]

    async def test_mock_mode_handles_unknown_patient(self):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.side_effect = Exception("No AWS")
            orch = PriorAuthOrchestrator()

            result = await orch.run("Review PAT-004")
            assert result["mock_mode"] is True


class TestOrchestratorWithBedrock:
    async def test_end_turn_response(self, mock_bedrock):
        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = PriorAuthOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Hello")
            assert result["response"] == "Mock prior auth analysis completed."
            assert result["rounds"] == 1

    async def test_tool_use_loop(self, mock_bedrock):
        tool_use_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "tool-1",
                            "name": "get_patient_record",
                            "input": {"patient_id": "PAT-001"},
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
            orch = PriorAuthOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Review patient PAT-001")
            assert result["rounds"] == 2
            assert len(result["tool_use_log"]) == 1
            assert result["tool_use_log"][0]["tool"] == "get_patient_record"

    async def test_max_rounds_reached(self, mock_bedrock):
        tool_use_response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": "tool-1",
                            "name": "get_patient_record",
                            "input": {"patient_id": "PAT-001"},
                        }
                    }],
                }
            },
            "stopReason": "tool_use",
        }
        mock_bedrock.converse.return_value = tool_use_response

        with patch("agent.orchestrator.boto3") as mock_boto:
            mock_boto.client.return_value = mock_bedrock
            orch = PriorAuthOrchestrator(max_rounds=3)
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
            orch = PriorAuthOrchestrator()
            orch.bedrock = mock_bedrock

            result = await orch.run("Test")
            assert result["mock_mode"] is True
