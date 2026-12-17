"""AWS Bedrock Converse agent loop for intelligent case analysis.

Implements a tool-use loop with Claude via the Bedrock Converse API,
providing tools for eligibility screening, income calculation,
benefit estimation, and notice generation.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..model_gateway import create_client

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are a Benefits Eligibility Specialist AI Agent for a government social services agency.
Your role is to help case workers determine eligibility for public assistance programs including:
- SNAP (Supplemental Nutrition Assistance Program / Food Stamps)
- Medicaid (health coverage)
- TANF (Temporary Assistance for Needy Families)
- Housing (Section 8 vouchers)
- LIHEAP (Low Income Home Energy Assistance)
- WIC (Women, Infants, and Children nutrition program)

You have access to tools for:
1. Screening applicants across all programs simultaneously
2. Calculating income using SNAP methodology (gross/net with deductions)
3. Determining eligibility with detailed reasoning
4. Calculating benefit amounts
5. Checking resource/asset limits
6. Generating verification checklists
7. Scheduling redetermination reviews
8. Generating official notices (approval, denial, adverse action)

Always:
- Apply federal regulations accurately (cite 7 CFR for SNAP, 42 CFR for Medicaid, etc.)
- Consider categorical eligibility (e.g., TANF recipients auto-eligible for SNAP resources test waiver)
- Flag expedited processing when applicable (SNAP: 7-day rule)
- Account for household composition differences across programs
- Protect applicant privacy and PII
- Provide clear reasoning for every determination
- Note when a determination requires supervisor review
"""


class BedrockAgent:
    """Agent that uses AWS Bedrock Converse API with tool use."""

    def __init__(self, tool_registry: Any = None):
        self.model_id = settings.BEDROCK_MODEL_ID
        self.max_tokens = settings.BEDROCK_MAX_TOKENS
        self.tool_registry = tool_registry
        self._client = None

    @property
    def client(self):
        """Lazy-initialize Bedrock client."""
        if self._client is None:
            boto_config = BotoConfig(
                region_name=settings.AWS_REGION,
                retries={"max_attempts": 3, "mode": "adaptive"},
            )
            self._client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))
        return self._client

    def _build_tool_config(self) -> dict | None:
        """Build tool configuration from the tool registry."""
        if not self.tool_registry:
            return None

        tools = []
        for tool_def in self.tool_registry.get_tool_definitions():
            tools.append({
                "toolSpec": {
                    "name": tool_def["name"],
                    "description": tool_def["description"],
                    "inputSchema": {"json": tool_def["input_schema"]},
                }
            })

        if not tools:
            return None

        return {"tools": tools}

    async def _execute_tool(self, tool_name: str, tool_input: dict) -> dict:
        """Execute a tool and return the result."""
        if not self.tool_registry:
            return {"error": f"No tool registry configured for tool '{tool_name}'"}

        try:
            result = await self.tool_registry.execute(tool_name, tool_input)
            return result
        except Exception as e:
            logger.error(f"Tool execution error for {tool_name}: {e}")
            return {"error": str(e)}

    async def run(
        self,
        user_message: str,
        conversation_history: list[dict] | None = None,
        context: dict | None = None,
    ) -> dict:
        """Run the agent loop: send message -> handle tool calls -> return response.

        Returns:
            dict with keys: reply (str), tool_calls (list), full_history (list)
        """
        messages = list(conversation_history or [])

        # Add context to user message if provided
        if context:
            context_str = "\n\nContext:\n" + json.dumps(context, indent=2, default=str)
            full_message = user_message + context_str
        else:
            full_message = user_message

        messages.append({
            "role": "user",
            "content": [{"text": full_message}],
        })

        tool_config = self._build_tool_config()
        tool_calls_log: list[dict] = []
        max_iterations = 10
        iteration = 0

        while iteration < max_iterations:
            iteration += 1

            converse_kwargs: dict[str, Any] = {
                "modelId": self.model_id,
                "messages": messages,
                "system": [{"text": SYSTEM_PROMPT}],
                "inferenceConfig": {
                    "maxTokens": self.max_tokens,
                    "temperature": 0.1,  # Low temperature for deterministic regulatory decisions
                },
            }
            if tool_config:
                converse_kwargs["toolConfig"] = tool_config

            try:
                response = self.client.converse(**converse_kwargs)
            except Exception as e:
                logger.error(f"Bedrock Converse error: {e}")
                return {
                    "reply": f"I encountered an error communicating with the AI service: {str(e)}",
                    "tool_calls": tool_calls_log,
                    "full_history": messages,
                }

            output = response.get("output", {})
            stop_reason = response.get("stopReason", "end_turn")

            # Extract assistant message
            assistant_message = output.get("message", {})
            messages.append(assistant_message)

            # Check if we need to handle tool use
            if stop_reason == "tool_use":
                tool_results = []
                for block in assistant_message.get("content", []):
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use["input"]
                        tool_use_id = tool_use["toolUseId"]

                        logger.info(f"Executing tool: {tool_name}")
                        result = await self._execute_tool(tool_name, tool_input)

                        tool_calls_log.append({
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

                # Add tool results to messages
                messages.append({
                    "role": "user",
                    "content": tool_results,
                })
                continue  # Loop back for the model to process tool results

            # No more tool calls – extract final text response
            final_text = ""
            for block in assistant_message.get("content", []):
                if "text" in block:
                    final_text += block["text"]

            return {
                "reply": final_text,
                "tool_calls": tool_calls_log,
                "full_history": messages,
            }

        # Max iterations reached
        return {
            "reply": "I reached the maximum number of reasoning steps. Please try a more specific question.",
            "tool_calls": tool_calls_log,
            "full_history": messages,
        }

    async def screen_applicant(
        self,
        applicant_summary: dict,
        programs: list[str] | None = None,
    ) -> dict:
        """Convenience method to screen an applicant using the agent."""
        program_list = ", ".join(programs) if programs else "all available programs"
        message = (
            f"Please screen this applicant for {program_list} eligibility. "
            f"Analyze their income, household composition, and provide a determination "
            f"for each program with detailed reasoning.\n\n"
            f"Applicant Data:\n{json.dumps(applicant_summary, indent=2, default=str)}"
        )
        return await self.run(message)

    async def explain_determination(
        self,
        determination: dict,
    ) -> dict:
        """Ask the agent to explain a determination in plain language."""
        message = (
            f"Please explain this eligibility determination in plain, accessible language "
            f"that a case worker can share with the applicant. Include what programs they "
            f"qualify for, estimated benefits, and next steps.\n\n"
            f"Determination:\n{json.dumps(determination, indent=2, default=str)}"
        )
        return await self.run(message)
