"""Tests for the MCP server and handlers (15+ tests)."""

from __future__ import annotations

import json

import pytest
import pytest_asyncio

from mcp_server.handlers import GrantReviewHandlers
from mcp_server.server import MCPServer


@pytest.fixture
def handlers():
    return GrantReviewHandlers()


@pytest.fixture
def server():
    return MCPServer()


# ---------- Handler Tool Listing ----------

class TestHandlerToolList:
    def test_lists_all_tools(self, handlers):
        tools = handlers.list_tools()
        assert len(tools) == 8

    def test_each_tool_has_name(self, handlers):
        for tool in handlers.list_tools():
            assert "name" in tool
            assert len(tool["name"]) > 0

    def test_each_tool_has_schema(self, handlers):
        for tool in handlers.list_tools():
            assert "inputSchema" in tool
            assert tool["inputSchema"]["type"] == "object"

    def test_tool_names_match_registry(self, handlers):
        names = {t["name"] for t in handlers.list_tools()}
        expected = {
            "check_eligibility", "score_proposal", "analyze_budget",
            "check_compliance", "detect_conflicts", "assess_narrative",
            "rank_applications", "generate_summary",
        }
        assert names == expected


# ---------- Handler Tool Calls ----------

class TestHandlerToolCalls:
    @pytest.mark.asyncio
    async def test_check_eligibility(self, handlers):
        result = await handlers.call_tool("check_eligibility", {
            "application_data": {"entity_type": "nonprofit_501c3", "sam_registered": True, "applicant_uei": "ABCDEFGHIJKL", "requested_amount": 100000, "certifications": {}},
            "program_data": {"eligible_entity_types": ["nonprofit_501c3"], "min_award": 0, "max_award": 500000},
        })
        assert "overall_result" in result

    @pytest.mark.asyncio
    async def test_score_proposal(self, handlers):
        result = await handlers.call_tool("score_proposal", {
            "application_id": "a1",
            "reviewer_id": "r1",
            "scores": {"merit_significance": 4, "approach_methodology": 3, "organizational_capacity": 5, "budget_justification": 4, "evaluation_plan": 3},
        })
        assert "composite_score" in result
        assert result["composite_score"] > 0

    @pytest.mark.asyncio
    async def test_analyze_budget(self, handlers):
        result = await handlers.call_tool("analyze_budget", {
            "application_id": "a1",
            "budget_items": [{"category": "personnel", "description": "Staff", "federal_amount": 80000, "non_federal_amount": 0}],
        })
        assert "total_budget" in result

    @pytest.mark.asyncio
    async def test_check_compliance(self, handlers):
        result = await handlers.call_tool("check_compliance", {
            "application_id": "a1",
            "application_data": {"organizational_data": {"has_financial_system": True, "has_internal_controls": True}, "audit_data": {"total_federal_expenditures": 100000}, "reporting_capability": {"can_submit_sf425": True, "can_submit_performance": True}},
        })
        assert "overall_status" in result

    @pytest.mark.asyncio
    async def test_detect_conflicts(self, handlers):
        result = await handlers.call_tool("detect_conflicts", {
            "reviewer_data": {"reviewer_id": "r1", "organization": "Uni", "financial_interests": [], "personal_relationships": [], "competing_organizations": [], "consulting_relationships": [], "publications": [], "prior_funding_from": []},
            "applicant_data": {"application_id": "a1", "applicant_name": "Org", "key_personnel": []},
        })
        assert "has_conflict" in result

    @pytest.mark.asyncio
    async def test_assess_narrative(self, handlers):
        result = await handlers.call_tool("assess_narrative", {
            "application_id": "a1",
            "project_narrative": "An innovative program with evidence-based design.",
        })
        assert "overall_narrative_score" in result

    @pytest.mark.asyncio
    async def test_rank_applications(self, handlers):
        result = await handlers.call_tool("rank_applications", {
            "program_id": "p1",
            "total_funding": 500000,
            "applications": [
                {"application_id": "a1", "composite_score": 90, "requested_amount": 200000},
                {"application_id": "a2", "composite_score": 70, "requested_amount": 300000},
            ],
        })
        assert result["funded_count"] >= 1

    @pytest.mark.asyncio
    async def test_generate_summary(self, handlers):
        result = await handlers.call_tool("generate_summary", {
            "program_id": "p1",
            "program_title": "Test Program",
            "applications_summary": [{"applicant_name": "Org A", "composite_score": 85, "rank": 1, "requested_amount": 100000, "recommendation": "fund"}],
            "panel_statistics": {"reviewer_count": 3},
        })
        assert "report" in result
        assert "Org A" in result["report"]

    @pytest.mark.asyncio
    async def test_unknown_tool_raises(self, handlers):
        with pytest.raises(ValueError, match="Unknown tool"):
            await handlers.call_tool("nonexistent", {})


# ---------- MCP Server Protocol ----------

class TestMCPServer:
    @pytest.mark.asyncio
    async def test_initialize(self, server):
        response = await server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert response["result"]["protocolVersion"] == "2024-11-05"

    @pytest.mark.asyncio
    async def test_tools_list(self, server):
        response = await server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        assert len(response["result"]["tools"]) == 8

    @pytest.mark.asyncio
    async def test_unknown_method(self, server):
        response = await server.handle_request({"jsonrpc": "2.0", "id": 3, "method": "foo/bar", "params": {}})
        assert "error" in response

    @pytest.mark.asyncio
    async def test_tool_call(self, server):
        response = await server.handle_request({
            "jsonrpc": "2.0", "id": 4,
            "method": "tools/call",
            "params": {
                "name": "rank_applications",
                "arguments": {
                    "program_id": "p1",
                    "total_funding": 100000,
                    "applications": [{"application_id": "a1", "composite_score": 80, "requested_amount": 50000}],
                },
            },
        })
        assert response["result"]["isError"] is False
