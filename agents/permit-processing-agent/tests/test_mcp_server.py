"""Tests for MCP server (15+ tests)."""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))

from server import MCPServer
from handlers import PermitToolHandlers


class TestMCPServerProtocol:
    @pytest.fixture
    def server(self):
        return MCPServer()

    @pytest.mark.asyncio
    async def test_initialize(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {},
        })
        assert response["result"]["protocolVersion"] == "2024-11-05"
        assert "tools" in response["result"]["capabilities"]

    @pytest.mark.asyncio
    async def test_initialized_notification(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        })
        assert response is None  # notifications don't get responses

    @pytest.mark.asyncio
    async def test_tools_list(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        })
        tools = response["result"]["tools"]
        assert len(tools) == 8
        tool_names = [t["name"] for t in tools]
        assert "check_completeness" in tool_names
        assert "check_zoning" in tool_names

    @pytest.mark.asyncio
    async def test_tools_call_check_completeness(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "check_completeness",
                "arguments": {"permit_type": "electrical"},
            },
        })
        assert response["result"]["isError"] is False
        content = json.loads(response["result"]["content"][0]["text"])
        assert "is_complete" in content

    @pytest.mark.asyncio
    async def test_tools_call_check_zoning(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "check_zoning",
                "arguments": {"zoning_district": "R-1", "proposed_use": "single_family"},
            },
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert content["is_compliant"] is True

    @pytest.mark.asyncio
    async def test_tools_call_calculate_fees(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "calculate_fees",
                "arguments": {"permit_type": "building", "project_valuation": 100000},
            },
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert content["total_fees"] > 0

    @pytest.mark.asyncio
    async def test_tools_call_unknown_tool(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "nonexistent_tool", "arguments": {}},
        })
        assert response["result"]["isError"] is True

    @pytest.mark.asyncio
    async def test_unknown_method(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 7,
            "method": "unknown/method",
            "params": {},
        })
        assert "error" in response
        assert response["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_tools_call_route_review(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {
                "name": "route_review",
                "arguments": {"permit_type": "building"},
            },
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert "disciplines" in content

    @pytest.mark.asyncio
    async def test_tools_call_estimate_timeline(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {
                "name": "estimate_timeline",
                "arguments": {"permit_type": "building", "project_valuation": 500000},
            },
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert content["total_business_days"] > 0


class TestToolHandlers:
    @pytest.fixture
    def handlers(self):
        return PermitToolHandlers()

    @pytest.mark.asyncio
    async def test_dispatch_completeness(self, handlers):
        result = await handlers.dispatch("check_completeness", {"permit_type": "plumbing"})
        assert "is_complete" in result

    @pytest.mark.asyncio
    async def test_dispatch_zoning(self, handlers):
        result = await handlers.dispatch("check_zoning", {
            "zoning_district": "C-2", "proposed_use": "office"
        })
        assert result["is_compliant"] is True

    @pytest.mark.asyncio
    async def test_dispatch_code_review(self, handlers):
        result = await handlers.dispatch("review_building_code", {
            "occupancy_group": "B",
            "construction_type": "II-A",
            "proposed_area_sqft": 10000,
            "proposed_stories": 3,
        })
        assert "is_compliant" in result

    @pytest.mark.asyncio
    async def test_dispatch_environmental(self, handlers):
        result = await handlers.dispatch("check_environmental", {
            "wetlands_present": True,
            "is_federal_funding": True,
        })
        assert result["wetlands_present"] is True

    @pytest.mark.asyncio
    async def test_dispatch_unknown_raises(self, handlers):
        with pytest.raises(ValueError):
            await handlers.dispatch("unknown_tool", {})

    @pytest.mark.asyncio
    async def test_schedule_inspection_handler(self, handlers):
        result = await handlers.dispatch("schedule_inspection", {
            "permit_type": "electrical",
            "inspector_id": "insp-1",
        })
        assert "scheduled" in result
