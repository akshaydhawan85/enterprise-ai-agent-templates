"""Tests for MCP server: JSON-RPC 2.0 protocol, tool dispatch."""

import pytest
import pytest_asyncio
import json
from mcp_server.server import MCPServer


@pytest.fixture
def mcp():
    return MCPServer()


class TestMCPProtocol:
    @pytest.mark.asyncio
    async def test_initialize(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "clientInfo": {"name": "test-client", "version": "1.0"},
            },
        })
        assert response["id"] == 1
        assert "result" in response
        assert response["result"]["protocolVersion"] == "2025-03-26"

    @pytest.mark.asyncio
    async def test_initialized_notification(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 2, "method": "initialized", "params": {},
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_tools_list(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {},
        })
        assert "result" in response
        tools = response["result"]["tools"]
        assert len(tools) == 8
        tool_names = {t["name"] for t in tools}
        assert "extract_adverse_events" in tool_names
        assert "assess_causality" in tool_names
        assert "detect_signals" in tool_names

    @pytest.mark.asyncio
    async def test_ping(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 4, "method": "ping", "params": {},
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_unknown_method(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 5, "method": "unknown_method", "params": {},
        })
        assert "error" in response
        assert response["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_invalid_jsonrpc_version(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "1.0", "id": 6, "method": "ping", "params": {},
        })
        assert "error" in response
        assert response["error"]["code"] == -32600


class TestMCPToolCalls:
    @pytest.mark.asyncio
    async def test_call_extract_ae(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 10,
            "method": "tools/call",
            "params": {
                "name": "extract_adverse_events",
                "arguments": {"narrative": "Patient developed hyponatremia", "drug_names": ["sertraline"]},
            },
        })
        assert "result" in response
        content = response["result"]["content"]
        assert len(content) > 0
        data = json.loads(content[0]["text"])
        assert "events" in data

    @pytest.mark.asyncio
    async def test_call_assess_causality(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 11,
            "method": "tools/call",
            "params": {
                "name": "assess_causality",
                "arguments": {
                    "drug_name": "sertraline", "event_pt": "Hyponatraemia",
                    "temporal_relationship": True,
                },
            },
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_call_detect_signals(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 12,
            "method": "tools/call",
            "params": {
                "name": "detect_signals",
                "arguments": {
                    "drug_name": "test", "event_pt": "test",
                    "drug_event_count": 50, "drug_total": 500,
                    "event_total": 300, "total_reports": 10000,
                },
            },
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_call_check_labeling(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 13,
            "method": "tools/call",
            "params": {
                "name": "check_labeling",
                "arguments": {"drug_name": "sertraline", "event_pt": "Hyponatraemia"},
            },
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_call_calculate_expectedness(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 14,
            "method": "tools/call",
            "params": {
                "name": "calculate_expectedness",
                "arguments": {"drug_name": "sertraline", "event_pt": "Hyponatraemia"},
            },
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_call_triage_case(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 15,
            "method": "tools/call",
            "params": {
                "name": "triage_case",
                "arguments": {
                    "narrative": "Patient hospitalized",
                    "events": [{"description": "hospitalized"}],
                },
            },
        })
        assert "result" in response

    @pytest.mark.asyncio
    async def test_call_search_literature(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 16,
            "method": "tools/call",
            "params": {
                "name": "search_literature",
                "arguments": {"drug_name": "sertraline", "event_term": "hyponatremia"},
            },
        })
        assert "result" in response


class TestMCPServerInfo:
    @pytest.mark.asyncio
    async def test_server_info(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 20,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })
        server_info = response["result"]["serverInfo"]
        assert server_info["name"] == "pharmacovigilance-mcp-server"
        assert "version" in server_info

    @pytest.mark.asyncio
    async def test_capabilities(self, mcp):
        response = await mcp.handle_request({
            "jsonrpc": "2.0", "id": 21,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })
        capabilities = response["result"]["capabilities"]
        assert "tools" in capabilities
