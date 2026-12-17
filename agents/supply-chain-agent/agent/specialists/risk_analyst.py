"""
Risk Analyst specialist — assesses disruption severity, cascading impacts,
supplier risk profiles, and environmental/geopolitical threats.

Uses Bedrock Converse with the *full* model for nuanced analysis.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3

from config import settings
from agent.tools import RISK_ANALYST_TOOLS
from integrations.risk_feeds import RiskFeedClient
from integrations.sap_client import SAPClient
from model_gateway import create_client

logger = logging.getLogger(__name__)


class RiskAnalyst:
    """Specialist agent that evaluates supply chain risk."""

    SYSTEM_PROMPT = (
        "You are a senior supply chain risk analyst. Your role is to:\n"
        "1. Assess disruption severity on a 1-5 scale with detailed justification.\n"
        "2. Identify cascading impacts across supply tiers.\n"
        "3. Evaluate probability and duration of extended disruption.\n"
        "4. Recommend risk-mitigation priorities.\n\n"
        "Always use the provided tools to gather data before making assessments. "
        "Be precise with numbers and cite data sources. Structure your analysis "
        "with clear sections: Severity, Cascading Impacts, Duration Estimate, "
        "and Recommendations."
    )

    def __init__(self) -> None:
        self.bedrock = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        ))
        self.model_id = settings.bedrock_full_model
        self.risk_feeds = RiskFeedClient()
        self.sap = SAPClient()

    # ── Tool dispatch ────────────────────────────────────────────────

    async def _handle_tool_call(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool and return the result payload."""
        if tool_name == "assess_disruption_severity":
            return await self._assess_severity(tool_input)
        if tool_name == "check_supplier_risk":
            return await self._check_supplier_risk(tool_input)
        if tool_name == "get_weather_disruptions":
            return await self._get_weather(tool_input)
        if tool_name == "assess_geopolitical_risk":
            return await self._assess_geopolitical(tool_input)
        return {"error": f"Unknown tool: {tool_name}"}

    # ── Tool implementations ─────────────────────────────────────────

    async def _assess_severity(self, params: dict[str, Any]) -> dict[str, Any]:
        """Compute severity based on disruption type and scope."""
        disruption_type = params["disruption_type"]
        region = params["region"]
        affected_suppliers = params.get("affected_supplier_ids", [])
        affected_materials = params.get("affected_material_numbers", [])

        base_scores: dict[str, int] = {
            "weather": 3,
            "geopolitical": 4,
            "supplier_failure": 3,
            "logistics_delay": 2,
            "quality_issue": 3,
            "demand_spike": 2,
            "port_congestion": 3,
            "raw_material_shortage": 4,
        }
        severity = base_scores.get(disruption_type, 3)

        # Increase if many suppliers or critical materials affected
        if len(affected_suppliers) > 3:
            severity = min(severity + 1, 5)
        if len(affected_materials) > 5:
            severity = min(severity + 1, 5)

        # Check if any affected material is critical
        critical_materials: list[str] = []
        for mat in affected_materials:
            try:
                mat_data = await self.sap.get_material(mat)
                if mat_data and mat_data.get("critical"):
                    critical_materials.append(mat)
                    severity = min(severity + 1, 5)
            except Exception:
                logger.debug("Could not check criticality for %s", mat)

        return {
            "severity": severity,
            "disruption_type": disruption_type,
            "region": region,
            "affected_suppliers_count": len(affected_suppliers),
            "affected_materials_count": len(affected_materials),
            "critical_materials": critical_materials,
            "justification": (
                f"Severity {severity}/5 — base score for '{disruption_type}' is "
                f"{base_scores.get(disruption_type, 3)}, adjusted for "
                f"{len(affected_suppliers)} suppliers and "
                f"{len(affected_materials)} materials in {region}."
            ),
        }

    async def _check_supplier_risk(self, params: dict[str, Any]) -> dict[str, Any]:
        supplier_id = params["supplier_id"]
        include_financial = params.get("include_financial", True)
        include_history = params.get("include_history", True)

        # In production this would query a supplier-risk database / SAP Ariba
        result: dict[str, Any] = {
            "supplier_id": supplier_id,
            "reliability_score": 0.85,
            "geographic_risk": "medium",
            "single_source_risk": False,
        }
        if include_financial:
            result["financial_health"] = {
                "credit_rating": "BBB",
                "revenue_trend": "stable",
                "debt_ratio": 0.45,
            }
        if include_history:
            result["disruption_history"] = {
                "last_12_months": 1,
                "last_36_months": 3,
                "avg_resolution_days": 5.2,
            }
        return result

    async def _get_weather(self, params: dict[str, Any]) -> dict[str, Any]:
        lat = params["latitude"]
        lon = params["longitude"]
        try:
            alerts = await self.risk_feeds.get_weather_alerts(lat, lon)
            return {"alerts": alerts, "source": "NOAA api.weather.gov"}
        except Exception as exc:
            logger.warning("Weather API error: %s", exc)
            return {"alerts": [], "error": str(exc)}

    async def _assess_geopolitical(self, params: dict[str, Any]) -> dict[str, Any]:
        country = params["country"]
        categories = params.get("risk_categories", ["sanctions", "conflict", "political_stability"])
        try:
            risk_data = await self.risk_feeds.get_geopolitical_risk(country)
            filtered = {k: v for k, v in risk_data.items() if k in categories or k == "overall_risk"}
            return {"country": country, **filtered}
        except Exception as exc:
            logger.warning("Geopolitical risk fetch error: %s", exc)
            return {"country": country, "error": str(exc)}

    # ── Main entry point ─────────────────────────────────────────────

    async def analyse(
        self,
        query: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Run the risk-analysis conversation loop with Bedrock Converse.

        Returns a dict with keys: analysis, severity, recommendations, raw_messages.
        """
        messages: list[dict[str, Any]] = []

        # Build initial user message
        user_content = query
        if context:
            user_content += f"\n\nContext:\n```json\n{json.dumps(context, default=str)}\n```"

        messages.append({"role": "user", "content": [{"text": user_content}]})

        max_turns = 6
        final_text = ""

        for _turn in range(max_turns):
            response = self.bedrock.converse(
                modelId=self.model_id,
                system=[{"text": self.SYSTEM_PROMPT}],
                messages=messages,
                toolConfig={"tools": RISK_ANALYST_TOOLS},
                inferenceConfig={"maxTokens": 4096, "temperature": 0.2},
            )

            output_message = response["output"]["message"]
            messages.append(output_message)

            stop_reason = response["stopReason"]

            if stop_reason == "tool_use":
                tool_results: list[dict[str, Any]] = []
                for block in output_message["content"]:
                    if "toolUse" in block:
                        tool_use = block["toolUse"]
                        tool_name = tool_use["name"]
                        tool_input = tool_use["input"]
                        tool_use_id = tool_use["toolUseId"]

                        logger.info("Risk analyst calling tool: %s", tool_name)
                        result = await self._handle_tool_call(tool_name, tool_input)

                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool_use_id,
                                "content": [{"json": result}],
                            }
                        })

                messages.append({"role": "user", "content": tool_results})
            else:
                # end_turn or max_tokens — extract final text
                for block in output_message["content"]:
                    if "text" in block:
                        final_text += block["text"]
                break

        # Parse structured output from the model's response
        severity = self._extract_severity(final_text)
        recommendations = self._extract_recommendations(final_text)

        return {
            "analysis": final_text,
            "severity": severity,
            "recommendations": recommendations,
            "raw_messages": messages,
        }

    @staticmethod
    def _extract_severity(text: str) -> int:
        """Best-effort extraction of severity number from analysis text."""
        import re
        match = re.search(r"[Ss]everity[\s:]*(\d)", text)
        if match:
            return min(max(int(match.group(1)), 1), 5)
        return 3  # default moderate

    @staticmethod
    def _extract_recommendations(text: str) -> list[str]:
        """Best-effort extraction of recommendation bullet points."""
        import re
        recs: list[str] = []
        for line in text.splitlines():
            stripped = line.strip()
            if re.match(r"^[-*\d.]+\s", stripped) and len(stripped) > 20:
                recs.append(re.sub(r"^[-*\d.]+\s*", "", stripped))
        return recs[:10]
