"""
Inventory Planner specialist — calculates alternative sourcing, safety stock
needs, and demand impact during disruptions.

Uses Bedrock Converse with the full model.
"""

from __future__ import annotations

import json
import logging
import math
from typing import Any

import boto3
from scipy import stats as scipy_stats

from config import settings
from agent.tools import INVENTORY_PLANNER_TOOLS
from integrations.sap_client import SAPClient
from model_gateway import create_client

logger = logging.getLogger(__name__)


class InventoryPlanner:
    """Specialist agent for inventory and sourcing decisions."""

    SYSTEM_PROMPT = (
        "You are a senior inventory planning specialist. Your role is to:\n"
        "1. Assess current inventory positions against demand.\n"
        "2. Calculate safety stock requirements under disruption scenarios.\n"
        "3. Identify and rank alternative suppliers.\n"
        "4. Quantify demand impact and recommend procurement actions.\n\n"
        "Always use the provided tools to gather real data. Provide specific "
        "quantities, costs, and timelines. Structure your output with sections: "
        "Current Position, Safety Stock Analysis, Alternative Sourcing, "
        "and Procurement Recommendations."
    )

    def __init__(self) -> None:
        self.bedrock = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        ))
        self.model_id = settings.bedrock_full_model
        self.sap = SAPClient()

    # ── Tool dispatch ────────────────────────────────────────────────

    async def _handle_tool_call(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        if tool_name == "query_inventory":
            return await self._query_inventory(tool_input)
        if tool_name == "find_alternative_suppliers":
            return await self._find_alternatives(tool_input)
        if tool_name == "calculate_safety_stock":
            return await self._calculate_safety_stock(tool_input)
        if tool_name == "check_demand_forecast":
            return await self._check_demand(tool_input)
        return {"error": f"Unknown tool: {tool_name}"}

    # ── Tool implementations ─────────────────────────────────────────

    async def _query_inventory(self, params: dict[str, Any]) -> dict[str, Any]:
        material_number = params["material_number"]
        plant = params.get("plant")
        include_pipeline = params.get("include_pipeline", True)

        try:
            positions = await self.sap.get_inventory_positions(
                material_number=material_number,
                plant=plant,
            )
            if not positions:
                positions = [{
                    "material_number": material_number,
                    "plant": plant or "ALL",
                    "unrestricted_stock": 0,
                    "in_transit": 0,
                    "on_order": 0,
                    "safety_stock": 0,
                    "note": "No data returned from SAP — positions may not exist.",
                }]
            return {"positions": positions, "include_pipeline": include_pipeline}
        except Exception as exc:
            logger.warning("SAP inventory query error: %s", exc)
            return {
                "positions": [{
                    "material_number": material_number,
                    "plant": plant or "ALL",
                    "unrestricted_stock": 0,
                    "error": str(exc),
                }],
            }

    async def _find_alternatives(self, params: dict[str, Any]) -> dict[str, Any]:
        material_number = params["material_number"]
        exclude_ids = set(params.get("exclude_supplier_ids", []))
        max_lt = params.get("max_lead_time_days")
        min_rel = params.get("min_reliability", 0.7)

        # In production this would call SAP Ariba / supplier master
        candidates = [
            {"supplier_id": "SUP-ALT-001", "name": "Alternate Mfg Co", "country": "Vietnam",
             "lead_time_days": 14, "reliability": 0.88, "unit_cost": 12.50, "currency": "USD"},
            {"supplier_id": "SUP-ALT-002", "name": "SecondSource Ltd", "country": "India",
             "lead_time_days": 21, "reliability": 0.82, "unit_cost": 10.75, "currency": "USD"},
            {"supplier_id": "SUP-ALT-003", "name": "EuroSupply GmbH", "country": "Germany",
             "lead_time_days": 10, "reliability": 0.93, "unit_cost": 18.00, "currency": "EUR"},
        ]

        results = []
        for c in candidates:
            if c["supplier_id"] in exclude_ids:
                continue
            if max_lt and c["lead_time_days"] > max_lt:
                continue
            if c["reliability"] < min_rel:
                continue
            results.append(c)

        results.sort(key=lambda s: (-s["reliability"], s["lead_time_days"]))
        return {"material_number": material_number, "alternatives": results}

    async def _calculate_safety_stock(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        King formula for safety stock:
            SS = Z * sqrt(LT * sigma_d^2 + d^2 * sigma_lt^2)
        where Z = service-level z-score.
        """
        material_number = params["material_number"]
        service_level = params.get("service_level", 0.95)
        lead_time = params.get("lead_time_days", 14.0)
        demand_per_day = params.get("demand_per_day", 100.0)
        demand_std = params.get("demand_std_dev", 20.0)
        lt_std = params.get("lead_time_std_dev", 3.0)

        z = scipy_stats.norm.ppf(service_level)
        safety_stock = z * math.sqrt(
            lead_time * (demand_std ** 2) + (demand_per_day ** 2) * (lt_std ** 2)
        )
        reorder_point = (demand_per_day * lead_time) + safety_stock

        return {
            "material_number": material_number,
            "service_level": service_level,
            "z_score": round(z, 4),
            "safety_stock_units": round(safety_stock, 1),
            "reorder_point_units": round(reorder_point, 1),
            "avg_daily_demand": demand_per_day,
            "avg_lead_time_days": lead_time,
            "formula": "King formula: Z * sqrt(LT * σ_d² + d² * σ_lt²)",
        }

    async def _check_demand(self, params: dict[str, Any]) -> dict[str, Any]:
        material_number = params["material_number"]
        plant = params.get("plant", "ALL")
        horizon = params.get("horizon_days", 90)

        # Production: query SAP Demand Management / IBP
        daily_demand = 100.0
        trend_pct = 2.5  # percent growth per month

        forecast = []
        for week in range(1, (horizon // 7) + 1):
            growth_factor = 1 + (trend_pct / 100) * (week / 4.33)
            weekly = daily_demand * 7 * growth_factor
            forecast.append({"week": week, "quantity": round(weekly, 1)})

        return {
            "material_number": material_number,
            "plant": plant,
            "horizon_days": horizon,
            "avg_daily_demand": daily_demand,
            "trend_pct_per_month": trend_pct,
            "weekly_forecast": forecast,
        }

    # ── Main entry point ─────────────────────────────────────────────

    async def analyse(
        self,
        query: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        messages: list[dict[str, Any]] = []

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
                toolConfig={"tools": INVENTORY_PLANNER_TOOLS},
                inferenceConfig={"maxTokens": 4096, "temperature": 0.2},
            )

            output_message = response["output"]["message"]
            messages.append(output_message)

            stop_reason = response["stopReason"]

            if stop_reason == "tool_use":
                tool_results: list[dict[str, Any]] = []
                for block in output_message["content"]:
                    if "toolUse" in block:
                        tu = block["toolUse"]
                        logger.info("Inventory planner calling tool: %s", tu["name"])
                        result = await self._handle_tool_call(tu["name"], tu["input"])
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tu["toolUseId"],
                                "content": [{"json": result}],
                            }
                        })
                messages.append({"role": "user", "content": tool_results})
            else:
                for block in output_message["content"]:
                    if "text" in block:
                        final_text += block["text"]
                break

        return {
            "analysis": final_text,
            "raw_messages": messages,
        }
