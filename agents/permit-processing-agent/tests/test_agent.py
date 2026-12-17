"""Tests for the Bedrock Converse agent loop (20+ tests)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import PermitAgent, SYSTEM_PROMPT
from app.tools.tool_registry import ToolRegistry


class TestToolRegistry:
    def test_registry_has_all_tools(self):
        registry = ToolRegistry()
        definitions = registry.get_all_definitions()
        assert "check_completeness" in definitions
        assert "check_zoning" in definitions
        assert "review_building_code" in definitions
        assert "calculate_fees" in definitions
        assert "route_review" in definitions
        assert "schedule_inspection" in definitions
        assert "estimate_timeline" in definitions
        assert "check_environmental" in definitions

    def test_registry_tool_count(self):
        registry = ToolRegistry()
        assert len(registry.get_all_definitions()) == 8

    def test_get_single_definition(self):
        registry = ToolRegistry()
        defn = registry.get_definition("check_completeness")
        assert defn is not None
        assert "description" in defn
        assert "input_schema" in defn

    def test_unknown_tool_returns_none(self):
        registry = ToolRegistry()
        assert registry.get_definition("nonexistent") is None

    @pytest.mark.asyncio
    async def test_execute_unknown_tool_raises(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            await registry.execute("nonexistent", {})

    @pytest.mark.asyncio
    async def test_execute_check_completeness(self):
        registry = ToolRegistry()
        result = await registry.execute("check_completeness", {"permit_type": "electrical"})
        assert "is_complete" in result
        assert "missing_documents" in result

    @pytest.mark.asyncio
    async def test_execute_check_zoning(self):
        registry = ToolRegistry()
        result = await registry.execute("check_zoning", {
            "zoning_district": "R-1",
            "proposed_use": "single_family",
        })
        assert "is_compliant" in result

    @pytest.mark.asyncio
    async def test_execute_calculate_fees(self):
        registry = ToolRegistry()
        result = await registry.execute("calculate_fees", {
            "permit_type": "building",
            "project_valuation": 100000,
        })
        assert "total_fees" in result
        assert result["total_fees"] > 0

    @pytest.mark.asyncio
    async def test_execute_route_review(self):
        registry = ToolRegistry()
        result = await registry.execute("route_review", {
            "permit_type": "building",
        })
        assert "disciplines" in result
        assert len(result["disciplines"]) > 0

    @pytest.mark.asyncio
    async def test_execute_schedule_inspection(self):
        registry = ToolRegistry()
        result = await registry.execute("schedule_inspection", {
            "permit_type": "building",
        })
        assert "scheduled" in result
        assert "required_inspections" in result

    @pytest.mark.asyncio
    async def test_execute_estimate_timeline(self):
        registry = ToolRegistry()
        result = await registry.execute("estimate_timeline", {
            "permit_type": "building",
        })
        assert "total_business_days" in result
        assert result["total_business_days"] > 0

    @pytest.mark.asyncio
    async def test_execute_check_environmental(self):
        registry = ToolRegistry()
        result = await registry.execute("check_environmental", {})
        assert "category" in result

    def test_register_custom_tool(self):
        registry = ToolRegistry()

        async def custom_handler(**kwargs):
            return {"result": "custom"}

        registry.register("custom_tool", "A custom tool", {"type": "object"}, custom_handler)
        assert registry.get_definition("custom_tool") is not None


class TestPermitAgent:
    def test_agent_creation(self):
        agent = PermitAgent()
        assert agent.tool_registry is not None
        assert agent.settings is not None

    def test_build_tool_config(self):
        agent = PermitAgent()
        config = agent._build_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 8

    def test_tool_config_structure(self):
        agent = PermitAgent()
        config = agent._build_tool_config()
        for tool in config["tools"]:
            assert "toolSpec" in tool
            spec = tool["toolSpec"]
            assert "name" in spec
            assert "description" in spec
            assert "inputSchema" in spec

    def test_system_prompt_content(self):
        assert "permit" in SYSTEM_PROMPT.lower()
        assert "zoning" in SYSTEM_PROMPT.lower()
        assert "building code" in SYSTEM_PROMPT.lower()
        assert "inspection" in SYSTEM_PROMPT.lower()

    @pytest.mark.asyncio
    async def test_process_message_bedrock_error(self):
        agent = PermitAgent()
        agent._client = MagicMock()
        agent._client.converse = MagicMock(side_effect=Exception("Connection refused"))

        result = await agent.process_message("Test message")
        assert "Error" in result["response"]

    @pytest.mark.asyncio
    async def test_process_message_end_turn(self):
        agent = PermitAgent()
        agent._client = MagicMock()
        agent._client.converse = MagicMock(return_value={
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": "Here is my analysis."}],
                }
            },
            "stopReason": "end_turn",
        })

        result = await agent.process_message("Analyze this permit")
        assert result["response"] == "Here is my analysis."
        assert len(result["tool_calls"]) == 0

    @pytest.mark.asyncio
    async def test_process_message_with_context(self):
        agent = PermitAgent()
        agent._client = MagicMock()
        agent._client.converse = MagicMock(return_value={
            "output": {"message": {"role": "assistant", "content": [{"text": "OK"}]}},
            "stopReason": "end_turn",
        })

        result = await agent.process_message("Test", context={"app_id": "123"})
        assert result["response"] == "OK"
