"""Bedrock Converse agent loop for permit processing AI assistance."""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3

from ..config import get_settings
from ..tools.tool_registry import ToolRegistry
from ..model_gateway import create_client

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an AI assistant for a government permit processing department. You help
building officials, plan reviewers, inspectors, and applicants with:

1. **Permit Application Intake**: Check application completeness, categorize as OTC or plan check,
   and route to appropriate discipline reviewers.
2. **Zoning Compliance**: Verify land use permissions, setbacks, height limits, FAR, lot coverage,
   and parking requirements against the zoning code.
3. **Building Code Review**: Check compliance with IBC 2021 occupancy classifications, construction
   types, allowable area/height, means of egress, fire separations, ADA accessibility, and energy code.
4. **Fee Calculation**: Calculate permit fees based on ICC valuation tables, plan check fees,
   technology surcharges, and identify eligible waivers.
5. **Inspection Scheduling**: Determine required inspections, enforce sequencing rules, check
   inspector availability, and schedule inspections.
6. **Timeline Estimation**: Estimate review timelines based on project complexity, workload, and SLA targets.
7. **Environmental Review**: Assess NEPA/CEQA requirements, wetlands, endangered species, and stormwater.

Always cite specific code sections when referencing building or zoning codes. Be precise with
dimensional values and calculations. Flag items that require variance or special approval.
"""


class PermitAgent:
    """AI agent that uses AWS Bedrock Converse API with tool use for permit processing."""

    def __init__(self, tool_registry: Optional[ToolRegistry] = None):
        self.settings = get_settings()
        self.tool_registry = tool_registry or ToolRegistry()
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = create_client(bedrock_factory=lambda: boto3.client(
                "bedrock-runtime",
                region_name=self.settings.aws.region,
            ))
        return self._client

    def _build_tool_config(self) -> dict:
        """Build the toolConfig for Bedrock Converse API."""
        tools = []
        for name, tool_def in self.tool_registry.get_all_definitions().items():
            tools.append({
                "toolSpec": {
                    "name": name,
                    "description": tool_def["description"],
                    "inputSchema": {
                        "json": tool_def["input_schema"],
                    },
                },
            })
        return {"tools": tools} if tools else {}

    async def process_message(
        self,
        user_message: str,
        conversation_history: Optional[list[dict]] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Process a user message through the agent loop with tool use."""
        messages = list(conversation_history or [])
        messages.append({
            "role": "user",
            "content": [{"text": user_message}],
        })

        system_text = SYSTEM_PROMPT
        if context:
            system_text += f"\n\nCurrent context:\n{json.dumps(context, indent=2, default=str)}"

        tool_config = self._build_tool_config()
        all_tool_calls: list[dict] = []
        max_iterations = 10
        iteration = 0

        while iteration < max_iterations:
            iteration += 1

            converse_kwargs: dict[str, Any] = {
                "modelId": self.settings.aws.bedrock_model_id,
                "messages": messages,
                "system": [{"text": system_text}],
                "inferenceConfig": {
                    "maxTokens": self.settings.aws.bedrock_max_tokens,
                    "temperature": self.settings.aws.bedrock_temperature,
                },
            }
            if tool_config:
                converse_kwargs["toolConfig"] = tool_config

            try:
                response = self.client.converse(**converse_kwargs)
            except Exception as e:
                logger.error("Bedrock Converse API error: %s", e)
                return {
                    "response": f"Error communicating with AI service: {str(e)}",
                    "tool_calls": all_tool_calls,
                }

            output = response.get("output", {})
            message = output.get("message", {})
            stop_reason = response.get("stopReason", "end_turn")

            # Add assistant message to history
            messages.append(message)

            # Check for tool use
            if stop_reason == "tool_use":
                tool_results = []
                for content_block in message.get("content", []):
                    if "toolUse" in content_block:
                        tool_use = content_block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use["input"]
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Agent calling tool: %s with input: %s", tool_name, tool_input)
                        all_tool_calls.append({
                            "tool": tool_name,
                            "input": tool_input,
                        })

                        # Execute tool
                        try:
                            result = await self.tool_registry.execute(tool_name, tool_input)
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": result}],
                                },
                            })
                        except Exception as e:
                            logger.error("Tool execution error: %s - %s", tool_name, e)
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"text": f"Error: {str(e)}"}],
                                    "status": "error",
                                },
                            })

                # Add tool results to messages
                messages.append({
                    "role": "user",
                    "content": tool_results,
                })
                continue  # Loop back for the model to process tool results

            # No more tool calls - extract final text response
            response_text = ""
            for content_block in message.get("content", []):
                if "text" in content_block:
                    response_text += content_block["text"]

            return {
                "response": response_text,
                "tool_calls": all_tool_calls,
                "conversation_history": messages,
            }

        # Max iterations reached
        return {
            "response": "I've reached the maximum number of analysis steps. Here is what I found so far.",
            "tool_calls": all_tool_calls,
            "conversation_history": messages,
        }

    async def analyze_application(
        self,
        application_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Run a comprehensive analysis on a permit application."""
        prompt = f"""Analyze this permit application and provide a comprehensive review:

Application Data:
{json.dumps(application_data, indent=2, default=str)}

Please:
1. Check application completeness
2. Verify zoning compliance
3. Review building code compliance (if applicable)
4. Calculate estimated fees
5. Estimate review timeline
6. Identify any environmental review requirements
7. List all issues and required corrections

Provide your analysis in a structured format."""

        return await self.process_message(
            prompt,
            context={"analysis_type": "comprehensive_application_review"},
        )
