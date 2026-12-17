"""Bedrock Converse agent loop for multi-turn litigation risk analysis.

Implements the standard tool-calling loop using AWS Bedrock's Converse API
with Claude, dispatching to litigation-specific tools for comprehensive
risk assessment.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3
from botocore.config import Config

from app.config import get_settings
from app.tools.tool_registry import get_tool_definitions, dispatch_tool
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()

MODEL_ID = settings.bedrock_model_id

SYSTEM_PROMPT = """You are an expert litigation risk assessment AI agent. Your role is to analyze
legal cases and provide comprehensive risk assessments, damages estimates, settlement advice,
and portfolio analytics for corporate legal departments.

You have access to the following tools:
- assess_liability: Evaluate liability exposure based on case facts and applicable law
- estimate_damages: Calculate damages ranges (low/mid/high) across compensatory, punitive, and statutory
- search_precedents: Find relevant case precedents and analyze outcomes
- calculate_settlement: Perform BATNA/ZOPA settlement range analysis
- estimate_reserves: Calculate litigation reserves per ASC 450 / IAS 37
- analyze_jurisdiction: Evaluate jurisdictional advantages and disadvantages
- assess_discovery_risk: Evaluate risk from documentary and testimonial discovery
- model_scenarios: Run Monte Carlo simulations for outcome ranges

When analyzing a case:
1. First assess the liability risk factors
2. Then estimate potential damages exposure
3. Search for relevant precedents to calibrate predictions
4. Calculate settlement ranges if appropriate
5. Estimate reserves for financial reporting
6. Run scenario modeling for comprehensive outcome ranges

Always provide specific numerical estimates with confidence levels.
Explain your reasoning and cite relevant legal standards.
Flag any assumptions or limitations in your analysis."""


def get_bedrock_client():
    """Create and return a Bedrock Runtime client."""
    config = Config(
        region_name=settings.aws_region,
        retries={"max_attempts": 3, "mode": "adaptive"},
    )
    kwargs = {"config": config, "service_name": "bedrock-runtime"}
    if settings.aws_access_key_id and settings.aws_secret_access_key:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client(**kwargs))


def build_risk_prompt(
    case_facts: str,
    claim_types: list[str],
    jurisdiction: Optional[str] = None,
    question: Optional[str] = None,
) -> str:
    """Build the initial prompt for litigation risk analysis.

    Args:
        case_facts: Description of the case facts.
        claim_types: Legal claims being asserted.
        jurisdiction: Applicable jurisdiction.
        question: Specific question to answer.

    Returns:
        Formatted prompt string.
    """
    prompt_parts = [
        f"Please analyze the following litigation case and provide a comprehensive risk assessment.\n",
        f"## Case Facts\n{case_facts}\n",
        f"## Legal Claims\n{', '.join(claim_types)}\n",
    ]

    if jurisdiction:
        prompt_parts.append(f"## Jurisdiction\n{jurisdiction}\n")

    if question:
        prompt_parts.append(f"## Specific Question\n{question}\n")

    prompt_parts.append(
        "\nPlease use your tools to:\n"
        "1. Assess the liability risk factors and calculate a risk score\n"
        "2. Estimate the potential damages exposure (low/mid/high ranges)\n"
        "3. Search for relevant case precedents\n"
        "4. Calculate recommended settlement ranges\n"
        "5. Provide a comprehensive summary with recommendations\n"
    )

    return "\n".join(prompt_parts)


def parse_final_response(response: dict) -> dict[str, Any]:
    """Parse the final response from the agent into structured output.

    Args:
        response: Bedrock Converse API response.

    Returns:
        Parsed response dictionary.
    """
    content = response.get("output", {}).get("message", {}).get("content", [])
    text_parts = []
    for block in content:
        if "text" in block:
            text_parts.append(block["text"])

    full_text = "\n".join(text_parts)

    return {
        "summary": full_text,
        "stop_reason": response.get("stopReason", "unknown"),
        "usage": response.get("usage", {}),
    }


async def run_litigation_risk_agent(
    case_facts: str,
    claim_types: list[str],
    jurisdiction: Optional[str] = None,
    question: Optional[str] = None,
    max_turns: int = 10,
) -> dict[str, Any]:
    """Execute the multi-turn litigation risk agent loop.

    Sends the initial prompt to Bedrock Claude, then iterates through
    tool calls until the model returns a final response.

    Args:
        case_facts: Description of the case facts.
        claim_types: Legal claims being asserted.
        jurisdiction: Applicable jurisdiction.
        question: Optional specific question.
        max_turns: Maximum tool-calling turns.

    Returns:
        Complete agent response with risk assessment, damages, settlement, etc.
    """
    client = get_bedrock_client()

    prompt = build_risk_prompt(case_facts, claim_types, jurisdiction, question)

    messages = [
        {"role": "user", "content": [{"text": prompt}]}
    ]

    tools = get_tool_definitions()
    tool_config = {"tools": tools}

    tool_calls_log = []
    turn = 0

    while turn < max_turns:
        turn += 1
        logger.info(f"Agent turn {turn}/{max_turns}")

        try:
            response = client.converse(
                modelId=MODEL_ID,
                messages=messages,
                system=[{"text": SYSTEM_PROMPT}],
                toolConfig=tool_config,
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": settings.bedrock_temperature,
                },
            )
        except Exception as e:
            logger.error(f"Bedrock Converse API error: {e}")
            raise RuntimeError(f"Failed to communicate with Bedrock: {e}") from e

        stop_reason = response.get("stopReason", "")

        if stop_reason == "end_turn":
            result = parse_final_response(response)
            result["tool_calls"] = tool_calls_log
            result["turns"] = turn
            return result

        if stop_reason == "tool_use":
            assistant_message = response["output"]["message"]
            messages.append(assistant_message)

            tool_results = []
            for block in assistant_message.get("content", []):
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use.get("input", {})
                    tool_use_id = tool_use["toolUseId"]

                    logger.info(f"Dispatching tool: {tool_name}")
                    tool_calls_log.append({
                        "turn": turn,
                        "tool": tool_name,
                        "input": tool_input,
                    })

                    try:
                        result = await dispatch_tool(tool_name, tool_input)
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"text": json.dumps(result, default=str)}],
                            }
                        })
                    except Exception as e:
                        logger.error(f"Tool {tool_name} failed: {e}")
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"text": json.dumps({"error": str(e)})}],
                                "status": "error",
                            }
                        })

            messages.append({"role": "user", "content": tool_results})
        else:
            logger.warning(f"Unexpected stop reason: {stop_reason}")
            result = parse_final_response(response)
            result["tool_calls"] = tool_calls_log
            result["turns"] = turn
            return result

    # Max turns reached
    logger.warning(f"Agent reached max turns ({max_turns})")
    return {
        "summary": "Analysis incomplete: maximum tool-calling turns reached.",
        "tool_calls": tool_calls_log,
        "turns": turn,
        "stop_reason": "max_turns",
    }
