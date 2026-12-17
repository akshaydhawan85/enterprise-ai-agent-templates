"""Bedrock Converse agent loop for the Procurement AI Assistant.

Implements a tool-use loop with AWS Bedrock's Converse API:
1. Receive user message
2. Send to Claude with available tools
3. If Claude responds with tool_use, execute the tool and loop
4. If Claude responds with text, return to user
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import get_settings
from app.tools.tool_registry import TOOL_DEFINITIONS, execute_tool
from app.model_gateway import LLMError, create_client

logger = logging.getLogger(__name__)
settings = get_settings()

SYSTEM_PROMPT = """You are an expert Procurement AI Assistant for enterprise procurement operations.
You help procurement professionals with:
- Vendor evaluation and selection using multi-criteria scoring
- RFP creation, response analysis, and proposal comparison
- Spend analytics including maverick spend detection and savings identification
- Price benchmarking against market data and should-cost models
- Supplier risk assessment across financial, geopolitical, and operational dimensions
- Purchase order optimization including consolidation and payment term analysis
- Total Cost of Ownership (TCO) calculations
- Category strategy recommendations

When analyzing data, provide specific numbers, percentages, and actionable recommendations.
Always explain your reasoning and cite the scoring methodology used.
Use the available tools to perform calculations and analysis.
If you need more information from the user, ask clarifying questions before proceeding.
Format your responses with clear sections and bullet points for readability."""


def _build_bedrock_client():
    """Create a Bedrock Runtime client."""
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **kwargs))


def _format_tools_for_bedrock() -> list[dict[str, Any]]:
    """Convert internal tool definitions to Bedrock Converse tool format."""
    bedrock_tools = []
    for tool in TOOL_DEFINITIONS:
        bedrock_tools.append({
            "toolSpec": {
                "name": tool["name"],
                "description": tool["description"],
                "inputSchema": {
                    "json": tool["parameters"],
                },
            }
        })
    return bedrock_tools


def _format_messages(
    user_message: str,
    conversation_history: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """Format conversation history for Bedrock Converse API."""
    messages = []
    for msg in conversation_history:
        messages.append({
            "role": msg["role"],
            "content": [{"text": msg["content"]}],
        })
    messages.append({
        "role": "user",
        "content": [{"text": user_message}],
    })
    return messages


async def run_agent(
    user_message: str,
    conversation_history: list[dict[str, str]] | None = None,
    context: dict[str, Any] | None = None,
    max_iterations: int = 10,
) -> dict[str, Any]:
    """Run the agent loop: send message, handle tool calls, return response.

    Returns:
        {
            "reply": str,
            "tool_calls": list of {name, input, output},
            "data": optional structured data from tools,
        }
    """
    if conversation_history is None:
        conversation_history = []

    client = _build_bedrock_client()
    messages = _format_messages(user_message, conversation_history)
    tools = _format_tools_for_bedrock()
    tool_calls_log: list[dict[str, Any]] = []
    aggregated_data: dict[str, Any] = {}

    # Add context to system prompt if provided
    system_text = SYSTEM_PROMPT
    if context:
        system_text += f"\n\nAdditional context:\n{json.dumps(context, indent=2)}"

    for iteration in range(max_iterations):
        try:
            response = client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": system_text}],
                messages=messages,
                toolConfig={"tools": tools},
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": 0.3,
                },
            )
        except (ClientError, BotoCoreError, LLMError) as e:  # Bedrock API, AWS credentials/network, other gateway providers
            logger.error("Bedrock API error: %s", e)
            return {
                "reply": f"I encountered an error communicating with the AI service: {str(e)}",
                "tool_calls": tool_calls_log,
                "data": aggregated_data,
            }

        stop_reason = response.get("stopReason", "end_turn")
        output_message = response.get("output", {}).get("message", {})
        content_blocks = output_message.get("content", [])

        # Append assistant response to messages
        messages.append({"role": "assistant", "content": content_blocks})

        # Check for tool use
        if stop_reason == "tool_use":
            tool_results = []
            for block in content_blocks:
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use.get("input", {})
                    tool_use_id = tool_use["toolUseId"]

                    logger.info("Executing tool: %s with input: %s", tool_name, json.dumps(tool_input)[:500])

                    # Execute tool
                    try:
                        tool_output = await execute_tool(tool_name, tool_input)
                        tool_calls_log.append({
                            "name": tool_name,
                            "input": tool_input,
                            "output": tool_output,
                        })
                        if isinstance(tool_output, dict):
                            aggregated_data[tool_name] = tool_output

                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": tool_output if isinstance(tool_output, dict) else {"result": str(tool_output)}}],
                            }
                        })
                    except Exception as e:
                        logger.error("Tool execution error for %s: %s", tool_name, e)
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": {"error": str(e)}}],
                                "status": "error",
                            }
                        })

            # Send tool results back
            messages.append({"role": "user", "content": tool_results})
            continue

        # No tool use - extract final text response
        reply_text = ""
        for block in content_blocks:
            if "text" in block:
                reply_text += block["text"]

        return {
            "reply": reply_text,
            "tool_calls": tool_calls_log,
            "data": aggregated_data if aggregated_data else None,
        }

    # Max iterations reached
    return {
        "reply": "I've reached the maximum number of reasoning steps. Please try rephrasing your question.",
        "tool_calls": tool_calls_log,
        "data": aggregated_data,
    }
