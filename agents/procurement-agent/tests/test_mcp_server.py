"""Tests for MCP server -- 15+ test functions."""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from mcp_server.server import MCPServer
from mcp_server.handlers import TOOL_HANDLERS, TOOL_SCHEMAS


class TestMCPServerInit:
    def test_server_creation(self):
        server = MCPServer()
        assert len(server.tools) == 8
        assert len(server.handlers) == 8


class TestMCPInitialize:
    @pytest.mark.asyncio
    async def test_initialize(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert response["id"] == 1
        result = response["result"]
        assert result["protocolVersion"] == "2024-11-05"
        assert "tools" in result["capabilities"]

    @pytest.mark.asyncio
    async def test_initialize_server_info(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        info = response["result"]["serverInfo"]
        assert info["name"] == "procurement-agent-mcp"
        assert info["version"] == "1.0.0"


class TestMCPToolsList:
    @pytest.mark.asyncio
    async def test_tools_list(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tools = response["result"]["tools"]
        assert len(tools) == 8
        names = {t["name"] for t in tools}
        assert "evaluate_vendor" in names
        assert "calculate_tco" in names

    @pytest.mark.asyncio
    async def test_tools_have_schemas(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        for tool in response["result"]["tools"]:
            assert "inputSchema" in tool
            assert "description" in tool


class TestMCPToolsCall:
    @pytest.mark.asyncio
    async def test_call_evaluate_vendor(self):
        server = MCPServer()
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "evaluate_vendor", "arguments": {"defect_rate_ppm": 100, "audit_score": 80}},
        })
        result = response["result"]
        assert result["isError"] is False
        content = json.loads(result["content"][0]["text"])
        assert "composite_score" in content

    @pytest.mark.asyncio
    async def test_call_benchmark_price(self):
        server = MCPServer()
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "benchmark_price", "arguments": {"current_price": 100, "market_prices": [80, 90, 100, 110]}},
        })
        result = response["result"]
        assert result["isError"] is False

    @pytest.mark.asyncio
    async def test_call_calculate_tco(self):
        server = MCPServer()
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "calculate_tco", "arguments": {
                "item_description": "Server", "acquisition_costs": {"purchase": 10000},
                "annual_operating_costs": {"ops": 1000}, "useful_life_years": 3,
            }},
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert "total_npv" in content

    @pytest.mark.asyncio
    async def test_call_recommend_strategy(self):
        server = MCPServer()
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "recommend_strategy", "arguments": {
                "category_name": "IT", "annual_spend": 500000, "supply_risk": 70, "profit_impact": 80,
            }},
        })
        content = json.loads(response["result"]["content"][0]["text"])
        assert content["kraljic_quadrant"] == "Strategic"

    @pytest.mark.asyncio
    async def test_call_unknown_tool(self):
        server = MCPServer()
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "nonexistent", "arguments": {}},
        })
        assert response["error"]["code"] == -32601


class TestMCPEdgeCases:
    @pytest.mark.asyncio
    async def test_notification_no_response(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert response is None

    @pytest.mark.asyncio
    async def test_ping(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 10, "method": "ping", "params": {}})
        assert response["result"] == {}

    @pytest.mark.asyncio
    async def test_unknown_method(self):
        server = MCPServer()
        response = await server.handle_request({"jsonrpc": "2.0", "id": 11, "method": "foo/bar", "params": {}})
        assert "error" in response
        assert response["error"]["code"] == -32601


class TestToolHandlerMapping:
    def test_all_schemas_have_handlers(self):
        schema_names = {s["name"] for s in TOOL_SCHEMAS}
        handler_names = set(TOOL_HANDLERS.keys())
        assert schema_names == handler_names

    def test_handlers_are_callable(self):
        for name, handler in TOOL_HANDLERS.items():
            assert callable(handler), f"Handler for '{name}' is not callable"
