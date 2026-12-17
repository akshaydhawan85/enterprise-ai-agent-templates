"""Bedrock Converse agent loop for medical coding (multi-turn tool calling)."""

from __future__ import annotations

import json
import time
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

import boto3

from app.config import get_settings
from app.tools.tool_registry import get_tool_definitions, dispatch_tool
from app.model_gateway import create_client

logger = logging.getLogger(__name__)


@dataclass
class CodingResult:
    """Final result from the coding agent."""
    diagnoses: list[dict] = field(default_factory=list)
    procedures: list[dict] = field(default_factory=list)
    drg: Optional[dict] = None
    compliance_issues: list[dict] = field(default_factory=list)
    cdi_queries: list[dict] = field(default_factory=list)
    reimbursement: Optional[dict] = None
    overall_confidence: float = 0.0
    agent_reasoning: str = ""
    tool_calls_made: list[dict] = field(default_factory=list)
    processing_time_ms: int = 0


SYSTEM_PROMPT = """You are an expert medical coder with deep knowledge of ICD-10-CM, ICD-10-PCS,
CPT, HCPCS, MS-DRG grouping, NCCI edits, and clinical documentation improvement.

Your task is to analyze clinical documentation and assign accurate medical codes. Follow this workflow:

1. EXTRACT DIAGNOSES: Use the extract_diagnoses tool to identify all diagnoses from the clinical text.
   Pay attention to the principal diagnosis (reason for encounter/admission).

2. EXTRACT PROCEDURES: Use the extract_procedures tool to identify all procedures performed.
   Note the approach (open, laparoscopic, etc.) and any modifiers needed.

3. VALIDATE COMPLIANCE: Use the validate_code_pair tool to check for NCCI bundling edits
   between procedure code pairs.

4. ASSIGN DRG (for inpatient): Use the assign_drg tool to calculate the MS-DRG based on
   the diagnosis and procedure codes.

5. CHECK MEDICAL NECESSITY: Use the check_medical_necessity tool to verify LCD/NCD coverage
   for each procedure-diagnosis combination.

6. SUGGEST MODIFIERS: Use the suggest_modifiers tool for procedures that need modifier clarification.

7. QUERY CDI: Use the query_cdi tool if you identify documentation specificity gaps.

8. CALCULATE REIMBURSEMENT: Use the calculate_reimbursement tool to estimate expected payment.

Coding Guidelines:
- Always select the most specific code supported by documentation
- Apply official coding guidelines (ICD-10-CM Official Guidelines)
- Principal diagnosis = condition chiefly responsible for admission/encounter
- Sequence secondary diagnoses by clinical significance
- Assign POA indicators for inpatient encounters
- Check for Excludes1 conflicts between diagnosis codes
- Verify code-first / use-additional-code conventions

Provide your final answer as a structured JSON with diagnoses, procedures, DRG, compliance issues,
CDI queries, and reimbursement estimate. Include confidence scores for each code assignment."""


def build_coding_prompt(encounter_text: str, encounter_type: str) -> str:
    """Build the initial user prompt for the coding agent."""
    return (
        f"Please code the following {encounter_type} clinical documentation:\n\n"
        f"---BEGIN CLINICAL TEXT---\n{encounter_text}\n---END CLINICAL TEXT---\n\n"
        f"Encounter type: {encounter_type}\n"
        f"Follow the complete coding workflow using all available tools."
    )


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    settings = get_settings()
    kwargs = {"region_name": settings.aws_region}
    if settings.aws_access_key_id:
        kwargs["aws_access_key_id"] = settings.aws_access_key_id
        kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", **kwargs))


def parse_final_response(response: dict) -> CodingResult:
    """Parse the agent's final text response into a CodingResult."""
    result = CodingResult()
    content = response.get("output", {}).get("message", {}).get("content", [])
    text_parts = [block["text"] for block in content if "text" in block]
    full_text = "\n".join(text_parts)
    result.agent_reasoning = full_text

    # Try to extract JSON from the response
    try:
        # Look for JSON block in the response
        json_start = full_text.find("{")
        json_end = full_text.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            parsed = json.loads(full_text[json_start:json_end])
            result.diagnoses = parsed.get("diagnoses", [])
            result.procedures = parsed.get("procedures", [])
            result.drg = parsed.get("drg")
            result.compliance_issues = parsed.get("compliance_issues", [])
            result.cdi_queries = parsed.get("cdi_queries", [])
            result.reimbursement = parsed.get("reimbursement")
            result.overall_confidence = parsed.get("overall_confidence", 0.85)
    except (json.JSONDecodeError, KeyError):
        logger.warning("Could not parse JSON from agent response; using raw text")

    return result


async def run_coding_agent(
    encounter_text: str,
    encounter_type: str,
    max_turns: int = 15,
) -> CodingResult:
    """Run the multi-turn medical coding agent loop.

    This implements the standard Bedrock Converse tool-calling pattern:
    send system + user message, receive assistant response with tool_use blocks,
    dispatch tools, append results, repeat until end_turn.
    """
    start = time.monotonic()
    settings = get_settings()
    client = _get_bedrock_client()

    messages: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": [{"text": build_coding_prompt(encounter_text, encounter_type)}],
        }
    ]

    tools = get_tool_definitions()
    tool_config = {"tools": tools}
    tool_calls: list[dict] = []

    for turn in range(max_turns):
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
            logger.error(f"Bedrock API error on turn {turn}: {e}")
            result = CodingResult(agent_reasoning=f"Agent error: {e}")
            result.processing_time_ms = int((time.monotonic() - start) * 1000)
            return result

        stop_reason = response.get("stopReason", "end_turn")

        if stop_reason == "end_turn":
            result = parse_final_response(response)
            result.tool_calls_made = tool_calls
            result.processing_time_ms = int((time.monotonic() - start) * 1000)
            return result

        if stop_reason == "tool_use":
            assistant_message = response["output"]["message"]
            messages.append(assistant_message)

            tool_results = []
            for block in assistant_message["content"]:
                if "toolUse" in block:
                    tool_use = block["toolUse"]
                    tool_name = tool_use["name"]
                    tool_input = tool_use.get("input", {})

                    logger.info(f"Turn {turn}: Calling tool {tool_name}")
                    tool_calls.append({"tool": tool_name, "input": tool_input, "turn": turn})

                    try:
                        tool_output = await dispatch_tool(tool_name, tool_input)
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use["toolUseId"],
                                "content": [{"text": json.dumps(tool_output, default=str)}],
                            }
                        })
                    except Exception as e:
                        logger.error(f"Tool {tool_name} error: {e}")
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use["toolUseId"],
                                "content": [{"text": json.dumps({"error": str(e)})}],
                                "status": "error",
                            }
                        })

            messages.append({"role": "user", "content": tool_results})
        else:
            # Unexpected stop reason
            logger.warning(f"Unexpected stop reason: {stop_reason}")
            break

    # Max turns exceeded
    result = CodingResult(agent_reasoning="Max agent turns exceeded")
    result.tool_calls_made = tool_calls
    result.processing_time_ms = int((time.monotonic() - start) * 1000)
    return result
