"""AWS Bedrock Converse agent loop with tool-use for merchandising operations."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from app.config import get_config
from app.tools.tool_registry import TOOL_REGISTRY, get_tool_definitions
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
_config = get_config()

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a senior Merchandising AI Agent for a large retail organization.
Your expertise spans assortment planning, pricing optimization, markdown management,
planogram optimization, and category performance analysis.

You have access to the following tools to assist merchandising professionals:

1. **plan_assortment** - Generate assortment plans for a category/cluster combination.
   Use Pareto analysis, store clustering, and space-to-sales optimization.

2. **optimize_price** - Calculate optimal price points using elasticity analysis,
   competitive indexing, and zone pricing strategies.

3. **schedule_markdown** - Generate markdown schedules to hit sell-through targets
   by season exit dates while minimizing margin erosion.

4. **allocate_shelf_space** - Optimize planogram space allocation using velocity,
   margin, and adjacency rules.

5. **analyze_category** - Produce category performance scorecards with sales, margin,
   turns, GMROI, share, penetration, and basket analysis.

6. **detect_trends** - Identify emerging product trends, lifecycle stage transitions,
   and cannibalization risks.

7. **calculate_elasticity** - Compute price elasticity and cross-price elasticity
   from historical scan data.

8. **recommend_assortment** - AI-powered assortment recommendations combining all
   analytical dimensions.

When responding:
- Always ground recommendations in data and merchandising best practices.
- Use specific metrics: margin %, turns, GMROI, space-to-sales index, elasticity.
- Consider the good/better/best price architecture.
- Flag KVI (Key Value Item) pricing constraints.
- Highlight cannibalization risks for new item introductions.
- Provide clear rationale for every recommendation.
- Format output with headers and bullet points for readability.
"""


# ---------------------------------------------------------------------------
# Bedrock client
# ---------------------------------------------------------------------------


def _get_bedrock_client():
    """Create a Bedrock Runtime client with configured credentials."""
    kwargs: dict[str, Any] = {
        "region_name": _config.aws.region,
        "config": BotoConfig(
            retries={"max_attempts": 3, "mode": "adaptive"},
            read_timeout=120,
        ),
    }
    if _config.aws.access_key_id:
        kwargs["aws_access_key_id"] = _config.aws.access_key_id
        kwargs["aws_secret_access_key"] = _config.aws.secret_access_key
    if _config.aws.session_token:
        kwargs["aws_session_token"] = _config.aws.session_token

    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **kwargs))


_client = None


def _bedrock():
    global _client
    if _client is None:
        _client = _get_bedrock_client()
    return _client


# ---------------------------------------------------------------------------
# Conversation state
# ---------------------------------------------------------------------------

_conversations: dict[str, list[dict]] = {}


def _get_conversation(conversation_id: str) -> list[dict]:
    if conversation_id not in _conversations:
        _conversations[conversation_id] = []
    return _conversations[conversation_id]


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------


async def run_agent(
    user_message: str,
    conversation_id: Optional[str] = None,
    context: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Execute the Bedrock Converse agent loop with automatic tool invocation.

    The loop continues as long as the model requests tool use, executing tools
    and feeding results back until a final text response is produced.
    """
    if conversation_id is None:
        conversation_id = str(uuid.uuid4())

    messages = _get_conversation(conversation_id)

    # Build user message with optional context
    user_content = user_message
    if context:
        user_content = f"Context: {json.dumps(context)}\n\nUser request: {user_message}"

    messages.append({"role": "user", "content": [{"text": user_content}]})

    tool_definitions = get_tool_definitions()
    tool_calls_made: list[dict[str, Any]] = []
    recommendations: list[dict[str, Any]] = []
    max_iterations = 10
    iteration = 0

    while iteration < max_iterations:
        iteration += 1
        logger.info("Agent iteration %d for conversation %s", iteration, conversation_id)

        try:
            response = _bedrock().converse(
                modelId=_config.aws.model_id,
                system=[{"text": SYSTEM_PROMPT}],
                messages=messages,
                toolConfig={"tools": tool_definitions},
                inferenceConfig={
                    "maxTokens": _config.aws.max_tokens,
                    "temperature": _config.aws.temperature,
                },
            )
        except Exception as exc:
            logger.error("Bedrock converse error: %s", exc)
            return {
                "reply": f"I encountered an error communicating with the AI model: {str(exc)}",
                "conversation_id": conversation_id,
                "tool_calls": tool_calls_made,
                "recommendations": recommendations,
            }

        output = response.get("output", {})
        stop_reason = response.get("stopReason", "end_turn")

        assistant_message = output.get("message", {})
        if assistant_message:
            messages.append(assistant_message)

        # If the model wants to use tools, execute them
        if stop_reason == "tool_use":
            tool_use_blocks = [
                block for block in assistant_message.get("content", [])
                if "toolUse" in block
            ]

            tool_results = []
            for block in tool_use_blocks:
                tool_use = block["toolUse"]
                tool_name = tool_use["name"]
                tool_input = tool_use.get("input", {})
                tool_use_id = tool_use["toolUseId"]

                logger.info("Executing tool: %s with input: %s", tool_name, json.dumps(tool_input)[:200])

                tool_fn = TOOL_REGISTRY.get(tool_name)
                if tool_fn is None:
                    result_text = json.dumps({"error": f"Unknown tool: {tool_name}"})
                else:
                    try:
                        result = await tool_fn(**tool_input)
                        result_text = json.dumps(result, default=str)

                        # Collect recommendations from tool results
                        if isinstance(result, dict) and "rationale" in result:
                            recommendations.append({
                                "tool": tool_name,
                                "rationale": result["rationale"],
                                "key_metrics": {
                                    k: v for k, v in result.items()
                                    if k not in ("rationale", "schedule", "product_placements", "recommended_skus")
                                },
                            })
                    except Exception as exc:
                        logger.error("Tool %s execution error: %s", tool_name, exc)
                        result_text = json.dumps({"error": str(exc)})

                tool_calls_made.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "output_preview": result_text[:300],
                })

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"text": result_text}],
                    }
                })

            messages.append({"role": "user", "content": tool_results})
            continue

        # Model finished with a text response
        text_parts = [
            block.get("text", "")
            for block in assistant_message.get("content", [])
            if "text" in block
        ]
        final_reply = "\n".join(text_parts) if text_parts else "I was unable to generate a response."

        return {
            "reply": final_reply,
            "conversation_id": conversation_id,
            "tool_calls": tool_calls_made,
            "recommendations": recommendations,
        }

    # Max iterations reached
    return {
        "reply": "I reached the maximum number of reasoning steps. Please refine your request.",
        "conversation_id": conversation_id,
        "tool_calls": tool_calls_made,
        "recommendations": recommendations,
    }


def clear_conversation(conversation_id: str) -> None:
    """Remove a conversation from memory."""
    _conversations.pop(conversation_id, None)
