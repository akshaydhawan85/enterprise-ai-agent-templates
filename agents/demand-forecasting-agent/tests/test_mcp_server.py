"""Tests for MCP server — 16 tests covering request routing, tool listing,
tool execution, error handling, and protocol compliance.
"""

import json
import pytest
from unittest.mock import patch, AsyncMock
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from server import handle_request, SERVER_INFO


class TestInitialize:
    @pytest.mark.asyncio
    async def test_initialize_returns_server_info(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        response = await handle_request(request)
        assert response["result"]["serverInfo"]["name"] == "demand-forecasting-agent"
        assert response["result"]["protocolVersion"] == "2024-11-05"

    @pytest.mark.asyncio
    async def test_initialize_has_tool_capability(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        response = await handle_request(request)
        assert "tools" in response["result"]["capabilities"]


class TestToolList:
    @pytest.mark.asyncio
    async def test_tools_list_returns_tools(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        tools = response["result"]["tools"]
        assert len(tools) == 8

    @pytest.mark.asyncio
    async def test_each_tool_has_schema(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        for tool in response["result"]["tools"]:
            assert "name" in tool
            assert "description" in tool
            assert "inputSchema" in tool

    @pytest.mark.asyncio
    async def test_tool_names_expected(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        names = {t["name"] for t in response["result"]["tools"]}
        assert "generate_forecast" in names
        assert "optimize_inventory" in names
        assert "measure_accuracy" in names


class TestToolCall:
    @pytest.mark.asyncio
    async def test_call_generate_forecast(self):
        request = {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {
                "name": "generate_forecast",
                "arguments": {"demand_history": [100] * 24, "horizon": 3, "method": "sma"},
            },
        }
        response = await handle_request(request)
        content = json.loads(response["result"]["content"][0]["text"])
        assert "forecast" in content
        assert len(content["forecast"]) == 3

    @pytest.mark.asyncio
    async def test_call_measure_accuracy(self):
        request = {
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {
                "name": "measure_accuracy",
                "arguments": {"actual": [100, 110, 105], "forecast": [102, 108, 107]},
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False

    @pytest.mark.asyncio
    async def test_call_optimize_inventory(self):
        request = {
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {
                "name": "optimize_inventory",
                "arguments": {"demand_history": [100, 110, 95, 105] * 6},
            },
        }
        response = await handle_request(request)
        content = json.loads(response["result"]["content"][0]["text"])
        assert "safety_stock" in content

    @pytest.mark.asyncio
    async def test_call_unknown_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "nonexistent", "arguments": {}},
        }
        response = await handle_request(request)
        assert response["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_call_tool_with_error(self):
        request = {
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "generate_forecast", "arguments": {"demand_history": []}},
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is True


class TestProtocol:
    @pytest.mark.asyncio
    async def test_ping(self):
        request = {"jsonrpc": "2.0", "id": 10, "method": "ping", "params": {}}
        response = await handle_request(request)
        assert response["id"] == 10

    @pytest.mark.asyncio
    async def test_notification_returns_none(self):
        request = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        response = await handle_request(request)
        assert response is None

    @pytest.mark.asyncio
    async def test_unknown_method_error(self):
        request = {"jsonrpc": "2.0", "id": 11, "method": "unknown/method", "params": {}}
        response = await handle_request(request)
        assert "error" in response

    @pytest.mark.asyncio
    async def test_response_has_jsonrpc_field(self):
        request = {"jsonrpc": "2.0", "id": 12, "method": "ping", "params": {}}
        response = await handle_request(request)
        assert response["jsonrpc"] == "2.0"

    @pytest.mark.asyncio
    async def test_response_preserves_id(self):
        request = {"jsonrpc": "2.0", "id": "abc-123", "method": "ping", "params": {}}
        response = await handle_request(request)
        assert response["id"] == "abc-123"
