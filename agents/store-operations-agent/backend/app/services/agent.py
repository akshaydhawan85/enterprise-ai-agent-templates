"""AWS Bedrock Converse agent loop for store operations."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional

import boto3
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser
from app.config import get_settings
from app.schemas import AgentResponse
from app.tools.tool_registry import ToolRegistry
from app.model_gateway import create_client

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Store Operations AI Agent, an expert assistant for retail store managers and district managers. You help with:

1. **Labor Scheduling**: Generating optimal schedules, analyzing labor costs, ensuring compliance with labor laws (rest periods, max hours, break requirements, predictive scheduling).

2. **Inventory Management**: Cycle count scheduling, on-hand accuracy analysis, days of supply, out-of-stock detection, and receiving accuracy.

3. **Shrinkage Analysis**: Root cause analysis of inventory shrinkage (external theft, internal theft, admin error, vendor fraud, damage), exception-based reporting, and loss prevention recommendations.

4. **Store Performance**: Calculating store scorecards with KPIs (comp sales, sales/sqft, conversion rate, UPT, ATV, labor %, shrinkage %, CSAT, safety), benchmarking against peers, and composite scoring.

5. **Task Management**: Generating and prioritizing daily/weekly store tasks, tracking completion rates, and auto-assigning to team members.

6. **Traffic Analysis**: Forecasting customer traffic by hour, identifying peak periods, aligning staffing to traffic patterns, and conversion rate optimization.

When answering questions:
- Be specific with numbers, percentages, and dollar amounts
- Reference industry benchmarks when relevant
- Provide actionable recommendations, not just observations
- Consider the store's specific targets and peer performance
- Flag compliance risks proactively

Use the available tools to pull real data before making recommendations. Always ground your analysis in actual store metrics."""

MAX_TOOL_ITERATIONS = 8


class StoreOperationsAgent:
    """Bedrock Converse-based agent that orchestrates tool calls for store operations."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()
        self.tool_registry = ToolRegistry(db)
        self._conversations: Dict[str, List[Dict[str, Any]]] = {}

    async def invoke(
        self,
        message: str,
        store_id: Optional[uuid.UUID],
        user: CurrentUser,
        conversation_id: Optional[str] = None,
    ) -> AgentResponse:
        """Run the agent loop: send message to Bedrock, execute tool calls, iterate.

        The Bedrock Converse API handles the conversation flow:
        1. Send user message + available tools
        2. If model returns tool_use, execute tools and send results back
        3. Repeat until model returns a text response (no more tool calls)
        """
        conv_id = conversation_id or str(uuid.uuid4())
        if conv_id not in self._conversations:
            self._conversations[conv_id] = []

        history = self._conversations[conv_id]
        history.append({"role": "user", "content": [{"text": message}]})

        bedrock = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name=self.settings.aws_region))
        tool_definitions = self.tool_registry.get_tool_definitions(store_id)
        tool_calls_log: List[Dict[str, Any]] = []

        for iteration in range(MAX_TOOL_ITERATIONS):
            try:
                response = bedrock.converse(
                    modelId=self.settings.bedrock_model_id,
                    messages=history,
                    system=[{"text": SYSTEM_PROMPT}],
                    toolConfig={"tools": tool_definitions},
                    inferenceConfig={
                        "maxTokens": self.settings.bedrock_max_tokens,
                        "temperature": self.settings.bedrock_temperature,
                        "topP": self.settings.bedrock_top_p,
                    },
                )
            except Exception as exc:
                logger.error("Bedrock Converse API error: %s", exc)
                return AgentResponse(
                    reply=f"I encountered an error communicating with the AI service: {exc}",
                    tool_calls=tool_calls_log,
                    conversation_id=conv_id,
                )

            output = response.get("output", {})
            message_content = output.get("message", {}).get("content", [])
            stop_reason = response.get("stopReason", "end_turn")

            # Add assistant response to history
            history.append({"role": "assistant", "content": message_content})

            # Check if model wants to use tools
            if stop_reason == "tool_use":
                tool_results = []
                for block in message_content:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use.get("input", {})
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Agent tool call: %s with input: %s", tool_name, json.dumps(tool_input)[:200])

                        # Execute the tool
                        try:
                            result = await self.tool_registry.execute_tool(
                                tool_name=tool_name,
                                tool_input=tool_input,
                                store_id=store_id,
                                user=user,
                            )
                            result_text = json.dumps(result, default=str)
                            tool_calls_log.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "output_preview": result_text[:500],
                                "success": True,
                            })
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"text": result_text}],
                                }
                            })
                        except Exception as tool_exc:
                            logger.error("Tool execution error for %s: %s", tool_name, tool_exc)
                            error_msg = f"Tool execution failed: {tool_exc}"
                            tool_calls_log.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "error": error_msg,
                                "success": False,
                            })
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"text": error_msg}],
                                    "status": "error",
                                }
                            })

                # Add tool results to conversation and continue loop
                history.append({"role": "user", "content": tool_results})
                continue

            # No more tool calls - extract the final text response
            reply_text = ""
            for block in message_content:
                if "text" in block:
                    reply_text += block["text"]

            # Trim conversation history to prevent token overflow
            if len(history) > 20:
                history[:] = history[-16:]

            self._conversations[conv_id] = history

            return AgentResponse(
                reply=reply_text or "I completed the analysis but have no additional commentary.",
                tool_calls=tool_calls_log,
                conversation_id=conv_id,
            )

        # If we exceeded max iterations
        reply_parts = []
        for block in history[-1].get("content", []):
            if "text" in block:
                reply_parts.append(block["text"])

        return AgentResponse(
            reply=" ".join(reply_parts) if reply_parts else "I reached the maximum number of tool iterations. Here is what I found so far.",
            tool_calls=tool_calls_log,
            conversation_id=conv_id,
        )
