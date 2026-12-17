"""
Supervisor agent — the orchestration layer.

Uses Bedrock Converse with the *fast* model (Haiku) to classify incoming
queries, route them to the appropriate specialist(s), and merge outputs
into a unified response.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import boto3

from config import settings
from agent.specialists.risk_analyst import RiskAnalyst
from agent.specialists.inventory_planner import InventoryPlanner
from agent.specialists.logistics_coordinator import LogisticsCoordinator
from model_gateway import create_client

logger = logging.getLogger(__name__)


class SupervisorAgent:
    """
    Multi-agent supervisor that:
    1. Classifies the user query to determine which specialists are needed.
    2. Dispatches to one or more specialists with relevant context.
    3. Merges specialist outputs into a cohesive response plan.
    """

    CLASSIFICATION_SYSTEM = (
        "You are a supply chain control tower supervisor. Given a user query "
        "about a supply chain disruption or question, classify which specialists "
        "should handle it. Respond ONLY with a JSON object — no markdown fences, "
        "no extra text.\n\n"
        "Specialists:\n"
        "- risk_analyst: severity assessment, cascading risk, geopolitical/weather risk\n"
        "- inventory_planner: stock levels, safety stock, alternative suppliers, demand\n"
        "- logistics_coordinator: shipment tracking, rerouting, expediting, shipping cost\n\n"
        "JSON format:\n"
        '{"specialists": ["risk_analyst", "inventory_planner"], '
        '"reasoning": "brief explanation", '
        '"priority": "critical|high|medium|low"}'
    )

    MERGE_SYSTEM = (
        "You are a supply chain control tower supervisor. You have received "
        "analyses from specialist agents. Merge them into a single, executive-level "
        "response that includes:\n"
        "1. Situation Summary (2-3 sentences)\n"
        "2. Risk Assessment (severity 1-5, key risks)\n"
        "3. Recommended Actions (prioritised list)\n"
        "4. Estimated Impact (cost, timeline)\n"
        "5. Next Steps\n\n"
        "Be concise and actionable. Use the specialist data — do not invent numbers."
    )

    def __init__(self) -> None:
        self.bedrock = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        ))
        self.fast_model = settings.bedrock_fast_model

        # Specialist instances
        self.specialists: dict[str, Any] = {
            "risk_analyst": RiskAnalyst(),
            "inventory_planner": InventoryPlanner(),
            "logistics_coordinator": LogisticsCoordinator(),
        }

        # Conversation state keyed by session_id
        self._sessions: dict[str, list[dict[str, Any]]] = {}

    # ── Classification ───────────────────────────────────────────────

    async def _classify(self, query: str) -> dict[str, Any]:
        """Use the fast model to decide which specialists to invoke."""
        response = self.bedrock.converse(
            modelId=self.fast_model,
            system=[{"text": self.CLASSIFICATION_SYSTEM}],
            messages=[{"role": "user", "content": [{"text": query}]}],
            inferenceConfig={"maxTokens": 256, "temperature": 0.0},
        )

        raw = ""
        for block in response["output"]["message"]["content"]:
            if "text" in block:
                raw += block["text"]

        try:
            classification = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Classification parse failed, defaulting to all specialists. Raw: %s", raw)
            classification = {
                "specialists": ["risk_analyst", "inventory_planner", "logistics_coordinator"],
                "reasoning": "Parse error — routing to all specialists.",
                "priority": "high",
            }

        # Validate specialist names
        valid = {"risk_analyst", "inventory_planner", "logistics_coordinator"}
        classification["specialists"] = [
            s for s in classification.get("specialists", []) if s in valid
        ]
        if not classification["specialists"]:
            classification["specialists"] = list(valid)

        return classification

    # ── Specialist dispatch ──────────────────────────────────────────

    async def _dispatch(
        self,
        specialist_names: list[str],
        query: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Call each specialist and collect results."""
        results: dict[str, dict[str, Any]] = {}

        for name in specialist_names:
            specialist = self.specialists.get(name)
            if specialist is None:
                logger.error("Unknown specialist: %s", name)
                continue

            logger.info("Dispatching to specialist: %s", name)
            try:
                result = await specialist.analyse(query, context=context)
                results[name] = result
            except Exception as exc:
                logger.exception("Specialist %s failed", name)
                results[name] = {"analysis": f"Error: {exc}", "error": True}

        return results

    # ── Merge ────────────────────────────────────────────────────────

    async def _merge(
        self,
        query: str,
        classification: dict[str, Any],
        specialist_results: dict[str, dict[str, Any]],
    ) -> str:
        """Merge specialist outputs into a single executive response."""
        summaries: list[str] = []
        for name, result in specialist_results.items():
            analysis = result.get("analysis", "No analysis available.")
            summaries.append(f"## {name.replace('_', ' ').title()}\n{analysis}")

        combined = "\n\n".join(summaries)
        merge_prompt = (
            f"Original query: {query}\n\n"
            f"Classification: {json.dumps(classification)}\n\n"
            f"Specialist analyses:\n{combined}"
        )

        response = self.bedrock.converse(
            modelId=self.fast_model,
            system=[{"text": self.MERGE_SYSTEM}],
            messages=[{"role": "user", "content": [{"text": merge_prompt}]}],
            inferenceConfig={"maxTokens": 2048, "temperature": 0.3},
        )

        merged = ""
        for block in response["output"]["message"]["content"]:
            if "text" in block:
                merged += block["text"]

        return merged

    # ── Public API ───────────────────────────────────────────────────

    async def handle_query(
        self,
        query: str,
        session_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Full pipeline: classify -> dispatch -> merge.

        Returns a dict with the merged response plus metadata.
        """
        session_id = session_id or str(uuid.uuid4())

        # Store conversation history
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        self._sessions[session_id].append({"role": "user", "content": query})

        # Build context from conversation history
        full_context = context or {}
        if len(self._sessions[session_id]) > 1:
            full_context["conversation_history"] = self._sessions[session_id][-5:]

        # Step 1: classify
        classification = await self._classify(query)
        logger.info(
            "Classification: specialists=%s, priority=%s",
            classification["specialists"],
            classification.get("priority"),
        )

        # Step 2: dispatch to specialists
        specialist_results = await self._dispatch(
            classification["specialists"], query, full_context,
        )

        # Step 3: merge
        merged_response = await self._merge(query, classification, specialist_results)

        # Store assistant response in session
        self._sessions[session_id].append({"role": "assistant", "content": merged_response})

        return {
            "session_id": session_id,
            "response": merged_response,
            "classification": classification,
            "specialist_outputs": {
                name: result.get("analysis", "")
                for name, result in specialist_results.items()
            },
        }

    async def handle_disruption(self, disruption_data: dict[str, Any]) -> dict[str, Any]:
        """
        Specialised entry point for disruption events — always routes to
        risk_analyst first, then conditionally to other specialists based
        on severity.
        """
        query = (
            f"Analyse this supply chain disruption and recommend response actions:\n"
            f"Title: {disruption_data.get('title', 'Unknown')}\n"
            f"Type: {disruption_data.get('disruption_type', 'unknown')}\n"
            f"Region: {disruption_data.get('region', 'unknown')}\n"
            f"Description: {disruption_data.get('description', '')}\n"
            f"Affected suppliers: {disruption_data.get('affected_suppliers', [])}\n"
            f"Affected materials: {disruption_data.get('affected_materials', [])}"
        )

        # Always start with risk analyst
        specialists = ["risk_analyst"]
        risk_result = await self.specialists["risk_analyst"].analyse(query, context=disruption_data)

        severity = risk_result.get("severity", 3)

        # If severity >= 3, pull in inventory planner
        if severity >= 3:
            specialists.append("inventory_planner")
        # If severity >= 4, also pull in logistics coordinator
        if severity >= 4:
            specialists.append("logistics_coordinator")

        specialist_results = {"risk_analyst": risk_result}

        # Dispatch additional specialists
        if len(specialists) > 1:
            extra = await self._dispatch(
                specialists[1:], query, context=disruption_data,
            )
            specialist_results.update(extra)

        classification = {
            "specialists": specialists,
            "reasoning": f"Severity {severity} triggered escalation.",
            "priority": "critical" if severity >= 4 else "high" if severity >= 3 else "medium",
        }

        merged = await self._merge(query, classification, specialist_results)

        return {
            "response": merged,
            "severity": severity,
            "classification": classification,
            "specialist_outputs": {
                name: result.get("analysis", "")
                for name, result in specialist_results.items()
            },
            "recommendations": risk_result.get("recommendations", []),
        }
