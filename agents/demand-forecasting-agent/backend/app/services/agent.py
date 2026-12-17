"""AWS Bedrock Converse agent loop for the demand forecasting assistant.

Manages the multi-turn conversation with tool use, routing calls to the
registered tool functions and accumulating context.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..tools.tool_registry import TOOL_DEFINITIONS, TOOL_FUNCTIONS
from ..model_gateway import create_client

logger = logging.getLogger(__name__)


def _build_client():
    """Build a Bedrock Runtime client."""
    return create_client(bedrock_factory=lambda: boto3.client(
        "bedrock-runtime",
        region_name=settings.aws_region,
        config=BotoConfig(
            retries={"max_attempts": 3, "mode": "adaptive"},
            read_timeout=120,
        ),
    ))


SYSTEM_PROMPT = """You are a Demand Forecasting AI Assistant for supply chain planning.
You help demand planners, supply planners, sales teams, and finance teams with:

1. **Statistical Forecasting**: Generate product demand forecasts using SMA, EMA, Holt-Winters, Croston's method, and auto-model selection.
2. **Demand Decomposition**: Break down demand into trend, seasonality, and residual components.
3. **Promotion Modelling**: Estimate promotional lift, cannibalization, halo effects, and post-promotion dips.
4. **Inventory Optimization**: Calculate safety stock, reorder points, EOQ, and service levels.
5. **Forecast Accuracy**: Measure MAPE, WMAPE, bias, tracking signal, and forecast value added.
6. **Demand Sensing**: Detect structural breaks, regime changes, outliers, and leading indicators.
7. **Hierarchy Reconciliation**: Reconcile forecasts across product hierarchies (top-down, bottom-up, middle-out).
8. **S&OP Reporting**: Generate executive summaries for Sales & Operations Planning meetings.

Always explain your reasoning in supply-chain terms. When a tool is appropriate, use it.
Present numbers with appropriate precision and units. Flag risks and recommendations clearly.
"""


def _bedrock_tool_spec() -> list[dict]:
    """Convert tool definitions into Bedrock Converse toolConfig format."""
    specs = []
    for td in TOOL_DEFINITIONS:
        specs.append({
            "toolSpec": {
                "name": td["name"],
                "description": td["description"],
                "inputSchema": {
                    "json": td["parameters"],
                },
            }
        })
    return specs


async def run_agent_loop(
    messages: list[dict[str, str]],
    product_context: dict | None = None,
    max_turns: int = 10,
) -> dict[str, Any]:
    """Execute the multi-turn agent loop with Bedrock Converse.

    Parameters
    ----------
    messages : conversation history in [{role, content}, ...] format
    product_context : optional product data for context injection
    max_turns : safety limit for tool-use loops

    Returns
    -------
    dict with keys: reply (str), tool_calls (list[dict]), context (dict)
    """
    client = _build_client()
    tool_calls_log: list[dict] = []

    # Build Bedrock messages format
    bedrock_messages = []
    for msg in messages:
        bedrock_messages.append({
            "role": msg["role"],
            "content": [{"text": msg["content"]}],
        })

    # Inject product context as a system preamble
    system_parts = [{"text": SYSTEM_PROMPT}]
    if product_context:
        ctx_text = f"\n\nCurrent product context:\n```json\n{json.dumps(product_context, default=str, indent=2)}\n```"
        system_parts.append({"text": ctx_text})

    tool_config = {"tools": _bedrock_tool_spec()} if TOOL_DEFINITIONS else None

    for turn in range(max_turns):
        kwargs: dict[str, Any] = {
            "modelId": settings.bedrock_model_id,
            "messages": bedrock_messages,
            "system": system_parts,
            "inferenceConfig": {
                "maxTokens": settings.bedrock_max_tokens,
                "temperature": settings.bedrock_temperature,
            },
        }
        if tool_config:
            kwargs["toolConfig"] = tool_config

        try:
            response = client.converse(**kwargs)
        except Exception as exc:
            logger.error("Bedrock converse error: %s", exc)
            return {
                "reply": f"I encountered an error communicating with the AI model: {exc}",
                "tool_calls": tool_calls_log,
                "context": product_context or {},
            }

        stop_reason = response.get("stopReason", "end_turn")
        output_message = response.get("output", {}).get("message", {})
        content_blocks = output_message.get("content", [])

        # Append assistant message
        bedrock_messages.append(output_message)

        if stop_reason == "tool_use":
            # Process tool calls
            tool_results = []
            for block in content_blocks:
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use.get("input", {})
                    tool_use_id = tool_use["toolUseId"]

                    logger.info("Tool call: %s(%s)", tool_name, json.dumps(tool_input)[:200])
                    tool_calls_log.append({"tool": tool_name, "input": tool_input})

                    # Execute tool
                    result = await _execute_tool(tool_name, tool_input)

                    tool_results.append({
                        "toolResult": {
                            "toolUseId": tool_use_id,
                            "content": [{"json": result}],
                        }
                    })

            # Append tool results as user message
            bedrock_messages.append({
                "role": "user",
                "content": tool_results,
            })
            continue  # let the model process tool results

        # No more tool calls → extract text reply
        text_parts = [b["text"] for b in content_blocks if "text" in b]
        reply = "\n".join(text_parts) if text_parts else "I have completed the analysis."

        return {
            "reply": reply,
            "tool_calls": tool_calls_log,
            "context": product_context or {},
        }

    return {
        "reply": "I reached the maximum number of reasoning steps. Please refine your question.",
        "tool_calls": tool_calls_log,
        "context": product_context or {},
    }


async def _execute_tool(name: str, params: dict) -> dict:
    """Dispatch a tool call to the registered handler."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        result = await func(**params)
        return result if isinstance(result, dict) else {"result": result}
    except Exception as exc:
        logger.exception("Tool %s failed", name)
        return {"error": str(exc)}
