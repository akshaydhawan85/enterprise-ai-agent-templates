"""Tests for agent.py - 20 tests covering prompt building, parsing, tool dispatch."""

import pytest
import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.agent import build_risk_prompt, parse_final_response, SYSTEM_PROMPT
from app.tools.tool_registry import get_tool_definitions, dispatch_tool, TOOL_DISPATCH


class TestBuildPrompt:
    def test_includes_case_facts(self):
        prompt = build_risk_prompt("Employee was harassed", ["Title_VII"])
        assert "Employee was harassed" in prompt

    def test_includes_claim_types(self):
        prompt = build_risk_prompt("Facts here", ["Title_VII", "ADEA"])
        assert "Title_VII" in prompt
        assert "ADEA" in prompt

    def test_includes_jurisdiction_when_provided(self):
        prompt = build_risk_prompt("Facts", ["claim"], jurisdiction="New York")
        assert "New York" in prompt

    def test_no_jurisdiction_when_none(self):
        prompt = build_risk_prompt("Facts", ["claim"])
        assert "Jurisdiction" not in prompt or "None" not in prompt

    def test_includes_question_when_provided(self):
        prompt = build_risk_prompt("Facts", ["claim"], question="What is the settlement range?")
        assert "settlement range" in prompt

    def test_includes_tool_usage_instructions(self):
        prompt = build_risk_prompt("Facts", ["claim"])
        assert "tools" in prompt.lower() or "assess" in prompt.lower()


class TestParseResponse:
    def test_extracts_text(self):
        response = {
            "output": {"message": {"content": [{"text": "This is the analysis."}]}},
            "stopReason": "end_turn",
        }
        result = parse_final_response(response)
        assert result["summary"] == "This is the analysis."

    def test_multiple_text_blocks(self):
        response = {
            "output": {"message": {"content": [{"text": "Part 1."}, {"text": "Part 2."}]}},
            "stopReason": "end_turn",
        }
        result = parse_final_response(response)
        assert "Part 1." in result["summary"]
        assert "Part 2." in result["summary"]

    def test_includes_stop_reason(self):
        response = {"output": {"message": {"content": [{"text": "Done"}]}}, "stopReason": "end_turn"}
        result = parse_final_response(response)
        assert result["stop_reason"] == "end_turn"

    def test_empty_content(self):
        response = {"output": {"message": {"content": []}}, "stopReason": "end_turn"}
        result = parse_final_response(response)
        assert result["summary"] == ""


class TestToolDefinitions:
    def test_returns_list(self):
        tools = get_tool_definitions()
        assert isinstance(tools, list)

    def test_has_eight_tools(self):
        tools = get_tool_definitions()
        assert len(tools) == 8

    def test_each_tool_has_spec(self):
        tools = get_tool_definitions()
        for tool in tools:
            assert "toolSpec" in tool
            spec = tool["toolSpec"]
            assert "name" in spec
            assert "description" in spec
            assert "inputSchema" in spec

    def test_tool_names_match_dispatch(self):
        tools = get_tool_definitions()
        tool_names = {t["toolSpec"]["name"] for t in tools}
        dispatch_names = set(TOOL_DISPATCH.keys())
        assert tool_names == dispatch_names

    def test_required_fields_in_schema(self):
        tools = get_tool_definitions()
        for tool in tools:
            schema = tool["toolSpec"]["inputSchema"]["json"]
            assert "type" in schema
            assert schema["type"] == "object"


class TestToolDispatch:
    @pytest.mark.asyncio
    async def test_assess_liability(self):
        result = await dispatch_tool("assess_liability", {
            "case_facts": "Employee harassment case", "claim_types": ["Title_VII"], "case_type": "employment",
        })
        assert "overall_score" in result
        assert "risk_level" in result

    @pytest.mark.asyncio
    async def test_estimate_damages(self):
        result = await dispatch_tool("estimate_damages", {
            "claimed_amount": 1_000_000, "claim_types": ["contract"],
        })
        assert "total" in result
        assert "expected_value" in result

    @pytest.mark.asyncio
    async def test_search_precedents(self):
        result = await dispatch_tool("search_precedents", {
            "case_type": "employment", "claim_types": ["Title_VII"],
        })
        assert "precedents" in result
        assert "outcome_statistics" in result

    @pytest.mark.asyncio
    async def test_calculate_settlement(self):
        result = await dispatch_tool("calculate_settlement", {
            "expected_judgment": 1_000_000, "probability_of_liability": 0.6, "defense_costs": 500_000,
        })
        assert "defendant_batna" in result
        assert "zopa" in result

    @pytest.mark.asyncio
    async def test_unknown_tool_raises(self):
        with pytest.raises(ValueError, match="Unknown tool"):
            await dispatch_tool("nonexistent_tool", {})

    @pytest.mark.asyncio
    async def test_model_scenarios(self):
        result = await dispatch_tool("model_scenarios", {
            "liability_probability": 0.5, "damages_mean": 1_000_000, "damages_std": 500_000,
            "num_simulations": 500, "seed": 42,
        })
        assert "expected_value" in result
        assert "tornado_factors" in result


class TestSystemPrompt:
    def test_system_prompt_exists(self):
        assert len(SYSTEM_PROMPT) > 100

    def test_mentions_tools(self):
        assert "assess_liability" in SYSTEM_PROMPT
        assert "estimate_damages" in SYSTEM_PROMPT
