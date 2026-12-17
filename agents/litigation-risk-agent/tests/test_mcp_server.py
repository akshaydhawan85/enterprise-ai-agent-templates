"""Tests for MCP server - 16 tests covering protocol handling and tool dispatch."""

import pytest
import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from server import handle_request, MCP_TOOLS, MCP_PROTOCOL_VERSION


class TestMCPInitialize:
    @pytest.mark.asyncio
    async def test_initialize_response(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        response = await handle_request(request)
        assert response["id"] == 1
        assert response["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
        assert "capabilities" in response["result"]

    @pytest.mark.asyncio
    async def test_initialize_has_server_info(self):
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        response = await handle_request(request)
        assert response["result"]["serverInfo"]["name"] == "litigation-risk-agent"


class TestMCPToolsList:
    @pytest.mark.asyncio
    async def test_lists_all_tools(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        tools = response["result"]["tools"]
        assert len(tools) == 6

    @pytest.mark.asyncio
    async def test_tool_names(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        names = {t["name"] for t in response["result"]["tools"]}
        expected = {
            "assess_litigation_risk", "estimate_litigation_damages",
            "calculate_settlement_range", "search_case_precedents",
            "estimate_litigation_reserves", "run_monte_carlo_simulation",
        }
        assert names == expected

    @pytest.mark.asyncio
    async def test_tools_have_schemas(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
        response = await handle_request(request)
        for tool in response["result"]["tools"]:
            assert "inputSchema" in tool
            assert tool["inputSchema"]["type"] == "object"


class TestMCPToolCalls:
    @pytest.mark.asyncio
    async def test_assess_risk_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {
                "name": "assess_litigation_risk",
                "arguments": {
                    "case_facts": "Employee discrimination case",
                    "claim_types": ["Title_VII"],
                    "case_type": "employment",
                },
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False
        content = json.loads(response["result"]["content"][0]["text"])
        assert "overall_score" in content

    @pytest.mark.asyncio
    async def test_estimate_damages_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {
                "name": "estimate_litigation_damages",
                "arguments": {"claimed_amount": 5_000_000, "claim_types": ["contract"]},
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False
        content = json.loads(response["result"]["content"][0]["text"])
        assert "total" in content

    @pytest.mark.asyncio
    async def test_settlement_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {
                "name": "calculate_settlement_range",
                "arguments": {
                    "expected_judgment": 2_000_000, "probability_of_liability": 0.6,
                    "defense_costs": 500_000,
                },
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False
        content = json.loads(response["result"]["content"][0]["text"])
        assert "defendant_batna" in content

    @pytest.mark.asyncio
    async def test_precedent_search_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {
                "name": "search_case_precedents",
                "arguments": {"case_type": "patent", "claim_types": ["patent_infringement"]},
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False

    @pytest.mark.asyncio
    async def test_reserve_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {
                "name": "estimate_litigation_reserves",
                "arguments": {
                    "case_title": "Smith v. Corp", "damages_low": 100_000,
                    "damages_mid": 500_000, "damages_high": 1_000_000,
                    "probability_of_loss": 0.8,
                },
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False

    @pytest.mark.asyncio
    async def test_monte_carlo_tool(self):
        request = {
            "jsonrpc": "2.0", "id": 8, "method": "tools/call",
            "params": {
                "name": "run_monte_carlo_simulation",
                "arguments": {
                    "liability_probability": 0.5, "damages_mean": 1_000_000,
                    "damages_std": 500_000, "num_simulations": 500,
                },
            },
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is False

    @pytest.mark.asyncio
    async def test_unknown_tool_returns_error(self):
        request = {
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {"name": "nonexistent_tool", "arguments": {}},
        }
        response = await handle_request(request)
        assert response["result"]["isError"] is True


class TestMCPErrors:
    @pytest.mark.asyncio
    async def test_unknown_method(self):
        request = {"jsonrpc": "2.0", "id": 10, "method": "unknown/method", "params": {}}
        response = await handle_request(request)
        assert "error" in response
        assert response["error"]["code"] == -32601

    @pytest.mark.asyncio
    async def test_notification_returns_none(self):
        request = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        response = await handle_request(request)
        assert response is None
