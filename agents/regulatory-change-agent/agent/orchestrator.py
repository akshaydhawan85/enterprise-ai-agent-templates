"""Agent orchestrator using Amazon Bedrock Converse (streaming) API.

Implements a multi-round tool-calling loop with:
- Up to MAX_ROUNDS rounds of tool use
- Streaming responses via converse_stream
- Token usage tracking
- Abort support via an asyncio Event
- Structured result collection
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

import boto3
from sqlalchemy.ext.asyncio import AsyncSession

from agent.system_prompt import SYSTEM_PROMPT
from agent.tools import TOOL_SPECS, execute_tool
from config import settings
from model_gateway import create_client

logger = logging.getLogger(__name__)

MAX_ROUNDS = 6


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def add(self, usage: dict[str, int]) -> None:
        self.input_tokens += usage.get("inputTokens", 0)
        self.output_tokens += usage.get("outputTokens", 0)


@dataclass
class OrchestratorResult:
    """Final result of an agent run."""
    request_id: str
    rounds: int
    final_text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    token_usage: TokenUsage = field(default_factory=TokenUsage)
    aborted: bool = False
    error: str | None = None


def _build_bedrock_client() -> Any:
    """Create a boto3 bedrock-runtime client."""
    return create_client(bedrock_factory=lambda: boto3.client(
        "bedrock-runtime",
        region_name=settings.AWS_REGION,
    ))


def _build_user_message(text: str) -> dict[str, Any]:
    return {"role": "user", "content": [{"text": text}]}


def _build_tool_result_message(tool_use_id: str, result: dict[str, Any]) -> dict[str, Any]:
    """Build a toolResult message to feed back into the conversation."""
    return {
        "role": "user",
        "content": [
            {
                "toolResult": {
                    "toolUseId": tool_use_id,
                    "content": [{"json": result}],
                }
            }
        ],
    }


async def run_agent(
    user_prompt: str,
    session: AsyncSession,
    *,
    abort_event: asyncio.Event | None = None,
    request_id: str | None = None,
) -> OrchestratorResult:
    """Execute the full agent loop: prompt -> model -> tool calls -> repeat.

    The loop runs for up to MAX_ROUNDS. Each round:
    1. Call Bedrock Converse (streaming) with the current message history.
    2. Collect the assistant response (text + tool_use blocks).
    3. If the model requested tools, execute them and append toolResult messages.
    4. If no tools were requested, the conversation is complete.
    """
    request_id = request_id or str(uuid.uuid4())
    result = OrchestratorResult(request_id=request_id, rounds=0, final_text="")
    client = _build_bedrock_client()

    messages: list[dict[str, Any]] = [_build_user_message(user_prompt)]

    for round_num in range(1, MAX_ROUNDS + 1):
        if abort_event and abort_event.is_set():
            result.aborted = True
            result.final_text = "Analysis aborted by user."
            break

        result.rounds = round_num
        logger.info("Agent round %d/%d (request=%s)", round_num, MAX_ROUNDS, request_id)

        try:
            assistant_text, tool_uses, usage = await _call_converse_stream(
                client, messages
            )
            result.token_usage.add(usage)
        except Exception as exc:
            logger.exception("Bedrock Converse call failed on round %d", round_num)
            result.error = str(exc)
            break

        # Build the assistant message content
        assistant_content: list[dict[str, Any]] = []
        if assistant_text:
            assistant_content.append({"text": assistant_text})
        for tu in tool_uses:
            assistant_content.append(
                {
                    "toolUse": {
                        "toolUseId": tu["toolUseId"],
                        "name": tu["name"],
                        "input": tu["input"],
                    }
                }
            )

        if assistant_content:
            messages.append({"role": "assistant", "content": assistant_content})

        # If no tool calls, we are done
        if not tool_uses:
            result.final_text = assistant_text
            break

        # Execute tool calls and append results
        tool_result_contents: list[dict[str, Any]] = []
        for tu in tool_uses:
            tool_name = tu["name"]
            tool_input = tu["input"]
            tool_use_id = tu["toolUseId"]

            logger.info("Executing tool %s (id=%s)", tool_name, tool_use_id)
            result.tool_calls.append(
                {"round": round_num, "tool": tool_name, "input": tool_input, "tool_use_id": tool_use_id}
            )

            tool_result = await execute_tool(tool_name, tool_input, session)

            tool_result_contents.append(
                {
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"json": tool_result}],
                    }
                }
            )

        # Append all tool results as a single user message
        messages.append({"role": "user", "content": tool_result_contents})

        # If this was the last round but we still have tool calls, do one final call
        if round_num == MAX_ROUNDS:
            logger.warning("Max rounds reached — performing final summarisation call")
            try:
                final_text, _, usage = await _call_converse_stream(client, messages)
                result.token_usage.add(usage)
                result.final_text = final_text
            except Exception as exc:
                logger.exception("Final summarisation call failed")
                result.error = str(exc)

    logger.info(
        "Agent run complete: rounds=%d, tokens=%d, tools_called=%d (request=%s)",
        result.rounds,
        result.token_usage.total_tokens,
        len(result.tool_calls),
        request_id,
    )
    return result


async def _call_converse_stream(
    client: Any,
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], dict[str, int]]:
    """Make a streaming Converse API call and collect the full response.

    Returns (assistant_text, tool_uses, usage_dict).
    """
    loop = asyncio.get_event_loop()

    def _sync_call() -> dict[str, Any]:
        return client.converse_stream(
            modelId=settings.BEDROCK_MODEL_ID,
            system=[{"text": SYSTEM_PROMPT}],
            messages=messages,
            toolConfig={"tools": TOOL_SPECS},
            inferenceConfig={
                "maxTokens": 4096,
                "temperature": 0.1,
                "topP": 0.9,
            },
        )

    response = await loop.run_in_executor(None, _sync_call)

    # Process the stream
    assistant_text_parts: list[str] = []
    tool_uses: list[dict[str, Any]] = []
    current_tool_use: dict[str, Any] | None = None
    tool_input_parts: list[str] = []
    usage: dict[str, int] = {}

    stream = response.get("stream", [])
    for event in stream:
        if "contentBlockStart" in event:
            start = event["contentBlockStart"].get("start", {})
            if "toolUse" in start:
                current_tool_use = {
                    "toolUseId": start["toolUse"]["toolUseId"],
                    "name": start["toolUse"]["name"],
                    "input": {},
                }
                tool_input_parts = []

        elif "contentBlockDelta" in event:
            delta = event["contentBlockDelta"].get("delta", {})
            if "text" in delta:
                assistant_text_parts.append(delta["text"])
            elif "toolUse" in delta:
                tool_input_parts.append(delta["toolUse"].get("input", ""))

        elif "contentBlockStop" in event:
            if current_tool_use is not None:
                raw_input = "".join(tool_input_parts)
                try:
                    current_tool_use["input"] = json.loads(raw_input) if raw_input else {}
                except json.JSONDecodeError:
                    current_tool_use["input"] = {"raw": raw_input}
                tool_uses.append(current_tool_use)
                current_tool_use = None
                tool_input_parts = []

        elif "metadata" in event:
            usage = event["metadata"].get("usage", {})

    assistant_text = "".join(assistant_text_parts)
    return assistant_text, tool_uses, usage


async def run_agent_streaming(
    user_prompt: str,
    session: AsyncSession,
    *,
    abort_event: asyncio.Event | None = None,
    request_id: str | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    """Streaming variant that yields partial results as they arrive.

    Yields dicts with keys: type ("text", "tool_call", "tool_result", "done", "error").
    """
    request_id = request_id or str(uuid.uuid4())
    client = _build_bedrock_client()
    messages: list[dict[str, Any]] = [_build_user_message(user_prompt)]
    total_usage = TokenUsage()

    for round_num in range(1, MAX_ROUNDS + 1):
        if abort_event and abort_event.is_set():
            yield {"type": "done", "aborted": True}
            return

        yield {"type": "round_start", "round": round_num}

        try:
            assistant_text, tool_uses, usage = await _call_converse_stream(client, messages)
            total_usage.add(usage)
        except Exception as exc:
            yield {"type": "error", "error": str(exc)}
            return

        if assistant_text:
            yield {"type": "text", "content": assistant_text}

        # Build assistant message
        assistant_content: list[dict[str, Any]] = []
        if assistant_text:
            assistant_content.append({"text": assistant_text})
        for tu in tool_uses:
            assistant_content.append(
                {
                    "toolUse": {
                        "toolUseId": tu["toolUseId"],
                        "name": tu["name"],
                        "input": tu["input"],
                    }
                }
            )
        if assistant_content:
            messages.append({"role": "assistant", "content": assistant_content})

        if not tool_uses:
            yield {"type": "done", "total_tokens": total_usage.total_tokens, "rounds": round_num}
            return

        # Execute tools
        tool_result_contents: list[dict[str, Any]] = []
        for tu in tool_uses:
            yield {"type": "tool_call", "tool": tu["name"], "input": tu["input"]}
            tool_result = await execute_tool(tu["name"], tu["input"], session)
            yield {"type": "tool_result", "tool": tu["name"], "result": tool_result}
            tool_result_contents.append(
                {
                    "toolResult": {
                        "toolUseId": tu["toolUseId"],
                        "content": [{"json": tool_result}],
                    }
                }
            )

        messages.append({"role": "user", "content": tool_result_contents})

    yield {"type": "done", "total_tokens": total_usage.total_tokens, "rounds": MAX_ROUNDS}
