"""Agent orchestrator using Amazon Bedrock Converse API with multi-round tool calling."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import boto3

from agent.system_prompt import DISCLAIMER_TEXT, SYSTEM_PROMPT
from agent.tools import ToolExecutor, get_tool_config
from config import get_settings
from model_gateway import create_client

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """Runs the Bedrock Converse agent loop with mandatory citations and disclaimers."""

    MAX_ROUNDS = 10  # safety limit on tool-calling rounds

    def __init__(self) -> None:
        settings = get_settings()
        self._model_id = settings.bedrock_model_id
        self._max_tokens = settings.bedrock_max_tokens
        self._client = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        ))
        self._executor = ToolExecutor()

    async def run(
        self,
        user_message: str,
        *,
        conversation_history: list[dict[str, Any]] | None = None,
        jurisdiction_codes: list[str] | None = None,
        engagement_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute the full agent loop:
        1. Send user message with system prompt and tools
        2. If model requests tool use, execute tools and continue
        3. Repeat until model returns final text (or MAX_ROUNDS)
        4. Inject mandatory disclaimer
        5. Validate that citations are present
        """
        request_id = str(uuid.uuid4())
        logger.info("Agent run %s started", request_id)

        # Build initial messages
        messages = list(conversation_history or [])
        context_parts = []
        if jurisdiction_codes:
            context_parts.append(f"Focus jurisdictions: {', '.join(jurisdiction_codes)}")
        if engagement_id:
            context_parts.append(f"Engagement ID: {engagement_id}")
        context_prefix = (" ".join(context_parts) + "\n\n") if context_parts else ""

        messages.append({
            "role": "user",
            "content": [{"text": context_prefix + user_message}],
        })

        tool_config = get_tool_config()
        citations_collected: list[dict[str, Any]] = []
        all_tool_results: list[dict[str, Any]] = []

        for round_num in range(1, self.MAX_ROUNDS + 1):
            logger.info("Agent run %s — round %d", request_id, round_num)

            response = self._client.converse(
                modelId=self._model_id,
                system=[{"text": SYSTEM_PROMPT}],
                messages=messages,
                toolConfig=tool_config,
                inferenceConfig={
                    "maxTokens": self._max_tokens,
                    "temperature": 0.2,
                    "topP": 0.9,
                },
            )

            stop_reason = response.get("stopReason", "end_turn")
            output_message = response["output"]["message"]
            messages.append(output_message)

            # Check if the model wants to use tools
            if stop_reason == "tool_use":
                tool_results = await self._process_tool_calls(output_message, citations_collected)
                all_tool_results.extend(tool_results)
                messages.append({
                    "role": "user",
                    "content": [
                        {
                            "toolResult": {
                                "toolUseId": tr["toolUseId"],
                                "content": [{"json": tr["result"]}],
                            }
                        }
                        for tr in tool_results
                    ],
                })
                continue

            # Model returned final text — extract and post-process
            final_text = self._extract_text(output_message)
            final_text = self._inject_disclaimer(final_text)
            has_citations = self._validate_citations(final_text, citations_collected)

            return {
                "request_id": request_id,
                "analysis": final_text,
                "citations": citations_collected,
                "has_citations": has_citations,
                "tool_calls_made": len(all_tool_results),
                "rounds": round_num,
                "risk_level": self._assess_risk(final_text),
                "disclaimer_present": True,
            }

        # If we exhausted rounds, return what we have
        logger.warning("Agent run %s exhausted %d rounds", request_id, self.MAX_ROUNDS)
        return {
            "request_id": request_id,
            "analysis": (
                "Analysis incomplete — the agent reached the maximum number of tool-calling "
                "rounds. Please refine your query or break it into smaller questions."
                + DISCLAIMER_TEXT
            ),
            "citations": citations_collected,
            "has_citations": len(citations_collected) > 0,
            "tool_calls_made": len(all_tool_results),
            "rounds": self.MAX_ROUNDS,
            "risk_level": "high",
            "disclaimer_present": True,
        }

    async def _process_tool_calls(
        self,
        message: dict[str, Any],
        citations: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Execute all tool calls in the message and collect citation data."""
        results = []
        for block in message.get("content", []):
            if "toolUse" not in block:
                continue
            tool_use = block["toolUse"]
            tool_name = tool_use["name"]
            tool_input = tool_use["input"]
            tool_use_id = tool_use["toolUseId"]

            logger.info("Executing tool %s (id=%s)", tool_name, tool_use_id)
            result = await self._executor.execute(tool_name, tool_input)

            # Collect citations from research and treaty lookups
            if tool_name in ("research_tax_rule", "lookup_tax_treaty"):
                self._extract_citations(result, citations)
            if tool_name == "create_workpaper" and "citations" in result:
                for cit in result.get("citations", []):
                    citations.append(cit)

            results.append({
                "toolUseId": tool_use_id,
                "toolName": tool_name,
                "result": result,
            })
        return results

    @staticmethod
    def _extract_citations(
        result: dict[str, Any], citations: list[dict[str, Any]]
    ) -> None:
        """Pull citation objects from tool results."""
        for item in result.get("results", []):
            if "citation_ref" in item:
                citations.append({
                    "authority_type": item.get("authority_type", "unknown"),
                    "citation_ref": item["citation_ref"],
                    "title": item.get("title", ""),
                    "jurisdiction": item.get("jurisdiction", ""),
                })
        # Treaty lookups embed provisions
        if "treaty_reference" in result:
            citations.append({
                "authority_type": "treaty",
                "citation_ref": result["treaty_reference"],
                "title": result.get("treaty_name", ""),
                "jurisdiction": f"{result.get('country_a', '')}-{result.get('country_b', '')}",
            })

    @staticmethod
    def _extract_text(message: dict[str, Any]) -> str:
        """Extract text content from a Converse response message."""
        parts = []
        for block in message.get("content", []):
            if "text" in block:
                parts.append(block["text"])
        return "\n".join(parts)

    @staticmethod
    def _inject_disclaimer(text: str) -> str:
        """Ensure the mandatory disclaimer is present at the end of the response."""
        if "DISCLAIMER" not in text:
            text += DISCLAIMER_TEXT
        return text

    @staticmethod
    def _validate_citations(
        text: str, citations: list[dict[str, Any]]
    ) -> bool:
        """Check whether citations are present in the analysis."""
        has_inline = any(
            marker in text
            for marker in ["IRC", "Sec.", "Treas. Reg.", "Rev. Rul.", "Art.", "CTA", "KStG"]
        )
        return has_inline or len(citations) > 0

    @staticmethod
    def _assess_risk(text: str) -> str:
        """Simple heuristic risk assessment based on language in the analysis."""
        text_lower = text.lower()
        if any(w in text_lower for w in ["critical", "no clear authority", "novel theory", "penalty"]):
            return "critical"
        if any(w in text_lower for w in ["aggressive", "conflicting", "uncertain", "pending litigation"]):
            return "high"
        if any(w in text_lower for w in ["some uncertainty", "limited case law", "interpretive"]):
            return "medium"
        return "low"
