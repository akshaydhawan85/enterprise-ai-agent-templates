"""Bedrock Converse agent loop with multi-turn tool calling for pharmacovigilance."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from app.config import get_settings
from app.tools.tool_registry import get_tool_definitions, get_all_tool_names
from app.tools.extract_adverse_events import handle_extract_adverse_events
from app.tools.assess_causality import handle_assess_causality
from app.tools.detect_signals import handle_detect_signals
from app.tools.generate_icsr import handle_generate_icsr
from app.tools.search_literature import handle_search_literature
from app.tools.check_labeling import handle_check_labeling
from app.tools.calculate_expectedness import handle_calculate_expectedness
from app.tools.triage_case import handle_triage_case
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()

# Tool dispatch table
TOOL_HANDLERS = {
    "extract_adverse_events": handle_extract_adverse_events,
    "assess_causality": handle_assess_causality,
    "detect_signals": handle_detect_signals,
    "generate_icsr": handle_generate_icsr,
    "search_literature": handle_search_literature,
    "check_labeling": handle_check_labeling,
    "calculate_expectedness": handle_calculate_expectedness,
    "triage_case": handle_triage_case,
}


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    config = BotoConfig(
        region_name=settings.aws_region,
        retries={"max_attempts": 3, "mode": "adaptive"},
    )
    kwargs = {"config": config, "region_name": settings.aws_region}
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **kwargs))


def build_pv_system_prompt() -> str:
    """Build the system prompt for the pharmacovigilance agent."""
    return """You are a Pharmacovigilance AI Agent specializing in drug safety assessment.
Your role is to process Individual Case Safety Reports (ICSRs) by:

1. **Extracting adverse events** from case narratives and coding them to MedDRA terminology
2. **Assessing causality** between suspect drugs and adverse events using WHO-UMC and Naranjo algorithms
3. **Detecting safety signals** through disproportionality analysis
4. **Checking product labeling** to determine if events are listed/expected
5. **Calculating expectedness** to determine reporting timelines
6. **Triaging cases** for seriousness and reportability
7. **Generating ICSR reports** in E2B(R3) format for regulatory submission
8. **Searching literature** for supporting evidence

Always use the available tools to perform structured analysis. Process cases systematically:
- First extract adverse events from the narrative
- Then assess causality for each drug-event pair
- Check labeling and expectedness
- Triage the case
- Search literature for supporting evidence
- Detect signals if appropriate
- Generate regulatory reports as needed

Provide clear, evidence-based assessments following ICH and GVP guidelines.
Use MedDRA preferred terms for all adverse event coding.
Flag any serious, unexpected adverse events that require expedited reporting."""


def build_pv_prompt(
    case_narrative: str,
    drugs: list[dict[str, Any]],
    reporter_info: Optional[dict[str, Any]] = None,
) -> str:
    """Build the user prompt for case processing."""
    drug_list = "\n".join(
        f"- {d.get('drug_name', 'Unknown')}: {d.get('dose', 'N/A')} {d.get('route', 'N/A')}, "
        f"indication: {d.get('indication', 'N/A')}"
        for d in drugs
    )

    reporter_text = ""
    if reporter_info:
        reporter_text = (
            f"\nReporter: {reporter_info.get('reporter_qualification', 'Unknown')} "
            f"from {reporter_info.get('reporter_country', 'Unknown')}"
        )

    return f"""Process the following pharmacovigilance case:

## Case Narrative
{case_narrative}

## Suspect Drugs
{drug_list}
{reporter_text}

Please perform a complete safety assessment:
1. Extract all adverse events from the narrative and code them to MedDRA
2. Assess causality for each drug-event pair
3. Check if events are listed in product labeling
4. Calculate expectedness
5. Triage the case (seriousness, reportability)
6. Search relevant literature
7. Generate the case narrative in regulatory format

Provide a comprehensive assessment with all findings."""


async def dispatch_tool(tool_use: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a tool call to the appropriate handler.

    Args:
        tool_use: Dict with 'name' and 'input' keys from Bedrock response

    Returns:
        Tool result dict
    """
    tool_name = tool_use["name"]
    tool_input = tool_use.get("input", {})

    handler = TOOL_HANDLERS.get(tool_name)
    if not handler:
        return {
            "error": f"Unknown tool: {tool_name}",
            "available_tools": get_all_tool_names(),
        }

    try:
        logger.info(f"Dispatching tool: {tool_name}")
        result = await handler(tool_input)
        logger.info(f"Tool {tool_name} completed successfully")
        return result
    except Exception as exc:
        logger.error(f"Tool {tool_name} failed: {exc}")
        return {
            "error": f"Tool execution failed: {str(exc)}",
            "tool_name": tool_name,
        }


async def run_pharmacovigilance_agent(
    case_narrative: str,
    drugs: list[dict[str, Any]],
    reporter_info: Optional[dict[str, Any]] = None,
    max_turns: int = 15,
) -> dict[str, Any]:
    """Run the pharmacovigilance agent loop using Bedrock Converse API.

    This implements the standard multi-turn tool-calling pattern:
    1. Send user message + tools to Bedrock
    2. If response contains tool_use, execute tools and send results back
    3. Repeat until model returns end_turn or max turns reached

    Args:
        case_narrative: The case narrative text
        drugs: List of drug information dicts
        reporter_info: Optional reporter information
        max_turns: Maximum conversation turns to prevent infinite loops

    Returns:
        Complete processing result
    """
    start_time = time.time()

    client = _get_bedrock_client()
    tools = get_tool_definitions()

    system_prompt = build_pv_system_prompt()
    user_prompt = build_pv_prompt(case_narrative, drugs, reporter_info)

    messages = [
        {
            "role": "user",
            "content": [{"text": user_prompt}],
        }
    ]

    all_tool_results: list[dict[str, Any]] = []
    turn_count = 0

    while turn_count < max_turns:
        turn_count += 1
        logger.info(f"Agent turn {turn_count}/{max_turns}")

        try:
            response = client.converse(
                modelId=settings.bedrock_model_id,
                messages=messages,
                system=[{"text": system_prompt}],
                toolConfig={"tools": tools},
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": settings.bedrock_temperature,
                },
            )
        except Exception as exc:
            logger.error(f"Bedrock API call failed: {exc}")
            return {
                "error": f"Bedrock API error: {str(exc)}",
                "turns_completed": turn_count,
                "tool_results": all_tool_results,
                "processing_time_ms": int((time.time() - start_time) * 1000),
            }

        stop_reason = response.get("stopReason", "end_turn")
        assistant_message = response.get("output", {}).get("message", {})

        # If the model is done, extract the final response
        if stop_reason == "end_turn":
            final_text = _extract_text_from_message(assistant_message)
            return {
                "final_response": final_text,
                "tool_results": all_tool_results,
                "turns_completed": turn_count,
                "processing_time_ms": int((time.time() - start_time) * 1000),
                "stop_reason": stop_reason,
            }

        # If the model wants to use tools, dispatch them
        if stop_reason == "tool_use":
            messages.append(assistant_message)

            tool_result_contents = []
            for block in assistant_message.get("content", []):
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    logger.info(f"Tool call: {tool_use['name']} (ID: {tool_use['toolUseId']})")

                    result = await dispatch_tool(tool_use)
                    all_tool_results.append({
                        "tool_name": tool_use["name"],
                        "tool_input": tool_use.get("input", {}),
                        "tool_output": result,
                        "turn": turn_count,
                    })

                    tool_result_contents.append({
                        "toolResult": {
                            "toolUseId": tool_use["toolUseId"],
                            "content": [{"text": json.dumps(result, default=str)}],
                        }
                    })

            # Send tool results back
            messages.append({
                "role": "user",
                "content": tool_result_contents,
            })

        # Other stop reasons (max_tokens, etc.)
        else:
            final_text = _extract_text_from_message(assistant_message)
            return {
                "final_response": final_text,
                "tool_results": all_tool_results,
                "turns_completed": turn_count,
                "processing_time_ms": int((time.time() - start_time) * 1000),
                "stop_reason": stop_reason,
            }

    # Max turns reached
    return {
        "error": "Maximum conversation turns reached",
        "tool_results": all_tool_results,
        "turns_completed": turn_count,
        "processing_time_ms": int((time.time() - start_time) * 1000),
        "stop_reason": "max_turns",
    }


def _extract_text_from_message(message: dict[str, Any]) -> str:
    """Extract text content from a Bedrock message."""
    text_parts = []
    for block in message.get("content", []):
        if "text" in block:
            text_parts.append(block["text"])
    return "\n".join(text_parts)


async def run_single_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Run a single tool directly without the agent loop.

    Useful for testing or direct tool invocation via API.
    """
    handler = TOOL_HANDLERS.get(tool_name)
    if not handler:
        return {"error": f"Unknown tool: {tool_name}"}

    return await handler(tool_input)
