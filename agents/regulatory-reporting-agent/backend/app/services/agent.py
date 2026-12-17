"""Bedrock Converse agent loop for regulatory reporting.

Implements the agent loop that processes user queries, determines
which tools to call, and synthesizes responses using AWS Bedrock
Claude for regulatory report analysis and generation.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..model_gateway import create_client

logger = logging.getLogger(__name__)

# Maximum agent loop iterations to prevent runaway
MAX_ITERATIONS = 10


class AgentLoop:
    """Bedrock Converse-based agent loop with tool use."""

    def __init__(self, tool_registry: Any = None) -> None:
        self.tool_registry = tool_registry
        self._conversations: dict[str, list[dict[str, Any]]] = {}

        boto_config = BotoConfig(
            region_name=settings.aws_region,
            retries={"max_attempts": 3, "mode": "adaptive"},
        )
        self.client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))
        self.model_id = settings.bedrock_model_id

    @property
    def system_prompt(self) -> str:
        return (
            "You are a Regulatory Reporting AI Agent for financial institutions. "
            "You help compliance teams prepare, validate, and file regulatory reports "
            "including Call Reports (FFIEC 031/041/051), FR Y-9C, FR 2052a, and CCAR/DFAST "
            "stress tests. You can calculate capital ratios (Basel III/IV), liquidity metrics "
            "(LCR, NSFR), validate data quality, generate XBRL filings, track filing deadlines, "
            "and produce management narratives.\n\n"
            "When answering questions:\n"
            "- Use precise regulatory terminology\n"
            "- Cite specific regulatory requirements and thresholds\n"
            "- Show calculations step by step\n"
            "- Flag any data quality concerns\n"
            "- Recommend actions when issues are found\n"
            "- Always note when results should be reviewed by compliance officers"
        )

    def _get_tool_definitions(self) -> list[dict[str, Any]]:
        """Get tool definitions for Bedrock Converse API."""
        if self.tool_registry is None:
            return []
        return self.tool_registry.get_tool_definitions()

    def _get_or_create_conversation(self, conversation_id: Optional[str] = None) -> tuple[str, list[dict]]:
        """Get or create a conversation thread."""
        if conversation_id and conversation_id in self._conversations:
            return conversation_id, self._conversations[conversation_id]
        cid = conversation_id or str(uuid.uuid4())
        self._conversations[cid] = []
        return cid, self._conversations[cid]

    async def process_message(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Process a user message through the agent loop.

        Args:
            message: User's natural language query.
            conversation_id: Optional conversation thread ID for context.
            context: Additional context (institution data, report data, etc.).

        Returns:
            Dict with response message, conversation_id, tool_calls, sources.
        """
        cid, messages = self._get_or_create_conversation(conversation_id)

        # Add context to the message if provided
        enriched_message = message
        if context:
            enriched_message = f"{message}\n\nContext:\n{json.dumps(context, indent=2, default=str)}"

        messages.append({"role": "user", "content": [{"text": enriched_message}]})

        tool_calls_log: list[dict[str, Any]] = []
        sources: list[str] = []
        iterations = 0

        while iterations < MAX_ITERATIONS:
            iterations += 1

            try:
                request_params: dict[str, Any] = {
                    "modelId": self.model_id,
                    "messages": messages,
                    "system": [{"text": self.system_prompt}],
                    "inferenceConfig": {
                        "maxTokens": settings.bedrock_max_tokens,
                        "temperature": settings.bedrock_temperature,
                    },
                }

                tool_defs = self._get_tool_definitions()
                if tool_defs:
                    request_params["toolConfig"] = {"tools": tool_defs}

                response = self.client.converse(**request_params)

            except Exception as e:
                logger.error("Bedrock API call failed: %s", e)
                return {
                    "message": f"I encountered an error communicating with the AI model: {str(e)}",
                    "conversation_id": cid,
                    "tool_calls": tool_calls_log,
                    "sources": sources,
                }

            output = response.get("output", {})
            message_content = output.get("message", {})
            stop_reason = response.get("stopReason", "end_turn")

            messages.append(message_content)

            # Check for tool use
            if stop_reason == "tool_use":
                content_blocks = message_content.get("content", [])
                tool_results = []

                for block in content_blocks:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use.get("input", {})
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Agent calling tool: %s with input: %s", tool_name, json.dumps(tool_input, default=str))
                        tool_calls_log.append({
                            "tool": tool_name,
                            "input": tool_input,
                            "iteration": iterations,
                        })

                        # Execute the tool
                        try:
                            if self.tool_registry:
                                result = await self.tool_registry.execute_tool(tool_name, tool_input)
                            else:
                                result = {"error": f"Tool {tool_name} not available"}

                            sources.append(tool_name)
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": result}],
                                }
                            })
                        except Exception as e:
                            logger.error("Tool execution failed: %s - %s", tool_name, e)
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": {"error": str(e)}}],
                                    "status": "error",
                                }
                            })

                # Add tool results to messages
                messages.append({"role": "user", "content": tool_results})
                continue  # loop back for model to process results

            # No tool use - extract final text response
            final_text = ""
            for block in message_content.get("content", []):
                if "text" in block:
                    final_text += block["text"]

            return {
                "message": final_text,
                "conversation_id": cid,
                "tool_calls": tool_calls_log,
                "sources": list(set(sources)),
            }

        # Exceeded max iterations
        return {
            "message": "I've reached the maximum number of processing steps. Please try a more specific question.",
            "conversation_id": cid,
            "tool_calls": tool_calls_log,
            "sources": list(set(sources)),
        }

    def clear_conversation(self, conversation_id: str) -> None:
        """Clear a conversation thread."""
        self._conversations.pop(conversation_id, None)

    def get_conversation_history(self, conversation_id: str) -> list[dict[str, Any]]:
        """Get the message history for a conversation."""
        return self._conversations.get(conversation_id, [])
