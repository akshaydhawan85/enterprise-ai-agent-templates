"""The orchestrator runs unchanged on Anthropic and OpenAI through the model gateway (no network)."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.orchestrator import KYCAMLOrchestrator
from model_gateway import Gateway, create_client

ANTHROPIC = (
    "anthropic", {"ANTHROPIC_API_KEY": "k", "ANTHROPIC_MODEL": "m"},
    [{"content": [{"type": "tool_use", "id": "t1", "name": "screen_sanctions", "input": {"name": "Viktor Bout"}}],
      "stop_reason": "tool_use", "usage": {"input_tokens": 5, "output_tokens": 5}},
     {"content": [{"type": "text", "text": "Sanctions hit: escalate to an analyst."}],
      "stop_reason": "end_turn", "usage": {"input_tokens": 9, "output_tokens": 7}}],
)
OPENAI = (
    "openai", {"OPENAI_API_KEY": "k", "OPENAI_MODEL": "m"},
    [{"choices": [{"message": {"content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "screen_sanctions", "arguments": json.dumps({"name": "Viktor Bout"})}}]},
        "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}},
     {"choices": [{"message": {"content": "Sanctions hit: escalate to an analyst."}, "finish_reason": "stop"}],
      "usage": {"prompt_tokens": 9, "completion_tokens": 7}}],
)


@pytest.mark.parametrize("provider,env,replies", [ANTHROPIC, OPENAI], ids=["anthropic", "openai"])
async def test_orchestrator_tool_loop_on_other_providers(provider, env, replies):
    sent = []

    def transport(url, headers, body):
        sent.append(body)
        return replies[len(sent) - 1]

    factory = lambda **_: Gateway(provider, transport=transport, env=env)  # noqa: E731
    with patch("agent.orchestrator.create_client", side_effect=factory), \
            patch("agent.orchestrator.execute_tool", new=AsyncMock(return_value={"hit": True})) as tool:
        result = await KYCAMLOrchestrator().run("Screen Viktor Bout")

    tool.assert_awaited_once_with("screen_sanctions", {"name": "Viktor Bout"})
    assert result["response"] == "Sanctions hit: escalate to an analyst."
    assert result["rounds"] == 2
    assert result["tool_use_log"][0]["status"] == "success"
    assert len(sent) == 2  # tool result was sent back to the model on round two


def test_default_provider_is_the_real_bedrock_client(monkeypatch):
    monkeypatch.delenv("MODEL_PROVIDER", raising=False)
    sentinel = MagicMock()
    with patch("agent.orchestrator.boto3") as mock_boto:
        mock_boto.client.return_value = sentinel
        assert KYCAMLOrchestrator().bedrock is sentinel


def test_missing_provider_credentials_falls_back_to_mock_mode(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert KYCAMLOrchestrator().bedrock is None
