"""Bedrock Converse agent loop for grid optimization.

Implements a tool-use agent pattern:
1. Receive user message
2. Call Bedrock Converse with available tools
3. If model requests tool use, execute tool and feed result back
4. Repeat until model produces final response
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

import boto3
from botocore.config import Config as BotoConfig

from ..config import get_settings
from ..model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()

SYSTEM_PROMPT = """You are GridOptAI, an expert AI assistant for electric utility grid operations.

You help grid operators, dispatchers, and analysts with:
- Load forecasting and demand planning
- Renewable generation forecasting (solar, wind)
- Economic dispatch and unit commitment optimization
- Grid stability monitoring (frequency, voltage, reserves)
- Demand response event management
- Transmission congestion analysis and LMP calculation
- Operating reserve assessment

When analyzing grid conditions:
1. Always check current stability status first
2. Consider both immediate operational needs and near-term forecasts
3. Prioritize reliability and safety over cost optimization
4. Flag any conditions that may require operator intervention
5. Provide specific, actionable recommendations

Use the available tools to gather data and perform calculations. Always explain your reasoning."""


@dataclass
class ToolDefinition:
    """Tool definition for Bedrock Converse."""
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Any  # Callable


@dataclass
class AgentTurn:
    """A single turn in the agent conversation."""
    role: str  # "user" or "assistant"
    content: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)


class GridOptimizationAgent:
    """Bedrock Converse agent for grid optimization tasks."""

    MAX_ITERATIONS = 10

    def __init__(
        self,
        tools: list[ToolDefinition] | None = None,
        model_id: str | None = None,
        region: str | None = None,
    ):
        self.model_id = model_id or settings.bedrock_model_id
        self.region = region or settings.aws_region
        self.tools = tools or []
        self.tool_map: dict[str, ToolDefinition] = {t.name: t for t in self.tools}
        self._client = None

    @property
    def client(self):
        """Lazy-initialize Bedrock client."""
        if self._client is None:
            self._client = create_client(bedrock_factory=lambda: boto3.client(
                "bedrock-runtime",
                region_name=self.region,
                config=BotoConfig(
                    retries={"max_attempts": 3, "mode": "adaptive"},
                    read_timeout=120,
                ),
            ))
        return self._client

    def register_tool(self, tool: ToolDefinition) -> None:
        """Register a tool with the agent."""
        self.tools.append(tool)
        self.tool_map[tool.name] = tool

    def _build_tool_config(self) -> dict:
        """Build Bedrock Converse tool configuration."""
        tool_defs = []
        for tool in self.tools:
            tool_defs.append({
                "toolSpec": {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": {"json": tool.input_schema},
                }
            })
        return {"tools": tool_defs} if tool_defs else {}

    def _build_messages(self, history: list[AgentTurn]) -> list[dict]:
        """Build Bedrock Converse message history."""
        messages = []
        for turn in history:
            if turn.role == "user":
                content = [{"text": turn.content}]
                # Include tool results if any
                for tr in turn.tool_results:
                    content.append({
                        "toolResult": {
                            "toolUseId": tr["tool_use_id"],
                            "content": [{"json": tr["result"]}],
                        }
                    })
                messages.append({"role": "user", "content": content})
            elif turn.role == "assistant":
                content = []
                if turn.content:
                    content.append({"text": turn.content})
                for tc in turn.tool_calls:
                    content.append({
                        "toolUse": {
                            "toolUseId": tc["tool_use_id"],
                            "name": tc["name"],
                            "input": tc["input"],
                        }
                    })
                if content:
                    messages.append({"role": "assistant", "content": content})
        return messages

    async def _execute_tool(self, tool_name: str, tool_input: dict) -> dict:
        """Execute a registered tool and return result."""
        if tool_name not in self.tool_map:
            return {"error": f"Unknown tool: {tool_name}"}

        tool = self.tool_map[tool_name]
        try:
            result = await tool.handler(**tool_input)
            if isinstance(result, dict):
                return result
            if hasattr(result, "__dict__"):
                return {"result": str(result)}
            return {"result": str(result)}
        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}")
            return {"error": str(e)}

    async def run(
        self,
        user_message: str,
        conversation_history: list[AgentTurn] | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict:
        """Run the agent loop.

        1. Send user message to Bedrock
        2. Process any tool calls
        3. Repeat until final response or max iterations

        Returns:
            {
                "response": str,
                "tool_calls": list of tool call records,
                "recommendations": list of str,
                "alerts": list of str,
                "iterations": int,
            }
        """
        history = list(conversation_history or [])

        # Build user message with optional context
        message_text = user_message
        if context:
            context_str = json.dumps(context, indent=2, default=str)
            message_text = f"{user_message}\n\nCurrent grid context:\n```json\n{context_str}\n```"

        history.append(AgentTurn(role="user", content=message_text))

        tool_call_records = []
        iterations = 0

        while iterations < self.MAX_ITERATIONS:
            iterations += 1

            # Build request
            messages = self._build_messages(history)
            kwargs = {
                "modelId": self.model_id,
                "messages": messages,
                "system": [{"text": SYSTEM_PROMPT}],
                "inferenceConfig": {
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": 0.3,
                },
            }

            tool_config = self._build_tool_config()
            if tool_config:
                kwargs["toolConfig"] = tool_config

            # Call Bedrock Converse
            try:
                response = self.client.converse(**kwargs)
            except Exception as e:
                logger.error(f"Bedrock Converse error: {e}")
                return {
                    "response": f"Error communicating with AI service: {str(e)}",
                    "tool_calls": tool_call_records,
                    "recommendations": [],
                    "alerts": ["AI service error"],
                    "iterations": iterations,
                }

            # Parse response
            output = response.get("output", {})
            message = output.get("message", {})
            content_blocks = message.get("content", [])
            stop_reason = response.get("stopReason", "end_turn")

            # Extract text and tool use blocks
            response_text = ""
            tool_uses = []

            for block in content_blocks:
                if "text" in block:
                    response_text += block["text"]
                elif "toolUse" in block:
                    tool_uses.append(block["toolUse"])

            # If no tool use, we're done
            if stop_reason == "end_turn" or not tool_uses:
                # Parse recommendations and alerts from response text
                recommendations = self._extract_section(response_text, "recommendation")
                alerts = self._extract_section(response_text, "alert")

                return {
                    "response": response_text,
                    "tool_calls": tool_call_records,
                    "recommendations": recommendations,
                    "alerts": alerts,
                    "iterations": iterations,
                }

            # Process tool uses
            assistant_turn = AgentTurn(role="assistant", content=response_text)
            tool_results = []

            for tu in tool_uses:
                tool_use_id = tu["toolUseId"]
                tool_name = tu["name"]
                tool_input = tu.get("input", {})

                assistant_turn.tool_calls.append({
                    "tool_use_id": tool_use_id,
                    "name": tool_name,
                    "input": tool_input,
                })

                # Execute tool
                result = await self._execute_tool(tool_name, tool_input)

                tool_call_records.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "output": result,
                })

                tool_results.append({
                    "tool_use_id": tool_use_id,
                    "result": result,
                })

            history.append(assistant_turn)
            history.append(AgentTurn(
                role="user",
                content="",
                tool_results=tool_results,
            ))

        return {
            "response": "Agent reached maximum iterations without completing. Partial results may be available in tool_calls.",
            "tool_calls": tool_call_records,
            "recommendations": [],
            "alerts": ["Agent iteration limit reached"],
            "iterations": iterations,
        }

    @staticmethod
    def _extract_section(text: str, keyword: str) -> list[str]:
        """Extract bullet points from sections containing a keyword."""
        items = []
        in_section = False
        for line in text.split("\n"):
            lower = line.strip().lower()
            if keyword in lower and (":" in line or "#" in line):
                in_section = True
                continue
            if in_section:
                stripped = line.strip()
                if stripped.startswith(("-", "*", "1", "2", "3", "4", "5")):
                    items.append(stripped.lstrip("-*0123456789. "))
                elif stripped == "":
                    in_section = False
        return items
