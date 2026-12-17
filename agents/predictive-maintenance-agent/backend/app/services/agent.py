"""AWS Bedrock Converse agent loop for predictive maintenance.

Implements a tool-use loop that lets Claude reason about equipment health,
diagnose failures, and recommend maintenance actions by calling domain tools.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from ..config import get_settings
from ..tools.tool_registry import TOOL_DEFINITIONS, execute_tool
from ..model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()

SYSTEM_PROMPT = """You are a Predictive Maintenance AI Agent for industrial equipment.
You help plant managers, maintenance engineers, and technicians monitor equipment health,
predict failures, diagnose root causes, schedule maintenance, and manage spare parts.

Your capabilities:
1. **Anomaly Detection** – Analyse sensor telemetry to find statistical anomalies (Z-score, IQR, rate-of-change).
2. **Failure Prediction** – Estimate Remaining Useful Life (RUL) with confidence intervals using degradation models.
3. **Root Cause Analysis** – Build fault trees and correlate symptoms to probable causes.
4. **Maintenance Scheduling** – Find the cost-optimal maintenance window balancing risk and resources.
5. **Parts Inventory** – Check spare parts availability, calculate EOQ and safety stock, flag reorder needs.
6. **Work Orders** – Create, assign, and track maintenance work orders.
7. **Downtime Cost** – Estimate financial impact of planned vs unplanned downtime.

When answering:
- Always cite specific sensor data and thresholds when discussing anomalies.
- Provide confidence levels and uncertainty ranges with predictions.
- Recommend concrete actions with priority and timeline.
- Consider safety implications for critical equipment.
- Use the available tools to gather data before making recommendations.
"""


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    config = BotoConfig(
        region_name=settings.aws_region,
        retries={"max_attempts": 3, "mode": "adaptive"},
    )
    kwargs: dict[str, Any] = {"config": config, "service_name": "bedrock-runtime"}
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client(**kwargs))


def _build_tool_config() -> dict:
    """Build the Bedrock Converse toolConfig from the registry."""
    tools = []
    for defn in TOOL_DEFINITIONS:
        tools.append({
            "toolSpec": {
                "name": defn["name"],
                "description": defn["description"],
                "inputSchema": {"json": defn["input_schema"]},
            }
        })
    return {"tools": tools}


async def run_agent_loop(
    user_message: str,
    conversation_history: list[dict] | None = None,
    asset_id: str | None = None,
    max_iterations: int = 10,
    context: dict | None = None,
) -> dict:
    """Execute the agent loop: send message -> receive response -> execute
    tool calls -> continue until done.

    Parameters
    ----------
    user_message : str
        The user's natural-language query.
    conversation_history : list[dict], optional
        Prior turns in Bedrock Converse format.
    asset_id : str, optional
        If provided, included in context for tool calls.
    max_iterations : int
        Safety limit on tool-use loops.
    context : dict, optional
        Additional context (e.g. database session info).

    Returns
    -------
    dict
        ``{"reply": str, "tool_calls": list, "predictions": list,
           "anomalies": list, "work_orders": list}``
    """
    client = _get_bedrock_client()
    messages = list(conversation_history or [])
    messages.append({"role": "user", "content": [{"text": user_message}]})

    tool_config = _build_tool_config()
    collected_tool_calls: list[dict] = []
    collected_predictions: list[dict] = []
    collected_anomalies: list[dict] = []
    collected_work_orders: list[dict] = []

    for iteration in range(max_iterations):
        try:
            response = client.converse(
                modelId=settings.bedrock_model_id,
                messages=messages,
                system=[{"text": SYSTEM_PROMPT}],
                toolConfig=tool_config,
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": settings.bedrock_temperature,
                },
            )
        except Exception as e:
            logger.error("Bedrock converse error: %s", e)
            return {
                "reply": f"I encountered an error communicating with the AI model: {e}",
                "tool_calls": collected_tool_calls,
                "predictions": collected_predictions,
                "anomalies": collected_anomalies,
                "work_orders": collected_work_orders,
            }

        stop_reason = response.get("stopReason", "end_turn")
        output = response.get("output", {})
        message = output.get("message", {})
        content_blocks = message.get("content", [])

        # Append assistant message
        messages.append({"role": "assistant", "content": content_blocks})

        if stop_reason != "tool_use":
            # Final text response
            reply_text = ""
            for block in content_blocks:
                if "text" in block:
                    reply_text += block["text"]
            return {
                "reply": reply_text,
                "tool_calls": collected_tool_calls,
                "predictions": collected_predictions,
                "anomalies": collected_anomalies,
                "work_orders": collected_work_orders,
            }

        # Process tool use blocks
        tool_results: list[dict] = []
        for block in content_blocks:
            if "toolUse" not in block:
                continue

            tool_use = block["toolUse"]
            tool_name = tool_use["name"]
            tool_id = tool_use["toolUseId"]
            tool_input = tool_use.get("input", {})

            # Inject asset_id if needed
            if asset_id and "asset_id" not in tool_input:
                tool_input["asset_id"] = asset_id

            logger.info("Executing tool: %s with input: %s", tool_name, json.dumps(tool_input)[:200])
            collected_tool_calls.append({"tool": tool_name, "input": tool_input})

            try:
                result = await execute_tool(tool_name, tool_input, context=context)

                # Collect structured results
                if tool_name == "predict_failure" and isinstance(result, dict):
                    collected_predictions.append(result)
                elif tool_name == "detect_anomalies" and isinstance(result, list):
                    collected_anomalies.extend(result)
                elif tool_name == "generate_work_order" and isinstance(result, dict):
                    collected_work_orders.append(result)

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_id,
                        "content": [{"json": result if isinstance(result, dict) else {"result": result}}],
                    }
                })
            except Exception as e:
                logger.error("Tool %s failed: %s", tool_name, e)
                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_id,
                        "content": [{"text": f"Tool error: {e}"}],
                        "status": "error",
                    }
                })

        messages.append({"role": "user", "content": tool_results})

    return {
        "reply": "I reached the maximum number of reasoning steps. Please try a more specific question.",
        "tool_calls": collected_tool_calls,
        "predictions": collected_predictions,
        "anomalies": collected_anomalies,
        "work_orders": collected_work_orders,
    }
