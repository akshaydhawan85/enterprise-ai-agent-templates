"""Tests for MCP server (15+ tests)."""

import pytest
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
from server import MCPServer
from handlers import ESGToolHandlers


@pytest.fixture
def mcp_server():
    return MCPServer()


@pytest.fixture
def handlers():
    return ESGToolHandlers()


class TestMCPProtocol:
    @pytest.mark.asyncio
    async def test_initialize(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {},
        })
        assert response["id"] == 1
        assert response["result"]["protocolVersion"] == "2024-11-05"
        assert "tools" in response["result"]["capabilities"]

    @pytest.mark.asyncio
    async def test_tools_list(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
        })
        tools = response["result"]["tools"]
        assert len(tools) == 8
        names = {t["name"] for t in tools}
        assert "calculate_emissions" in names
        assert "score_esg" in names

    @pytest.mark.asyncio
    async def test_notification_no_response(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "method": "notifications/initialized", "params": {},
        })
        assert response is None

    @pytest.mark.asyncio
    async def test_unknown_method(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 3, "method": "unknown/method", "params": {},
        })
        assert "error" in response


class TestMCPToolCalls:
    @pytest.mark.asyncio
    async def test_calculate_emissions_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {
                "name": "calculate_emissions",
                "arguments": {
                    "scope": "scope_1",
                    "activities": [{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 1000}],
                },
            },
        })
        content = response["result"]["content"]
        assert len(content) > 0
        data = json.loads(content[0]["text"])
        assert data["total_co2e_tonnes"] > 0

    @pytest.mark.asyncio
    async def test_assess_materiality_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {
                "name": "assess_materiality",
                "arguments": {
                    "topics": [
                        {"topic_name": "Climate", "category": "environmental", "impact_score": 8, "financial_score": 7},
                    ],
                },
            },
        })
        data = json.loads(response["result"]["content"][0]["text"])
        assert data["total_topics"] == 1

    @pytest.mark.asyncio
    async def test_map_frameworks_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {
                "name": "map_frameworks",
                "arguments": {"metrics": ["scope_1_emissions"], "framework": "gri"},
            },
        })
        data = json.loads(response["result"]["content"][0]["text"])
        assert data["framework"] == "gri"

    @pytest.mark.asyncio
    async def test_identify_gaps_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {
                "name": "identify_gaps",
                "arguments": {"framework": "tcfd", "available_metrics": ["scope_1_emissions"]},
            },
        })
        data = json.loads(response["result"]["content"][0]["text"])
        assert "coverage_pct" in data

    @pytest.mark.asyncio
    async def test_track_targets_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 8, "method": "tools/call",
            "params": {
                "name": "track_targets",
                "arguments": {
                    "targets": [{
                        "target_name": "Test", "base_year": 2020, "base_value": 10000,
                        "target_year": 2030, "target_value": 5000, "current_value": 7000,
                    }],
                },
            },
        })
        data = json.loads(response["result"]["content"][0]["text"])
        assert data["total"] == 1

    @pytest.mark.asyncio
    async def test_score_esg_call(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {
                "name": "score_esg",
                "arguments": {
                    "environmental": {"emissions_intensity": 20},
                    "social": {"employee_turnover_pct": 12},
                    "governance": {"board_independence_pct": 85},
                },
            },
        })
        data = json.loads(response["result"]["content"][0]["text"])
        assert "overall_score" in data

    @pytest.mark.asyncio
    async def test_error_handling(self, mcp_server):
        response = await mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {
                "name": "calculate_emissions",
                "arguments": {"scope": "scope_1", "activities": [{"type": "invalid"}]},
            },
        })
        assert response["result"].get("isError") is True


class TestHandlers:
    @pytest.mark.asyncio
    async def test_unknown_tool_raises(self, handlers):
        with pytest.raises(ValueError, match="Unknown tool"):
            await handlers.handle_tool_call("nonexistent", {})

    @pytest.mark.asyncio
    async def test_benchmark_handler(self, handlers):
        result = await handlers._handle_benchmark_peers({
            "organization_metrics": {"emissions_intensity_per_revenue_m": 15},
            "industry": "technology",
        })
        assert "overall_percentile" in result

    @pytest.mark.asyncio
    async def test_narrative_handler(self, handlers):
        result = await handlers._handle_generate_narrative({
            "framework": "gri",
            "disclosure_id": "GRI 305-1",
            "disclosure_name": "Scope 1 emissions",
            "data": {"emissions": 10000},
        })
        assert "narrative" in result
