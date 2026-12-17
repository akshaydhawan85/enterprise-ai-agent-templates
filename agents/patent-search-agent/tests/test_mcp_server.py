"""Tests for MCP server (15+ tests)."""

import pytest
import json
import sys
import os
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))

from server import MCPServer, MCP_PROTOCOL_VERSION
from handlers import PatentSearchHandlers, RESOURCE_GUIDES


@pytest.fixture
def mcp_server():
    return MCPServer()


@pytest.fixture
def handlers():
    return PatentSearchHandlers()


class TestMCPProtocol:
    @pytest.mark.asyncio
    async def test_initialize(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {},
        })
        assert result["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
        assert "tools" in result["result"]["capabilities"]

    @pytest.mark.asyncio
    async def test_list_tools(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
        })
        tools = result["result"]["tools"]
        assert len(tools) >= 5
        tool_names = [t["name"] for t in tools]
        assert "search_prior_art" in tool_names
        assert "parse_patent_claims" in tool_names
        assert "analyze_patentability" in tool_names
        assert "analyze_fto" in tool_names
        assert "build_landscape" in tool_names

    @pytest.mark.asyncio
    async def test_list_resources(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 3, "method": "resources/list", "params": {},
        })
        resources = result["result"]["resources"]
        assert len(resources) >= 4
        uris = [r["uri"] for r in resources]
        assert "patent://guide/101" in uris
        assert "patent://guide/102" in uris
        assert "patent://guide/103" in uris
        assert "patent://guide/fto" in uris

    @pytest.mark.asyncio
    async def test_read_resource_101(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 4, "method": "resources/read",
            "params": {"uri": "patent://guide/101"},
        })
        text = result["result"]["contents"][0]["text"]
        assert "Alice" in text or "Mayo" in text
        assert "judicial exception" in text.lower()

    @pytest.mark.asyncio
    async def test_read_resource_unknown(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 5, "method": "resources/read",
            "params": {"uri": "patent://guide/unknown"},
        })
        text = result["result"]["contents"][0]["text"]
        assert "not found" in text.lower()

    @pytest.mark.asyncio
    async def test_unknown_method(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 6, "method": "unknown/method", "params": {},
        })
        assert "error" in result
        assert result["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_ping(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 7, "method": "ping", "params": {},
        })
        assert result["result"]["status"] == "ok"

    @pytest.mark.asyncio
    async def test_notification_no_response(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "method": "notifications/initialized", "params": {},
        })
        assert result == {}


class TestMCPToolCalls:
    @pytest.mark.asyncio
    async def test_call_parse_claims(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {
                "name": "parse_patent_claims",
                "arguments": {"claims_text": "1. A method comprising: encrypting data; transmitting data."},
            },
        })
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        assert data["status"] == "success"
        assert data["total_claims"] >= 1

    @pytest.mark.asyncio
    async def test_call_unknown_tool(self, mcp_server):
        result = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 11, "method": "tools/call",
            "params": {"name": "nonexistent_tool", "arguments": {}},
        })
        content = result["result"]["content"][0]["text"]
        data = json.loads(content)
        assert data["status"] == "error"


class TestResourceGuides:
    def test_101_guide_content(self):
        guide = RESOURCE_GUIDES["patent://guide/101"]
        assert "Step 1" in guide
        assert "Step 2A" in guide
        assert "Step 2B" in guide

    def test_102_guide_content(self):
        guide = RESOURCE_GUIDES["patent://guide/102"]
        assert "anticipation" in guide.lower()
        assert "element" in guide.lower()

    def test_103_guide_content(self):
        guide = RESOURCE_GUIDES["patent://guide/103"]
        assert "Graham" in guide
        assert "KSR" in guide

    def test_fto_guide_content(self):
        guide = RESOURCE_GUIDES["patent://guide/fto"]
        assert "Claim Chart" in guide
        assert "Doctrine of Equivalents" in guide

    def test_handler_resource_lookup(self, handlers):
        content = handlers.get_resource_content("patent://guide/101")
        assert len(content) > 100
