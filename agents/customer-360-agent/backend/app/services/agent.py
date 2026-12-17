"""Bedrock Converse agent loop with tool use for Customer 360 intelligence.

Implements a multi-turn conversation loop that uses AWS Bedrock's Converse API
with Claude, dispatching tool calls to the registered tool functions for
segmentation, CLV prediction, churn scoring, recommendations, campaign
optimization, and sentiment analysis.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_config
from app.tools.tool_registry import TOOL_DEFINITIONS, get_tool_handler
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
_cfg = get_config()

# Persistent conversation memory (in production, use Redis or DynamoDB)
_conversations: dict[str, list[dict]] = {}

SYSTEM_PROMPT = """You are the Customer 360 AI Agent, a retail/CRM intelligence assistant.
You help CRM directors, marketing managers, analysts, and campaign managers
understand their customers, predict behavior, and optimize engagement.

Capabilities (via tools):
- Segment customers using RFM analysis, behavioral patterns, or value tiers.
- Predict Customer Lifetime Value (CLV) using heuristic, BG/NBD, or margin models.
- Score churn risk with multi-signal scoring (recency, engagement, transaction trends).
- Generate next-best-action recommendations for individual customers or cohorts.
- Optimize campaign targeting, calculate A/B sample sizes, and measure ROI.
- Analyze customer sentiment from reviews, tickets, and social mentions.
- Build comprehensive customer profiles with 360-degree views.

Guidelines:
- Always use tools to fetch real data before answering quantitative questions.
- Present numbers clearly with appropriate context (percentages, trends).
- When recommending actions, explain the reasoning and expected impact.
- For segmentation and prediction requests, confirm the parameters before running.
- If the user asks about a specific customer, use profile_customer first.
- Be concise but thorough. Use bullet points for multiple items.
"""


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    kwargs = {"region_name": _cfg.aws.region}
    if _cfg.aws.access_key_id:
        kwargs["aws_access_key_id"] = _cfg.aws.access_key_id
        kwargs["aws_secret_access_key"] = _cfg.aws.secret_access_key
        if _cfg.aws.session_token:
            kwargs["aws_session_token"] = _cfg.aws.session_token

    config = BotoConfig(
        retries={"max_attempts": 3, "mode": "adaptive"},
        read_timeout=120,
    )
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=config, **kwargs))


def _build_tool_config() -> dict:
    """Build the toolConfig structure for Bedrock Converse."""
    tools = []
    for tool_def in TOOL_DEFINITIONS:
        tools.append(
            {
                "toolSpec": {
                    "name": tool_def["name"],
                    "description": tool_def["description"],
                    "inputSchema": {
                        "json": tool_def["input_schema"],
                    },
                }
            }
        )
    return {"tools": tools}


async def run_agent(
    message: str,
    db: AsyncSession,
    conversation_id: Optional[str] = None,
    user_context: Optional[dict] = None,
) -> dict[str, Any]:
    """Execute the agent loop: send user message, handle tool calls, return response."""
    if conversation_id is None:
        conversation_id = str(uuid.uuid4())

    if conversation_id not in _conversations:
        _conversations[conversation_id] = []

    history = _conversations[conversation_id]
    history.append({"role": "user", "content": [{"text": message}]})

    client = _get_bedrock_client()
    tool_config = _build_tool_config()
    tool_calls_log: list[dict] = []
    max_iterations = 10
    iteration = 0

    while iteration < max_iterations:
        iteration += 1

        try:
            response = client.converse(
                modelId=_cfg.aws.bedrock_model_id,
                system=[{"text": SYSTEM_PROMPT}],
                messages=history,
                toolConfig=tool_config,
                inferenceConfig={
                    "maxTokens": _cfg.aws.bedrock_max_tokens,
                    "temperature": _cfg.aws.bedrock_temperature,
                },
            )
        except Exception as exc:
            logger.error("Bedrock Converse error: %s", exc)
            return {
                "response": f"I encountered an error communicating with the AI service: {exc}",
                "conversation_id": conversation_id,
                "tool_calls": tool_calls_log,
                "data": None,
            }

        stop_reason = response.get("stopReason", "end_turn")
        assistant_message = response.get("output", {}).get("message", {})
        history.append(assistant_message)

        if stop_reason == "tool_use":
            tool_results = []
            for block in assistant_message.get("content", []):
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use.get("input", {})
                    tool_use_id = tool_use["toolUseId"]

                    logger.info("Tool call: %s(%s)", tool_name, json.dumps(tool_input)[:200])
                    tool_calls_log.append(
                        {"tool": tool_name, "input": tool_input}
                    )

                    handler = get_tool_handler(tool_name)
                    if handler is None:
                        result_content = json.dumps(
                            {"error": f"Unknown tool: {tool_name}"}
                        )
                    else:
                        try:
                            result = await handler(db=db, **tool_input)
                            result_content = json.dumps(result, default=str)
                        except Exception as tool_exc:
                            logger.error("Tool %s error: %s", tool_name, tool_exc)
                            result_content = json.dumps(
                                {"error": str(tool_exc)}
                            )

                    tool_results.append(
                        {
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"text": result_content}],
                            }
                        }
                    )

            if tool_results:
                history.append({"role": "user", "content": tool_results})
            continue

        # End turn: extract final text response
        final_text = ""
        result_data = None
        for block in assistant_message.get("content", []):
            if "text" in block:
                final_text += block["text"]

        # Trim conversation history to prevent unbounded growth
        if len(history) > 40:
            history[:] = history[-30:]

        _conversations[conversation_id] = history

        return {
            "response": final_text,
            "conversation_id": conversation_id,
            "tool_calls": tool_calls_log,
            "data": result_data,
        }

    # Safety: exceeded max iterations
    return {
        "response": "I completed the maximum number of reasoning steps. Here is what I found so far based on the tools I called.",
        "conversation_id": conversation_id,
        "tool_calls": tool_calls_log,
        "data": None,
    }
