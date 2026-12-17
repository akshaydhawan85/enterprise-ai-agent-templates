"""AWS Bedrock Converse agent loop for grant review automation."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..tools.tool_registry import ToolRegistry
from ..model_gateway import create_client

logger = logging.getLogger(__name__)


class GrantReviewAgent:
    """Agentic loop using AWS Bedrock Converse API with tool use."""

    MAX_ITERATIONS = 15

    def __init__(self, session_context: Optional[Dict[str, Any]] = None) -> None:
        boto_config = BotoConfig(
            region_name=settings.aws_region,
            retries={"max_attempts": 3, "mode": "adaptive"},
        )
        self.client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))
        self.model_id = settings.bedrock_model_id
        self.registry = ToolRegistry()
        self.session_context = session_context or {}
        self.conversation_history: List[Dict[str, Any]] = []

    @property
    def system_prompt(self) -> str:
        return (
            "You are an expert Grant Review AI Agent specializing in federal and nonprofit "
            "grant application evaluation. You help program officers, reviewers, and grants "
            "managers by automating eligibility checks, proposal scoring, budget analysis, "
            "compliance verification, conflict-of-interest detection, and narrative assessment.\n\n"
            "You have access to tools for each of these functions. When asked to review an "
            "application, use the appropriate tools to perform thorough analysis. Always cite "
            "specific regulatory references (e.g., 2 CFR 200.403 for allowable costs) when "
            "making compliance determinations.\n\n"
            "Follow federal grant review best practices:\n"
            "- Apply evaluation criteria consistently across all applications\n"
            "- Flag potential conflicts of interest before scoring\n"
            "- Verify eligibility before proceeding to merit review\n"
            "- Apply cost principles (allowable, allocable, reasonable) to budget review\n"
            "- Assess narrative quality using established rubrics\n"
            "- Maintain objectivity and document rationale for all determinations"
        )

    def _build_tool_config(self) -> Dict[str, Any]:
        """Build Bedrock Converse tool configuration from registry."""
        tools = []
        for name, spec in self.registry.get_tool_specs().items():
            tools.append({
                "toolSpec": {
                    "name": name,
                    "description": spec["description"],
                    "inputSchema": {"json": spec["parameters"]},
                }
            })
        return {"tools": tools} if tools else {}

    async def _execute_tool(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool from the registry and return its result."""
        try:
            result = await self.registry.execute(tool_name, tool_input, self.session_context)
            return {"status": "success", "result": result}
        except Exception as e:
            logger.error("Tool %s failed: %s", tool_name, str(e))
            return {"status": "error", "error": str(e)}

    def _call_bedrock(self, messages: List[Dict], tool_config: Dict) -> Dict:
        """Make a single Bedrock Converse API call."""
        kwargs: Dict[str, Any] = {
            "modelId": self.model_id,
            "messages": messages,
            "system": [{"text": self.system_prompt}],
            "inferenceConfig": {
                "maxTokens": settings.bedrock_max_tokens,
                "temperature": settings.bedrock_temperature,
            },
        }
        if tool_config:
            kwargs["toolConfig"] = tool_config
        return self.client.converse(**kwargs)

    async def run(self, user_message: str) -> Dict[str, Any]:
        """Run the agent loop: send message, handle tool calls, iterate until done."""
        self.conversation_history.append({
            "role": "user",
            "content": [{"text": user_message}],
        })

        tool_config = self._build_tool_config()
        tool_calls_made: List[Dict[str, Any]] = []
        iterations = 0

        while iterations < self.MAX_ITERATIONS:
            iterations += 1
            response = self._call_bedrock(self.conversation_history, tool_config)
            stop_reason = response.get("stopReason", "end_turn")
            output_message = response.get("output", {}).get("message", {})

            self.conversation_history.append(output_message)

            if stop_reason != "tool_use":
                # Extract final text response
                final_text = ""
                for block in output_message.get("content", []):
                    if "text" in block:
                        final_text += block["text"]
                return {
                    "response": final_text,
                    "tool_calls": tool_calls_made,
                    "metadata": {
                        "iterations": iterations,
                        "model_id": self.model_id,
                        "stop_reason": stop_reason,
                        "usage": response.get("usage", {}),
                    },
                }

            # Process tool use requests
            tool_results = []
            for block in output_message.get("content", []):
                if "toolUse" not in block:
                    continue
                tool_use = block["toolUse"]
                tool_name = tool_use["name"]
                tool_input = tool_use.get("input", {})
                tool_use_id = tool_use["toolUseId"]

                logger.info("Executing tool: %s", tool_name)
                result = await self._execute_tool(tool_name, tool_input)
                tool_calls_made.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "result": result,
                })

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"json": result}],
                    }
                })

            self.conversation_history.append({
                "role": "user",
                "content": tool_results,
            })

        return {
            "response": "Maximum iterations reached. Please refine your request.",
            "tool_calls": tool_calls_made,
            "metadata": {"iterations": iterations, "stop_reason": "max_iterations"},
        }

    def reset(self) -> None:
        """Clear conversation history for a new session."""
        self.conversation_history.clear()
