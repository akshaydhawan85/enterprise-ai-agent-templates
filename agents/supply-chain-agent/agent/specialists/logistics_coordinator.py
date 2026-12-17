"""
Logistics Coordinator specialist — handles shipment rerouting, expediting,
carrier coordination, and cost estimation.

Uses Bedrock Converse with the full model.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import boto3

from config import settings
from agent.tools import LOGISTICS_COORDINATOR_TOOLS
from integrations.logistics import LogisticsClient
from model_gateway import create_client

logger = logging.getLogger(__name__)


class LogisticsCoordinator:
    """Specialist agent for logistics and transportation decisions."""

    SYSTEM_PROMPT = (
        "You are a senior logistics coordinator. Your role is to:\n"
        "1. Track and assess current shipment statuses.\n"
        "2. Identify alternative shipping routes when disruptions occur.\n"
        "3. Coordinate expedited shipments when urgency is high.\n"
        "4. Estimate and compare shipping costs across carriers and modes.\n\n"
        "Always use the provided tools to get real data. Provide specific "
        "routes, carriers, costs, and ETAs. Structure your output with: "
        "Shipment Status, Route Options, Cost Comparison, and Recommendations."
    )

    def __init__(self) -> None:
        self.bedrock = create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        ))
        self.model_id = settings.bedrock_full_model
        self.logistics = LogisticsClient()

    # ── Tool dispatch ────────────────────────────────────────────────

    async def _handle_tool_call(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        if tool_name == "get_shipment_status":
            return await self._get_shipment_status(tool_input)
        if tool_name == "find_alternative_routes":
            return await self._find_routes(tool_input)
        if tool_name == "request_expedite":
            return await self._request_expedite(tool_input)
        if tool_name == "calculate_shipping_cost":
            return await self._calculate_cost(tool_input)
        return {"error": f"Unknown tool: {tool_name}"}

    # ── Tool implementations ─────────────────────────────────────────

    async def _get_shipment_status(self, params: dict[str, Any]) -> dict[str, Any]:
        tracking_number = params["tracking_number"]
        carrier = params["carrier"]

        try:
            status = await self.logistics.track_shipment(carrier, tracking_number)
            return status
        except Exception as exc:
            logger.warning("Tracking lookup failed for %s/%s: %s", carrier, tracking_number, exc)
            return {
                "tracking_number": tracking_number,
                "carrier": carrier,
                "status": "unknown",
                "error": str(exc),
            }

    async def _find_routes(self, params: dict[str, Any]) -> dict[str, Any]:
        origin = params["origin"]
        destination = params["destination"]
        weight_kg = params.get("weight_kg", 1000)
        mode = params.get("mode", "multimodal")
        max_transit = params.get("max_transit_days")

        try:
            rates = await self.logistics.get_rates(
                origin=origin,
                destination=destination,
                weight_kg=weight_kg,
            )
        except Exception as exc:
            logger.warning("Rate lookup failed: %s", exc)
            rates = []

        # Build alternative routes from rate data + hard-coded multimodal options
        routes = []
        for rate in rates:
            if max_transit and rate.get("transit_days", 999) > max_transit:
                continue
            routes.append(rate)

        # Add multimodal alternative if sea is too slow
        if mode in ("multimodal", "air") and not any(r.get("mode") == "air" for r in routes):
            routes.append({
                "carrier": "DHL Express",
                "mode": "air",
                "origin": origin,
                "destination": destination,
                "transit_days": 3,
                "cost_usd": weight_kg * 8.50,  # rough per-kg air rate
                "service": "express",
                "note": "Air freight fallback — premium cost.",
            })

        routes.sort(key=lambda r: r.get("transit_days", 999))
        return {
            "origin": origin,
            "destination": destination,
            "routes": routes,
        }

    async def _request_expedite(self, params: dict[str, Any]) -> dict[str, Any]:
        shipment_id = params["shipment_id"]
        carrier = params["carrier"]
        reason = params["reason"]
        target_date = params.get("target_delivery_date")

        # In production: call carrier API to request priority handling
        return {
            "shipment_id": shipment_id,
            "carrier": carrier,
            "expedite_status": "requested",
            "reason": reason,
            "target_delivery_date": target_date,
            "estimated_additional_cost_usd": 1500.00,
            "confirmation_expected_within": "4 hours",
            "note": "Expedite request submitted to carrier. Awaiting confirmation.",
        }

    async def _calculate_cost(self, params: dict[str, Any]) -> dict[str, Any]:
        origin = params["origin"]
        destination = params["destination"]
        weight_kg = params["weight_kg"]
        dimensions = params.get("dimensions_cm")
        service_levels = params.get("service_levels", ["standard", "express"])
        carriers = params.get("carriers", ["dhl", "fedex", "maersk"])

        quotes: list[dict[str, Any]] = []
        for carrier in carriers:
            for svc in service_levels:
                # Simplified cost model; production would hit real rate APIs
                base_per_kg = {
                    "economy": 1.20, "standard": 2.50, "express": 6.00, "priority": 9.50,
                }.get(svc, 3.00)
                carrier_factor = {
                    "dhl": 1.0, "fedex": 1.05, "maersk": 0.7, "ups": 1.02,
                }.get(carrier, 1.0)
                # Volumetric weight adjustment
                vol_weight = weight_kg
                if dimensions:
                    vol_weight = max(
                        weight_kg,
                        (dimensions.get("length", 0)
                         * dimensions.get("width", 0)
                         * dimensions.get("height", 0)) / 5000,
                    )
                cost = vol_weight * base_per_kg * carrier_factor
                transit = {
                    "economy": 21, "standard": 14, "express": 5, "priority": 3,
                }.get(svc, 14)

                quotes.append({
                    "carrier": carrier,
                    "service_level": svc,
                    "weight_kg": weight_kg,
                    "volumetric_weight_kg": round(vol_weight, 1),
                    "cost_usd": round(cost, 2),
                    "transit_days": transit,
                    "currency": "USD",
                })

        quotes.sort(key=lambda q: q["cost_usd"])
        return {
            "origin": origin,
            "destination": destination,
            "quotes": quotes,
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
                toolConfig={"tools": LOGISTICS_COORDINATOR_TOOLS},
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
                        logger.info("Logistics coordinator calling tool: %s", tu["name"])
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
