"""AWS Bedrock Converse agent loop for quality inspection AI.

Handles multi-turn conversations with tool use for defect classification,
SPC analysis, capability studies, CAPA management, and supplier scoring.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from ..config import get_settings
from ..tools.tool_registry import TOOL_DEFINITIONS, execute_tool
from ..model_gateway import LLMError, create_client

logger = logging.getLogger(__name__)
settings = get_settings()

# Conversation storage (in production, use Redis or DB)
_conversations: dict[str, list[dict]] = {}

SYSTEM_PROMPT = """You are a Quality Inspection AI Agent for manufacturing environments.
You help quality engineers, inspectors, and managers with:

1. **Defect Classification**: Classify defects by type, severity, and root cause category
   across industries (mechanical, electronics, pharmaceutical, automotive).

2. **SPC Analysis**: Generate Statistical Process Control charts (X-bar & R, I-MR, p-chart,
   c-chart, u-chart) with control limits and Western Electric rule violation detection.

3. **Process Capability**: Calculate Cp, Cpk, Pp, Ppk, sigma level, and DPMO from
   measurement data. Assess normality and provide capability benchmarks.

4. **CAPA Management**: Guide 8D problem-solving (D1-D8), perform 5-Why analysis,
   build Ishikawa diagrams, and track corrective action effectiveness.

5. **Sampling Plans**: Calculate AQL acceptance sampling plans per ANSI/ASQ Z1.4,
   determine sample sizes, accept/reject numbers, and switching rules.

6. **Supplier Quality**: Score suppliers on quality PPM, on-time delivery, CAPA
   responsiveness, and audit results. Classify and trend supplier performance.

7. **Pareto Analysis**: Identify vital few defect types driving the majority of issues.

8. **Specification Checking**: Validate measurements against engineering specifications.

Always provide data-driven recommendations. When analyzing data, show your calculations.
Use industry-standard terminology and reference relevant quality standards (ISO 9001,
IATF 16949, AS9100, etc.) where appropriate.
"""


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **kwargs))


def _build_tool_config() -> dict:
    """Build the toolConfig for Bedrock Converse API."""
    tools = []
    for tool_def in TOOL_DEFINITIONS:
        tools.append({
            "toolSpec": {
                "name": tool_def["name"],
                "description": tool_def["description"],
                "inputSchema": {"json": tool_def["input_schema"]},
            }
        })
    return {"tools": tools}


async def chat(
    message: str,
    conversation_id: Optional[str] = None,
    context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Process a user message through the agent loop.

    Implements the Bedrock Converse tool-use loop:
    1. Send user message + tools to model
    2. If model returns tool_use, execute tool and send result back
    3. Repeat until model returns final text response

    Args:
        message: User's message.
        conversation_id: Optional conversation ID for multi-turn.
        context: Optional context (e.g., current inspection data).

    Returns:
        Dict with response text, conversation_id, and tool calls made.
    """
    if conversation_id is None:
        conversation_id = str(uuid.uuid4())

    # Get or create conversation history
    if conversation_id not in _conversations:
        _conversations[conversation_id] = []

    messages = _conversations[conversation_id]

    # Add user message
    user_content = [{"text": message}]
    if context:
        user_content.append({"text": f"\n\nContext: {json.dumps(context)}"})

    messages.append({"role": "user", "content": user_content})

    tool_calls_made = []
    max_iterations = 10

    try:
        client = _get_bedrock_client()
    except Exception as e:
        logger.error("Failed to create Bedrock client: %s", e)
        # Fallback response without LLM
        return _fallback_response(message, conversation_id, context)

    for iteration in range(max_iterations):
        try:
            response = client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": SYSTEM_PROMPT}],
                messages=messages,
                toolConfig=_build_tool_config(),
                inferenceConfig={"maxTokens": settings.bedrock_max_tokens, "temperature": 0.1},
            )
        except (ClientError, BotoCoreError, LLMError) as e:  # Bedrock API, AWS credentials/network, other gateway providers
            logger.error("Bedrock Converse error: %s", e)
            return _fallback_response(message, conversation_id, context)

        output = response.get("output", {})
        message_content = output.get("message", {}).get("content", [])
        stop_reason = response.get("stopReason", "end_turn")

        # Add assistant message to history
        messages.append({"role": "assistant", "content": message_content})

        if stop_reason == "tool_use":
            # Process tool calls
            tool_results = []
            for block in message_content:
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use["input"]
                    tool_use_id = tool_use["toolUseId"]

                    logger.info("Executing tool: %s with input: %s", tool_name, json.dumps(tool_input)[:200])

                    try:
                        result = execute_tool(tool_name, tool_input)
                        tool_calls_made.append({
                            "tool": tool_name,
                            "input": tool_input,
                            "output": result,
                        })
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": result}],
                            }
                        })
                    except Exception as e:
                        logger.error("Tool execution error: %s", e)
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"text": f"Error: {str(e)}"}],
                                "status": "error",
                            }
                        })

            # Send tool results back
            messages.append({"role": "user", "content": tool_results})
        else:
            # Final response
            response_text = ""
            for block in message_content:
                if "text" in block:
                    response_text += block["text"]

            _conversations[conversation_id] = messages

            return {
                "response": response_text,
                "conversation_id": conversation_id,
                "tool_calls": tool_calls_made,
            }

    return {
        "response": "I've reached the maximum number of analysis steps. Please break your request into smaller parts.",
        "conversation_id": conversation_id,
        "tool_calls": tool_calls_made,
    }


def _fallback_response(
    message: str,
    conversation_id: str,
    context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Generate a response without LLM when Bedrock is unavailable."""
    msg_lower = message.lower()
    tool_calls = []

    # Try to detect intent and run appropriate tool
    if any(kw in msg_lower for kw in ["defect", "classify", "classification"]):
        from ..tools.classify_defect import classify_defect_tool
        result = classify_defect_tool({"description": message})
        tool_calls.append({"tool": "classify_defect", "input": {"description": message}, "output": result})
        response = f"Defect Classification Result:\n- Code: {result.get('defect_code', 'N/A')}\n- Name: {result.get('defect_name', 'N/A')}\n- Severity: {result.get('severity', 'N/A')}\n- Category: {result.get('category', 'N/A')}"

    elif any(kw in msg_lower for kw in ["capability", "cpk", "cp "]):
        response = "To perform a capability analysis, I need: measurements (list of values), USL, and LSL. Please provide this data."

    elif any(kw in msg_lower for kw in ["spc", "control chart", "x-bar"]):
        response = "To generate an SPC chart, I need: subgroup data (measurements grouped by subgroup) and the chart type (xbar_r, i_mr, p_chart, c_chart, u_chart)."

    elif any(kw in msg_lower for kw in ["capa", "corrective action", "8d"]):
        response = "To create a CAPA, I need: title, priority (low/medium/high/critical), and optionally a defect ID to link. I can guide you through the 8D methodology step by step."

    elif any(kw in msg_lower for kw in ["sampling", "aql", "sample size"]):
        response = "To calculate a sampling plan, I need: lot size, AQL (acceptable quality level), and optionally the inspection level (normal/tightened/reduced) and general level (I/II/III)."

    elif any(kw in msg_lower for kw in ["supplier", "scorecard", "ppm"]):
        response = "To score a supplier, I need: quality PPM, on-time delivery %, average CAPA response days, and audit score (0-100)."

    else:
        response = (
            "I'm your Quality Inspection AI Agent. I can help with:\n"
            "- Defect classification and severity grading\n"
            "- SPC chart analysis (X-bar R, I-MR, p-chart, c-chart)\n"
            "- Process capability (Cp, Cpk, Pp, Ppk, sigma level)\n"
            "- CAPA management with 8D methodology\n"
            "- AQL sampling plan calculation\n"
            "- Supplier quality scoring\n"
            "- Pareto analysis\n"
            "- Specification checking\n\n"
            "How can I help you today?"
        )

    return {
        "response": response,
        "conversation_id": conversation_id,
        "tool_calls": tool_calls,
    }


def clear_conversation(conversation_id: str) -> bool:
    """Clear a conversation history."""
    if conversation_id in _conversations:
        del _conversations[conversation_id]
        return True
    return False


def get_conversation_history(conversation_id: str) -> list[dict]:
    """Get conversation history for a given ID."""
    return _conversations.get(conversation_id, [])
