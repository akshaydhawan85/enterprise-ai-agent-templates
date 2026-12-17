"""Bedrock Converse agent loop with multi-turn tool calling."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from app.config import get_settings
from app.tools.tool_registry import ToolRegistry
from app.model_gateway import create_client

settings = get_settings()
logger = logging.getLogger(__name__)


class AgentConversation:
    """Tracks a multi-turn agent conversation."""

    def __init__(self, conversation_id: uuid.UUID | None = None) -> None:
        self.conversation_id = conversation_id or uuid.uuid4()
        self.messages: list[dict[str, Any]] = []
        self.tool_calls: list[dict[str, Any]] = []
        self.documents_referenced: list[uuid.UUID] = []

    def add_user_message(self, content: str) -> None:
        self.messages.append({"role": "user", "content": [{"text": content}]})

    def add_assistant_message(self, content: str) -> None:
        self.messages.append({"role": "assistant", "content": [{"text": content}]})

    def add_tool_use(self, tool_use_id: str, name: str, input_data: dict) -> None:
        self.messages.append({
            "role": "assistant",
            "content": [{"toolUse": {"toolUseId": tool_use_id, "name": name, "input": input_data}}],
        })

    def add_tool_result(self, tool_use_id: str, result: Any) -> None:
        self.messages.append({
            "role": "user",
            "content": [
                {"toolResult": {"toolUseId": tool_use_id, "content": [{"text": json.dumps(result, default=str)}]}}
            ],
        })


class BedrockAgent:
    """Multi-turn tool-calling agent backed by AWS Bedrock Converse API."""

    SYSTEM_PROMPT = """You are an eDiscovery AI assistant helping legal professionals with document review,
privilege detection, relevance classification, and production management.

You have access to tools for:
- Classifying document relevance to case issues
- Detecting attorney-client privilege
- Extracting entities and relationships
- Analyzing email threads
- Finding similar/duplicate documents
- Generating privilege log entries
- Assessing confidentiality and PII
- Calculating TAR metrics

Always explain your reasoning and cite specific document content when making assessments.
Be precise about confidence levels and flag cases that need human review.
Maintain defensibility by documenting your methodology."""

    MAX_TURNS = 10

    def __init__(self, matter_id: uuid.UUID | None = None) -> None:
        self.matter_id = matter_id
        self.registry = ToolRegistry()
        self._client = None

    async def process_message(
        self,
        message: str,
        conversation: AgentConversation | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Process a user message through the agent loop."""
        if conversation is None:
            conversation = AgentConversation()

        # Add context to the message if provided
        enriched_message = message
        if context:
            enriched_message = f"Context: {json.dumps(context, default=str)}\n\nUser request: {message}"

        conversation.add_user_message(enriched_message)

        # Agent loop: call model, handle tool calls, repeat
        for turn in range(self.MAX_TURNS):
            response = await self._call_bedrock(conversation)

            # Check if the response contains tool use
            stop_reason = response.get("stopReason", "end_turn")
            output_message = response.get("output", {}).get("message", {})
            content_blocks = output_message.get("content", [])

            if stop_reason == "tool_use":
                # Process tool calls
                for block in content_blocks:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_use_id = tool_use["toolUseId"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use["input"]

                        logger.info("Agent calling tool: %s", tool_name)
                        conversation.add_tool_use(tool_use_id, tool_name, tool_input)

                        # Execute tool
                        try:
                            tool_result = await self.registry.execute_tool(
                                tool_name, tool_input
                            )
                            conversation.tool_calls.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "output": tool_result,
                                "success": True,
                            })
                        except Exception as e:
                            logger.error("Tool %s failed: %s", tool_name, e)
                            tool_result = {"error": str(e)}
                            conversation.tool_calls.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "output": tool_result,
                                "success": False,
                            })

                        conversation.add_tool_result(tool_use_id, tool_result)

                        # Track referenced documents
                        if isinstance(tool_result, dict):
                            doc_id = tool_result.get("document_id")
                            if doc_id:
                                try:
                                    conversation.documents_referenced.append(uuid.UUID(str(doc_id)))
                                except ValueError:
                                    pass
            else:
                # Extract final text response
                final_text = ""
                for block in content_blocks:
                    if "text" in block:
                        final_text += block["text"]

                conversation.add_assistant_message(final_text)

                return {
                    "message": final_text,
                    "conversation_id": conversation.conversation_id,
                    "tool_calls": conversation.tool_calls,
                    "documents_referenced": conversation.documents_referenced,
                    "suggestions": self._extract_suggestions(final_text),
                }

        # Max turns exceeded
        return {
            "message": "I've reached the maximum number of reasoning steps. Please refine your request.",
            "conversation_id": conversation.conversation_id,
            "tool_calls": conversation.tool_calls,
            "documents_referenced": conversation.documents_referenced,
            "suggestions": [],
        }

    async def _call_bedrock(self, conversation: AgentConversation) -> dict[str, Any]:
        """Call AWS Bedrock Converse API."""
        try:
            import boto3

            if not self._client:
                self._client = create_client(bedrock_factory=lambda: boto3.client(
                    "bedrock-runtime", region_name=settings.aws_region
                ))

            tool_config = {"tools": self.registry.get_bedrock_tool_specs()}

            response = self._client.converse(
                modelId=settings.bedrock_model_id,
                system=[{"text": self.SYSTEM_PROMPT}],
                messages=conversation.messages,
                toolConfig=tool_config,
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": settings.bedrock_temperature,
                },
            )
            return response
        except ImportError:
            logger.warning("boto3 not available; returning mock response")
            return {
                "stopReason": "end_turn",
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [
                            {
                                "text": "I'd be happy to help with your eDiscovery task. "
                                "However, the AWS Bedrock client is not configured. "
                                "Please ensure boto3 is installed and credentials are set."
                            }
                        ],
                    }
                },
            }
        except Exception as e:
            logger.error("Bedrock Converse call failed: %s", e)
            return {
                "stopReason": "end_turn",
                "output": {
                    "message": {
                        "role": "assistant",
                        "content": [{"text": f"Error communicating with the AI model: {str(e)}"}],
                    }
                },
            }

    @staticmethod
    def _extract_suggestions(text: str) -> list[str]:
        """Extract actionable suggestions from the agent's response."""
        suggestions = []
        lines = text.split("\n")
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("- Suggest") or stripped.startswith("- Consider") or stripped.startswith("- You may"):
                suggestions.append(stripped.lstrip("- "))
            elif stripped.startswith("Next step"):
                suggestions.append(stripped)
        return suggestions[:5]
