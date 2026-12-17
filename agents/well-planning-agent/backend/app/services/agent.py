"""Bedrock Converse agent loop for Well Planning AI.

Orchestrates tool-use conversations with Claude via AWS Bedrock,
dispatching to domain-specific tools for trajectory design, casing
selection, mud engineering, cost estimation, risk assessment, and
formation analysis.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Optional

import boto3
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Well
from app.schemas import AgentChatResponse
from app.tools.tool_registry import TOOL_DEFINITIONS, ToolRegistry
from app.model_gateway import create_client

logger = logging.getLogger(__name__)
settings = get_settings()


class WellPlanningAgent:
    """AI Agent that converses with users and invokes drilling engineering tools."""

    SYSTEM_PROMPT = """You are a Well Planning AI Agent specializing in oil and gas drilling engineering.
You help drilling engineers, geologists, and reservoir engineers design and optimize drilling programs.

Your expertise includes:
- Directional well trajectory design (vertical, deviated, horizontal, ERD)
- Casing string design with burst/collapse/tension analysis
- Drilling fluid (mud) selection and property optimization
- AFE cost estimation and tracking
- Drilling risk assessment and mitigation planning
- Formation pressure analysis (pore pressure, fracture gradient)
- Rate of penetration optimization
- Regulatory compliance checks

When helping users:
1. Ask clarifying questions about well parameters if needed
2. Use the available tools to perform calculations and analyses
3. Explain your reasoning and the engineering principles behind recommendations
4. Highlight safety-critical considerations (kick tolerance, casing design factors)
5. Reference industry standards (API, NORSOK) when applicable
6. Always consider the mud weight window (pore pressure to fracture gradient)
7. Flag any risks that should be assessed before proceeding

Units: Use oilfield units (ft, ppg, psi, lb/ft) unless the user requests metric."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.tool_registry = ToolRegistry()
        self.client = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        ))

    async def chat(
        self,
        message: str,
        well_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        context: Optional[dict[str, Any]] = None,
        max_turns: int = 10,
    ) -> AgentChatResponse:
        """Run the agent conversation loop.

        Sends user message to Bedrock Claude, processes tool calls,
        and returns the final response with tool invocation history.

        Args:
            message: User's message.
            well_id: Optional well ID for context.
            user_id: User ID for audit.
            context: Additional context dict.
            max_turns: Maximum agent loop iterations.

        Returns:
            AgentChatResponse with text response and tool call history.
        """
        # Build context from well data if available
        well_context = ""
        if well_id:
            well_context = await self._build_well_context(well_id)

        system_parts = [{"text": self.SYSTEM_PROMPT}]
        if well_context:
            system_parts.append({"text": f"\n\nCurrent Well Context:\n{well_context}"})
        if context:
            system_parts.append({"text": f"\n\nAdditional Context:\n{json.dumps(context, indent=2)}"})

        messages = [{"role": "user", "content": [{"text": message}]}]
        tool_calls_history: list[dict[str, Any]] = []
        recommendations: list[str] = []

        for turn in range(max_turns):
            try:
                response = self.client.converse(
                    modelId=settings.bedrock_model_id,
                    system=system_parts,
                    messages=messages,
                    toolConfig={"tools": TOOL_DEFINITIONS},
                    inferenceConfig={
                        "maxTokens": settings.bedrock_max_tokens,
                        "temperature": settings.bedrock_temperature,
                    },
                )
            except Exception as e:
                logger.error("Bedrock API error: %s", str(e))
                return AgentChatResponse(
                    response=f"I encountered an error communicating with the AI service: {str(e)}. "
                             "Please check your AWS Bedrock configuration and try again.",
                    tool_calls=tool_calls_history,
                    well_id=well_id,
                    recommendations=recommendations,
                )

            output = response.get("output", {})
            stop_reason = response.get("stopReason", "end_turn")

            # Extract assistant message content
            assistant_content = output.get("message", {}).get("content", [])
            messages.append({"role": "assistant", "content": assistant_content})

            if stop_reason == "end_turn":
                # Final response - extract text
                final_text = ""
                for block in assistant_content:
                    if "text" in block:
                        final_text += block["text"]

                # Extract recommendations from response
                recommendations = self._extract_recommendations(final_text)

                return AgentChatResponse(
                    response=final_text,
                    tool_calls=tool_calls_history,
                    well_id=well_id,
                    recommendations=recommendations,
                )

            elif stop_reason == "tool_use":
                # Process tool calls
                tool_results = []

                for block in assistant_content:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use.get("input", {})
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Invoking tool: %s with input: %s", tool_name, json.dumps(tool_input)[:500])

                        try:
                            result = await self.tool_registry.invoke(
                                tool_name=tool_name,
                                params=tool_input,
                                db=self.db,
                                well_id=well_id,
                            )
                            tool_calls_history.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "output": result,
                                "success": True,
                            })
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": result}],
                                }
                            })
                        except Exception as e:
                            logger.error("Tool %s failed: %s", tool_name, str(e))
                            error_result = {"error": str(e)}
                            tool_calls_history.append({
                                "tool": tool_name,
                                "input": tool_input,
                                "output": error_result,
                                "success": False,
                            })
                            tool_results.append({
                                "toolResult": {
                                    "toolUseId": tool_use_id,
                                    "content": [{"json": error_result}],
                                    "status": "error",
                                }
                            })

                messages.append({"role": "user", "content": tool_results})
            else:
                break

        # If we exhausted turns, return what we have
        final_text = ""
        for block in messages[-1].get("content", []) if messages else []:
            if isinstance(block, dict) and "text" in block:
                final_text += block["text"]

        return AgentChatResponse(
            response=final_text or "I reached the maximum number of reasoning steps. Please try a more specific question.",
            tool_calls=tool_calls_history,
            well_id=well_id,
            recommendations=recommendations,
        )

    async def _build_well_context(self, well_id: uuid.UUID) -> str:
        """Build context string from well data for the system prompt."""
        result = await self.db.execute(select(Well).where(Well.id == well_id))
        well = result.scalar_one_or_none()
        if well is None:
            return ""

        context_parts = [
            f"Well Name: {well.name}",
            f"API Number: {well.api_number or 'Not assigned'}",
            f"Field: {well.field_name}",
            f"State: {well.state}, {well.country}",
            f"Well Type: {well.well_type.value}",
            f"Status: {well.status.value}",
            f"Total Depth (MD): {well.total_depth_md_ft:,.0f} ft",
            f"Total Depth (TVD): {well.total_depth_tvd_ft:,.0f} ft",
            f"Surface Location: {well.surface_latitude:.6f}, {well.surface_longitude:.6f}",
            f"Operator: {well.operator}",
        ]

        if well.rig_name:
            context_parts.append(f"Rig: {well.rig_name}")
        if well.objective:
            context_parts.append(f"Objective: {well.objective}")
        if well.water_depth_ft:
            context_parts.append(f"Water Depth: {well.water_depth_ft:,.0f} ft")

        return "\n".join(context_parts)

    @staticmethod
    def _extract_recommendations(text: str) -> list[str]:
        """Extract key recommendations from the agent's response text."""
        recommendations = []
        lines = text.split("\n")
        capture = False

        for line in lines:
            stripped = line.strip()
            lower = stripped.lower()

            if any(keyword in lower for keyword in ["recommend", "suggestion", "advise", "consider"]):
                if stripped and len(stripped) > 20:
                    # Clean up bullet points and numbering
                    cleaned = stripped.lstrip("- *0123456789.)")
                    if cleaned:
                        recommendations.append(cleaned.strip())
                capture = True
                continue

            if capture and stripped.startswith(("-", "*", ">")):
                cleaned = stripped.lstrip("- *>")
                if cleaned and len(cleaned) > 10:
                    recommendations.append(cleaned.strip())

            if capture and not stripped:
                capture = False

        return recommendations[:10]  # Limit to 10 recommendations
