"""Bedrock Converse agent loop for patent analysis.

Implements multi-turn tool-calling agent that orchestrates patent
search, analysis, and landscape mapping through the Bedrock Converse API.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

MAX_TURNS = 15
SYSTEM_PROMPT = """You are an expert patent analyst AI agent. You help users with:
1. Prior art searches across multiple patent databases (USPTO, EPO, WIPO, Google Patents)
2. Patentability analysis under 35 USC 101 (eligibility), 102 (novelty), and 103 (non-obviousness)
3. Freedom-to-operate (FTO) assessments with claim chart mapping
4. Patent landscape and technology mapping
5. Design-around strategy development

You have access to tools for searching patents, parsing claims, analyzing novelty/obviousness,
mapping FTO claim charts, building technology landscapes, and monitoring new filings.

When analyzing patentability:
- For 101: Apply the Alice/Mayo two-step framework (judicial exception -> practical application -> significantly more)
- For 102: Perform element-by-element comparison against single references
- For 103: Use Graham v. John Deere factors and KSR rationales

Always cite specific patent numbers, claim elements, and legal standards in your analysis.
Provide actionable recommendations with confidence levels.
"""


class AgentLoop:
    """Multi-turn agent loop using AWS Bedrock Converse API."""

    def __init__(self, bedrock_client: Any, tool_registry: Any):
        self.bedrock_client = bedrock_client
        self.tool_registry = tool_registry
        self.model_id = settings.bedrock_model_id
        self.max_tokens = settings.bedrock_max_tokens

    async def run(
        self,
        user_message: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute the agent loop with tool calling."""
        messages = conversation_history or []
        messages.append({"role": "user", "content": [{"text": user_message}]})

        tool_config = self._build_tool_config()
        all_tool_calls: List[Dict[str, Any]] = []
        turns = 0

        while turns < MAX_TURNS:
            turns += 1

            try:
                response = self.bedrock_client.converse(
                    modelId=self.model_id,
                    messages=messages,
                    system=[{"text": SYSTEM_PROMPT}],
                    toolConfig=tool_config,
                    inferenceConfig={
                        "maxTokens": self.max_tokens,
                        "temperature": 0.1,
                        "topP": 0.9,
                    },
                )
            except Exception as exc:
                logger.error("Bedrock API error: %s", exc)
                return {
                    "reply": f"Error communicating with AI model: {exc}",
                    "tool_calls": all_tool_calls,
                    "conversation": messages,
                    "error": str(exc),
                }

            output = response.get("output", {})
            message = output.get("message", {})
            stop_reason = response.get("stopReason", "")

            messages.append(message)

            if stop_reason == "tool_use":
                tool_results = await self._process_tool_calls(message, context)
                all_tool_calls.extend(tool_results["calls"])
                messages.append({
                    "role": "user",
                    "content": tool_results["results"],
                })
            elif stop_reason == "end_turn":
                reply_text = self._extract_text(message)
                return {
                    "reply": reply_text,
                    "tool_calls": all_tool_calls,
                    "conversation": messages,
                    "turns": turns,
                }
            else:
                reply_text = self._extract_text(message)
                return {
                    "reply": reply_text,
                    "tool_calls": all_tool_calls,
                    "conversation": messages,
                    "turns": turns,
                    "stop_reason": stop_reason,
                }

        return {
            "reply": "Maximum conversation turns reached. Please refine your request.",
            "tool_calls": all_tool_calls,
            "conversation": messages,
            "turns": turns,
        }

    async def _process_tool_calls(
        self, message: Dict[str, Any], context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Process tool use blocks from the model response."""
        calls: List[Dict[str, Any]] = []
        results: List[Dict[str, Any]] = []

        for content_block in message.get("content", []):
            if "toolUse" not in content_block:
                continue

            tool_use = content_block["toolUse"]
            tool_name = tool_use["name"]
            tool_input = tool_use.get("input", {})
            tool_use_id = tool_use["toolUseId"]

            logger.info("Tool call: %s with input keys: %s", tool_name, list(tool_input.keys()))
            calls.append({
                "tool": tool_name,
                "input": tool_input,
                "id": tool_use_id,
                "timestamp": datetime.utcnow().isoformat(),
            })

            try:
                tool_result = await self.tool_registry.execute(
                    tool_name, tool_input, context
                )
                results.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"json": tool_result}],
                    }
                })
            except Exception as exc:
                logger.error("Tool execution error for %s: %s", tool_name, exc)
                results.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"text": f"Error: {exc}"}],
                        "status": "error",
                    }
                })

        return {"calls": calls, "results": results}

    def _build_tool_config(self) -> Dict[str, Any]:
        """Build Bedrock tool configuration from registry."""
        tools = self.tool_registry.get_tool_definitions()
        return {"tools": tools}

    def _extract_text(self, message: Dict[str, Any]) -> str:
        """Extract text content from a Bedrock message."""
        parts: List[str] = []
        for block in message.get("content", []):
            if "text" in block:
                parts.append(block["text"])
        return "\n".join(parts)

    # -------------------------------------------------------------------
    # Streaming variant
    # -------------------------------------------------------------------
    async def run_streaming(
        self,
        user_message: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Execute agent loop with streaming responses (yields chunks)."""
        messages = conversation_history or []
        messages.append({"role": "user", "content": [{"text": user_message}]})

        tool_config = self._build_tool_config()
        turns = 0

        while turns < MAX_TURNS:
            turns += 1

            try:
                response = self.bedrock_client.converse_stream(
                    modelId=self.model_id,
                    messages=messages,
                    system=[{"text": SYSTEM_PROMPT}],
                    toolConfig=tool_config,
                    inferenceConfig={"maxTokens": self.max_tokens, "temperature": 0.1},
                )

                collected_text = ""
                tool_use_blocks = []

                stream = response.get("stream", [])
                for event in stream:
                    if "contentBlockDelta" in event:
                        delta = event["contentBlockDelta"].get("delta", {})
                        if "text" in delta:
                            chunk = delta["text"]
                            collected_text += chunk
                            yield {"type": "text", "content": chunk}
                        elif "toolUse" in delta:
                            tool_use_blocks.append(delta["toolUse"])

                    if "messageStop" in event:
                        stop_reason = event["messageStop"].get("stopReason", "")
                        if stop_reason == "tool_use" and tool_use_blocks:
                            # Process tool calls and continue
                            message = {"role": "assistant", "content": []}
                            if collected_text:
                                message["content"].append({"text": collected_text})
                            for tu in tool_use_blocks:
                                message["content"].append({"toolUse": tu})
                            messages.append(message)

                            tool_results = await self._process_tool_calls(message, context)
                            messages.append({"role": "user", "content": tool_results["results"]})

                            for call in tool_results["calls"]:
                                yield {"type": "tool_call", "content": call}
                        else:
                            return

            except Exception as exc:
                logger.error("Streaming error: %s", exc)
                yield {"type": "error", "content": str(exc)}
                return
