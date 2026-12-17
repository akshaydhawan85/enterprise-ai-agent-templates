"""
Bedrock Converse orchestrator — drives the agentic tool-use loop,
max 8 rounds of tool calls before forcing a final answer.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from agent.system_prompt import SYSTEM_PROMPT
from agent.tools import TOOL_DEFINITIONS, execute_tool
from config import get_settings
from model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()


def _get_bedrock_client():
    """Create a Bedrock Runtime client."""
    boto_config = BotoConfig(
        region_name=settings.bedrock.region,
        retries={"max_attempts": 3, "mode": "adaptive"},
    )
    return create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))


def _serialize_tool_result(result: Any) -> str:
    """Serialize a tool result to JSON string, handling Decimal and UUID."""
    def default_serializer(obj):
        if hasattr(obj, "__str__"):
            return str(obj)
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    return json.dumps(result, default=default_serializer, indent=2)


class ClaimsOrchestrator:
    """
    Orchestrates the AI claims adjuster conversation loop using
    AWS Bedrock Converse API with tool use.
    """

    MAX_ROUNDS = settings.bedrock.max_rounds  # 8

    def __init__(self, session=None):
        self.client = _get_bedrock_client()
        self.model_id = settings.bedrock.model_id
        self.session = session  # DB session for tool execution
        self.conversation_history: list[dict[str, Any]] = []

    async def process_claim(
        self,
        user_message: str,
        *,
        claim_context: Optional[dict[str, Any]] = None,
        conversation_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Process a claim-related user message through the agentic loop.

        Args:
            user_message: The user's message or instruction
            claim_context: Optional context about the claim being processed
            conversation_id: Optional ID to maintain conversation state

        Returns:
            {
                "response": str,        # Final text response
                "tool_calls": list,      # Tools that were called
                "rounds": int,           # Number of rounds executed
                "stop_reason": str,      # Why the loop ended
            }
        """
        # Build the user message with optional context
        content_blocks = []
        if claim_context:
            context_text = (
                f"Current claim context:\n"
                f"```json\n{json.dumps(claim_context, indent=2, default=str)}\n```\n\n"
            )
            content_blocks.append({"text": context_text + user_message})
        else:
            content_blocks.append({"text": user_message})

        self.conversation_history.append({
            "role": "user",
            "content": content_blocks,
        })

        tool_calls_log: list[dict[str, Any]] = []
        rounds = 0
        stop_reason = "max_rounds"

        while rounds < self.MAX_ROUNDS:
            rounds += 1
            logger.info(f"Orchestrator round {rounds}/{self.MAX_ROUNDS}")

            try:
                response = self.client.converse(
                    modelId=self.model_id,
                    messages=self.conversation_history,
                    system=[{"text": SYSTEM_PROMPT}],
                    toolConfig={"tools": TOOL_DEFINITIONS},
                    inferenceConfig={
                        "maxTokens": settings.bedrock.max_tokens,
                        "temperature": settings.bedrock.temperature,
                    },
                )
            except Exception as e:
                logger.error(f"Bedrock API error: {e}")
                return {
                    "response": f"I encountered an error communicating with the AI service: {str(e)}",
                    "tool_calls": tool_calls_log,
                    "rounds": rounds,
                    "stop_reason": "error",
                }

            output = response.get("output", {})
            response_stop_reason = response.get("stopReason", "end_turn")
            assistant_message = output.get("message", {})

            # Add assistant message to history
            if assistant_message:
                self.conversation_history.append(assistant_message)

            # Check if the model wants to use tools
            if response_stop_reason == "tool_use":
                tool_results = await self._process_tool_calls(assistant_message, tool_calls_log)

                # Add tool results to conversation
                self.conversation_history.append({
                    "role": "user",
                    "content": tool_results,
                })
            else:
                # Model is done — extract final response
                stop_reason = response_stop_reason
                break

        # Extract the final text response
        final_response = self._extract_text_response(
            self.conversation_history[-1] if self.conversation_history else {}
        )

        # If we hit max rounds, append a note
        if stop_reason == "max_rounds":
            final_response += (
                "\n\n[Note: Maximum processing rounds reached. "
                "Some analysis may be incomplete. Please review the findings above "
                "and request additional analysis if needed.]"
            )

        return {
            "response": final_response,
            "tool_calls": tool_calls_log,
            "rounds": rounds,
            "stop_reason": stop_reason,
        }

    async def _process_tool_calls(
        self,
        assistant_message: dict[str, Any],
        tool_calls_log: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Process tool use requests from the assistant message.
        Returns tool result content blocks.
        """
        tool_results = []

        for block in assistant_message.get("content", []):
            if "toolUse" not in block:
                continue

            tool_use = block["toolUse"]
            tool_name = tool_use["name"]
            tool_input = tool_use.get("input", {})
            tool_use_id = tool_use["toolUseId"]

            logger.info(f"Executing tool: {tool_name} with input keys: {list(tool_input.keys())}")

            # Execute the tool
            try:
                result = await execute_tool(tool_name, tool_input, self.session)
                result_str = _serialize_tool_result(result)
                status = "success"
            except Exception as e:
                logger.error(f"Tool execution error ({tool_name}): {e}")
                result_str = json.dumps({"error": str(e)})
                result = {"error": str(e)}
                status = "error"

            # Log the tool call
            tool_calls_log.append({
                "tool_name": tool_name,
                "tool_input": tool_input,
                "tool_output_preview": result_str[:500],
                "status": status,
            })

            # Build tool result block
            tool_results.append({
                "toolResult": {
                    "toolUseId": tool_use_id,
                    "content": [{"json": result}],
                    "status": status,
                },
            })

        return tool_results

    def _extract_text_response(self, message: dict[str, Any]) -> str:
        """Extract text from an assistant message."""
        texts = []
        for block in message.get("content", []):
            if isinstance(block, dict) and "text" in block:
                texts.append(block["text"])
        return "\n".join(texts) if texts else "Assessment complete. Please review the tool results above."

    def reset_conversation(self):
        """Reset conversation history for a new claim."""
        self.conversation_history = []


async def run_claim_assessment(
    session,
    *,
    claim_data: dict[str, Any],
    instruction: str = "Perform a comprehensive assessment of this claim.",
) -> dict[str, Any]:
    """
    Convenience function to run a full claim assessment.
    """
    orchestrator = ClaimsOrchestrator(session=session)

    result = await orchestrator.process_claim(
        instruction,
        claim_context=claim_data,
    )

    return result
