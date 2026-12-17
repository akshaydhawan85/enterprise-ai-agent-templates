"""MCP (Model Context Protocol) server for permit processing tools."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from handlers import PermitToolHandlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("mcp_server")


class MCPServer:
    """JSON-RPC based MCP server exposing permit processing tools."""

    def __init__(self):
        self.handlers = PermitToolHandlers()
        self._request_id = 0

    def _get_tool_list(self) -> list[dict[str, Any]]:
        """Return the list of available tools."""
        return [
            {
                "name": "check_completeness",
                "description": "Check permit application completeness against required document list",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "permit_type": {"type": "string", "enum": ["building", "electrical", "plumbing", "mechanical", "grading", "sign", "fence", "pool"]},
                        "building_subtype": {"type": "string", "enum": ["new_construction", "addition", "remodel", "demolition", "tenant_improvement", "adu"]},
                        "submitted_documents": {"type": "object"},
                    },
                    "required": ["permit_type"],
                },
            },
            {
                "name": "check_zoning",
                "description": "Verify zoning compliance for a property and proposed use",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "zoning_district": {"type": "string"},
                        "proposed_use": {"type": "string"},
                        "front_setback_ft": {"type": "number"},
                        "side_setback_ft": {"type": "number"},
                        "rear_setback_ft": {"type": "number"},
                        "building_height_ft": {"type": "number"},
                        "far": {"type": "number"},
                        "lot_coverage_pct": {"type": "number"},
                        "parking_spaces": {"type": "integer"},
                        "number_of_units": {"type": "integer"},
                        "building_area_sqft": {"type": "number"},
                    },
                    "required": ["zoning_district", "proposed_use"],
                },
            },
            {
                "name": "review_building_code",
                "description": "Review building plans against IBC 2021 building code requirements",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "occupancy_group": {"type": "string"},
                        "construction_type": {"type": "string"},
                        "proposed_area_sqft": {"type": "number"},
                        "proposed_stories": {"type": "integer"},
                        "has_sprinklers": {"type": "boolean"},
                        "use_type": {"type": "string"},
                        "floor_area_sqft": {"type": "number"},
                        "number_of_exits": {"type": "integer"},
                        "climate_zone": {"type": "integer"},
                    },
                    "required": [],
                },
            },
            {
                "name": "calculate_fees",
                "description": "Calculate permit fees based on ICC valuation table and project type",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "permit_type": {"type": "string"},
                        "project_valuation": {"type": "number"},
                        "is_government": {"type": "boolean"},
                        "is_affordable_housing": {"type": "boolean"},
                        "is_solar": {"type": "boolean"},
                    },
                    "required": ["permit_type"],
                },
            },
            {
                "name": "route_review",
                "description": "Route permit application to appropriate discipline reviewers",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "permit_type": {"type": "string"},
                        "building_subtype": {"type": "string"},
                        "is_otc": {"type": "boolean"},
                        "project_valuation": {"type": "number"},
                    },
                    "required": ["permit_type"],
                },
            },
            {
                "name": "schedule_inspection",
                "description": "Schedule required inspections for a permit",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "permit_type": {"type": "string"},
                        "inspector_id": {"type": "string"},
                        "start_date": {"type": "string"},
                    },
                    "required": ["permit_type"],
                },
            },
            {
                "name": "estimate_timeline",
                "description": "Estimate permit processing timeline based on complexity",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "permit_type": {"type": "string"},
                        "building_subtype": {"type": "string"},
                        "project_valuation": {"type": "number"},
                        "building_area_sqft": {"type": "number"},
                        "number_of_stories": {"type": "integer"},
                        "current_workload_pct": {"type": "number"},
                    },
                    "required": ["permit_type"],
                },
            },
            {
                "name": "check_environmental",
                "description": "Assess environmental review requirements (NEPA/CEQA/wetlands/ESA)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_type": {"type": "string"},
                        "disturbance_acres": {"type": "number"},
                        "is_federal_funding": {"type": "boolean"},
                        "wetlands_present": {"type": "boolean"},
                        "endangered_species": {"type": "boolean"},
                        "historical_site": {"type": "boolean"},
                        "flood_zone": {"type": "string"},
                    },
                    "required": [],
                },
            },
        ]

    async def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Handle a JSON-RPC request."""
        method = request.get("method", "")
        req_id = request.get("id")
        params = request.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "permit-processing-mcp",
                        "version": "1.0.0",
                    },
                },
            }

        if method == "notifications/initialized":
            return None  # Notification, no response

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": self._get_tool_list()},
            }

        if method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            try:
                result = await self.handlers.dispatch(tool_name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result, default=str)}],
                        "isError": False,
                    },
                }
            except Exception as e:
                logger.error("Tool error: %s - %s", tool_name, e)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    async def run_stdio(self):
        """Run the server using stdio transport."""
        logger.info("MCP server starting on stdio")
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

        writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
            asyncio.streams.FlowControlMixin, sys.stdout
        )
        writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

        while True:
            try:
                line = await reader.readline()
                if not line:
                    break
                request = json.loads(line.decode().strip())
                response = await self.handle_request(request)
                if response:
                    writer.write((json.dumps(response) + "\n").encode())
                    await writer.drain()
            except json.JSONDecodeError:
                continue
            except Exception as e:
                logger.error("Server error: %s", e)
                break

        logger.info("MCP server shutting down")


if __name__ == "__main__":
    server = MCPServer()
    asyncio.run(server.run_stdio())
