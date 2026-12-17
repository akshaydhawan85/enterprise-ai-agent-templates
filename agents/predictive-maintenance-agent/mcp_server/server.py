"""MCP (Model Context Protocol) server for the Predictive Maintenance Agent.

Exposes the predictive maintenance tools as MCP resources and tools so that
any MCP-compatible client (Claude Desktop, etc.) can interact with the
maintenance system.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from handlers import (
    handle_analyze_root_cause,
    handle_check_parts,
    handle_detect_anomalies,
    handle_estimate_downtime,
    handle_generate_work_order,
    handle_get_maintenance_history,
    handle_predict_failure,
    handle_schedule_maintenance,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# MCP protocol implementation (JSON-RPC 2.0 over stdio)
# ---------------------------------------------------------------------------

TOOL_HANDLERS = {
    "detect_anomalies": handle_detect_anomalies,
    "predict_failure": handle_predict_failure,
    "analyze_root_cause": handle_analyze_root_cause,
    "schedule_maintenance": handle_schedule_maintenance,
    "check_parts_inventory": handle_check_parts,
    "estimate_downtime_cost": handle_estimate_downtime,
    "get_maintenance_history": handle_get_maintenance_history,
    "generate_work_order": handle_generate_work_order,
}

TOOL_DEFINITIONS = [
    {
        "name": "detect_anomalies",
        "description": "Detect anomalies in sensor time-series data for industrial equipment",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "sensor_data": {"type": "array", "items": {"type": "object"}},
                "zscore_threshold": {"type": "number"},
            },
            "required": ["asset_id", "sensor_data"],
        },
    },
    {
        "name": "predict_failure",
        "description": "Predict Remaining Useful Life and failure probability for equipment",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "sensor_channels": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["asset_id", "sensor_channels"],
        },
    },
    {
        "name": "analyze_root_cause",
        "description": "Identify probable root causes from observed symptoms using fault tree analysis",
        "inputSchema": {
            "type": "object",
            "properties": {
                "equipment_type": {"type": "string"},
                "failure_mode": {"type": "string"},
                "symptoms": {"type": "array", "items": {"type": "string"}},
                "criticality": {"type": "integer"},
            },
            "required": ["equipment_type", "failure_mode", "symptoms"],
        },
    },
    {
        "name": "schedule_maintenance",
        "description": "Find optimal maintenance window with cost-risk tradeoff analysis",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "rul_days": {"type": "number"},
                "health_index": {"type": "number"},
                "failure_cost_per_hour": {"type": "number"},
                "maintenance_cost": {"type": "number"},
            },
            "required": ["asset_id", "rul_days", "health_index", "failure_cost_per_hour", "maintenance_cost"],
        },
    },
    {
        "name": "check_parts_inventory",
        "description": "Check spare parts availability, EOQ, safety stock, and reorder needs",
        "inputSchema": {
            "type": "object",
            "properties": {
                "parts": {"type": "array", "items": {"type": "object"}},
                "service_level": {"type": "number"},
            },
            "required": ["parts"],
        },
    },
    {
        "name": "estimate_downtime_cost",
        "description": "Estimate financial impact of planned vs unplanned equipment downtime",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "downtime_hours": {"type": "number"},
                "failure_cost_per_hour": {"type": "number"},
                "is_planned": {"type": "boolean"},
            },
            "required": ["asset_id", "downtime_hours", "failure_cost_per_hour"],
        },
    },
    {
        "name": "get_maintenance_history",
        "description": "Retrieve maintenance history for an asset",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["asset_id"],
        },
    },
    {
        "name": "generate_work_order",
        "description": "Create a maintenance work order for an asset",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string"},
                "title": {"type": "string"},
                "priority": {"type": "string"},
                "description": {"type": "string"},
            },
            "required": ["asset_id", "title", "priority"],
        },
    },
]

RESOURCE_DEFINITIONS = [
    {
        "uri": "maintenance://assets/fleet-overview",
        "name": "Fleet Overview",
        "description": "Overview of all monitored equipment with health status",
        "mimeType": "application/json",
    },
    {
        "uri": "maintenance://knowledge/failure-modes",
        "name": "Failure Mode Database",
        "description": "Common failure modes, symptoms, and causes for industrial equipment",
        "mimeType": "application/json",
    },
]


async def handle_request(request: dict) -> dict:
    """Route a JSON-RPC request to the appropriate handler."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return _success(req_id, {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": {
                "name": "predictive-maintenance-mcp",
                "version": "1.0.0",
            },
        })

    if method == "tools/list":
        return _success(req_id, {"tools": TOOL_DEFINITIONS})

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments", {})
        handler = TOOL_HANDLERS.get(tool_name)
        if not handler:
            return _error(req_id, -32601, f"Unknown tool: {tool_name}")
        try:
            result = await handler(arguments)
            return _success(req_id, {
                "content": [{"type": "text", "text": json.dumps(result, default=str)}],
            })
        except Exception as e:
            return _error(req_id, -32000, str(e))

    if method == "resources/list":
        return _success(req_id, {"resources": RESOURCE_DEFINITIONS})

    if method == "resources/read":
        uri = params.get("uri", "")
        if uri == "maintenance://assets/fleet-overview":
            return _success(req_id, {
                "contents": [{
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps({"message": "Connect to backend API for live fleet data"}),
                }],
            })
        if uri == "maintenance://knowledge/failure-modes":
            from handlers import get_failure_modes_knowledge
            return _success(req_id, {
                "contents": [{
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(get_failure_modes_knowledge()),
                }],
            })
        return _error(req_id, -32602, f"Unknown resource: {uri}")

    if method == "notifications/initialized":
        return None  # No response for notifications

    return _error(req_id, -32601, f"Unknown method: {method}")


def _success(req_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


async def main():
    """Run the MCP server on stdio."""
    import sys

    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    logger.info("Predictive Maintenance MCP Server starting on stdio")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, None, asyncio.get_event_loop())

    while True:
        try:
            line = await reader.readline()
            if not line:
                break
            request = json.loads(line.decode().strip())
            response = await handle_request(request)
            if response is not None:
                writer.write((json.dumps(response) + "\n").encode())
                await writer.drain()
        except json.JSONDecodeError:
            continue
        except Exception as e:
            logger.error("Error processing request: %s", e)
            continue

    logger.info("MCP Server shutting down")


if __name__ == "__main__":
    asyncio.run(main())
