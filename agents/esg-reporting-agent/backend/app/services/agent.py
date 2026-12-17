"""Bedrock Converse agent loop for ESG reporting tasks.

Implements a tool-use agent that can calculate emissions, run materiality
assessments, map frameworks, analyze gaps, track targets, and generate
narratives through natural language interaction.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..tools.tool_registry import ToolRegistry
from ..model_gateway import create_client

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 10


class ESGAgent:
    """Conversational AI agent for ESG reporting tasks."""

    def __init__(self, tool_registry: Optional[ToolRegistry] = None):
        self.tool_registry = tool_registry or ToolRegistry()
        self.conversations: dict[str, list[dict[str, Any]]] = {}

        try:
            boto_config = BotoConfig(
                region_name=settings.aws_region,
                retries={"max_attempts": 3, "mode": "adaptive"},
            )
            self.client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))
        except Exception:
            self.client = None

    def _get_system_prompt(self) -> str:
        """Return the agent system prompt."""
        return (
            "You are an ESG (Environmental, Social, and Governance) reporting specialist AI agent. "
            "You help organizations with:\n"
            "- Calculating GHG emissions across Scope 1, 2, and 3\n"
            "- Running double materiality assessments\n"
            "- Mapping metrics to reporting frameworks (GRI, SASB, TCFD, CDP, CSRD)\n"
            "- Identifying gaps in framework compliance\n"
            "- Tracking progress against science-based targets\n"
            "- Generating disclosure narratives\n"
            "- Benchmarking ESG performance against peers\n"
            "- Calculating composite ESG scores\n\n"
            "Use the available tools to perform calculations and analyses. "
            "Explain your findings in clear, professional language suitable for "
            "sustainability officers and executives. Always cite the specific "
            "frameworks, standards, and methodologies used."
        )

    def _get_tool_definitions(self) -> list[dict[str, Any]]:
        """Get Bedrock-formatted tool definitions from the registry."""
        tools = self.tool_registry.list_tools()
        bedrock_tools = []
        for tool in tools:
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

    async def process_message(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Process a user message through the agent loop.

        Args:
            message: User's natural language message.
            conversation_id: Existing conversation ID for continuity.
            context: Additional context (organization data, etc.).

        Returns:
            Dict with response text, tool calls made, and conversation ID.
        """
        if conversation_id is None:
            conversation_id = str(uuid.uuid4())

        if conversation_id not in self.conversations:
            self.conversations[conversation_id] = []

        history = self.conversations[conversation_id]
        history.append({"role": "user", "content": [{"text": message}]})

        tool_calls_made: list[dict[str, Any]] = []
        final_response = ""

        for iteration in range(MAX_ITERATIONS):
            response = await self._call_model(history, context)

            if response is None:
                final_response = self._fallback_response(message, context)
                break

            stop_reason = response.get("stopReason", "end_turn")
            output_message = response.get("output", {}).get("message", {})
            content_blocks = output_message.get("content", [])

            history.append({"role": "assistant", "content": content_blocks})

            if stop_reason == "tool_use":
                tool_results = await self._process_tool_calls(content_blocks)
                tool_calls_made.extend(tool_results["calls"])
                history.append({
                    "role": "user",
                    "content": tool_results["result_blocks"],
                })
            else:
                # Extract text from content blocks
                text_parts = [b.get("text", "") for b in content_blocks if "text" in b]
                final_response = "\n".join(text_parts)
                break

        self.conversations[conversation_id] = history

        return {
            "response": final_response,
            "tool_calls": tool_calls_made,
            "conversation_id": conversation_id,
        }

    async def _call_model(
        self,
        messages: list[dict[str, Any]],
        context: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        """Call Bedrock Converse API."""
        if self.client is None:
            return None

        system_prompt = self._get_system_prompt()
        if context:
            system_prompt += f"\n\nCurrent context:\n{json.dumps(context, indent=2)}"

        try:
            response = self.client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": system_prompt}],
                messages=messages,
                toolConfig={"tools": self._get_tool_definitions()},
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": 0.2,
                    "topP": 0.9,
                },
            )
            return response
        except Exception as e:
            logger.error(f"Bedrock Converse call failed: {e}")
            return None

    async def _process_tool_calls(
        self, content_blocks: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Execute tool calls and format results for the conversation."""
        calls: list[dict[str, Any]] = []
        result_blocks: list[dict[str, Any]] = []

        for block in content_blocks:
            if "toolUse" not in block:
                continue

            tool_use = block["toolUse"]
            tool_name = tool_use["name"]
            tool_input = tool_use.get("input", {})
            tool_use_id = tool_use.get("toolUseId", str(uuid.uuid4()))

            logger.info(f"Executing tool: {tool_name} with input: {json.dumps(tool_input)[:200]}")

            try:
                result = await self.tool_registry.execute_tool(tool_name, tool_input)
                calls.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "output": result,
                    "success": True,
                })
                result_blocks.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"json": result}],
                    }
                })
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Tool {tool_name} failed: {error_msg}")
                calls.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "output": {"error": error_msg},
                    "success": False,
                })
                result_blocks.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"json": {"error": error_msg}}],
                        "status": "error",
                    }
                })

        return {"calls": calls, "result_blocks": result_blocks}

    def _fallback_response(
        self, message: str, context: Optional[dict[str, Any]] = None
    ) -> str:
        """Generate a fallback response when Bedrock is unavailable."""
        msg_lower = message.lower()

        if any(w in msg_lower for w in ["emission", "carbon", "scope", "ghg"]):
            return (
                "I can help you calculate GHG emissions across Scope 1, 2, and 3. "
                "To perform the calculation, I'll need your activity data including "
                "fuel consumption, electricity usage, and value chain activities. "
                "The calculation follows the GHG Protocol Corporate Standard using "
                "recognized emission factors. Please provide the specific data and "
                "I'll run the analysis."
            )
        elif any(w in msg_lower for w in ["materiality", "material"]):
            return (
                "I can run a double materiality assessment following the EU CSRD "
                "methodology. This evaluates both impact materiality (your organization's "
                "impact on people and environment) and financial materiality (how ESG "
                "topics affect your financial performance). Please provide your topic "
                "ratings and I'll generate the assessment."
            )
        elif any(w in msg_lower for w in ["framework", "gri", "sasb", "tcfd", "cdp", "csrd"]):
            return (
                "I can help map your ESG metrics to reporting frameworks including "
                "GRI, SASB, TCFD, CDP, and EU CSRD/ESRS. I'll also identify gaps "
                "in your current disclosures and recommend a remediation plan."
            )
        elif any(w in msg_lower for w in ["target", "sbti", "science"]):
            return (
                "I can help track progress against your science-based targets and "
                "validate SBTi alignment. I'll calculate your trajectory, remaining "
                "carbon budget, and identify any acceleration needed."
            )
        else:
            return (
                "I'm your ESG reporting AI agent. I can help with emissions calculations, "
                "materiality assessments, framework alignment, gap analysis, target tracking, "
                "report narrative generation, and ESG scoring. How can I assist you?"
            )

    def clear_conversation(self, conversation_id: str) -> None:
        """Clear a conversation's history."""
        self.conversations.pop(conversation_id, None)
