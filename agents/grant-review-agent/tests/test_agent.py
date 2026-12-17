"""Tests for the agent service and tool registry (20+ tests)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.app.services.agent import GrantReviewAgent
from backend.app.tools.tool_registry import ToolRegistry


# ---------- Tool Registry ----------

class TestToolRegistry:
    def test_registry_has_all_tools(self):
        registry = ToolRegistry()
        specs = registry.get_tool_specs()
        expected = [
            "check_eligibility", "score_proposal", "analyze_budget",
            "check_compliance", "detect_conflicts", "assess_narrative",
            "rank_applications", "generate_summary",
        ]
        for name in expected:
            assert name in specs, f"Missing tool: {name}"

    def test_each_tool_has_description(self):
        registry = ToolRegistry()
        for name, spec in registry.get_tool_specs().items():
            assert "description" in spec, f"{name} missing description"
            assert len(spec["description"]) > 10

    def test_each_tool_has_parameters(self):
        registry = ToolRegistry()
        for name, spec in registry.get_tool_specs().items():
            assert "parameters" in spec, f"{name} missing parameters"
            assert spec["parameters"]["type"] == "object"

    def test_unknown_tool_raises(self):
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="Unknown tool"):
            import asyncio
            asyncio.get_event_loop().run_until_complete(
                registry.execute("nonexistent_tool", {})
            )

    @pytest.mark.asyncio
    async def test_execute_check_eligibility(self):
        registry = ToolRegistry()
        result = await registry.execute("check_eligibility", {
            "application_data": {
                "entity_type": "nonprofit_501c3",
                "sam_registered": True,
                "applicant_uei": "ABC123DEF456",
                "requested_amount": 200000,
                "certifications": {"lobbying": True, "debarment_suspension": True, "drug_free_workplace": True, "civil_rights": True},
            },
            "program_data": {
                "eligible_entity_types": ["nonprofit_501c3"],
                "min_award": 50000,
                "max_award": 500000,
            },
        })
        assert "overall_result" in result
        assert "checks" in result

    @pytest.mark.asyncio
    async def test_execute_score_proposal(self):
        registry = ToolRegistry()
        result = await registry.execute("score_proposal", {
            "application_id": "app-1",
            "reviewer_id": "rev-1",
            "scores": {
                "merit_significance": 4,
                "approach_methodology": 3,
                "organizational_capacity": 5,
                "budget_justification": 4,
                "evaluation_plan": 3,
            },
        })
        assert "composite_score" in result
        assert "recommendation" in result

    @pytest.mark.asyncio
    async def test_execute_analyze_budget(self):
        registry = ToolRegistry()
        result = await registry.execute("analyze_budget", {
            "application_id": "app-1",
            "budget_items": [
                {"category": "personnel", "description": "Staff", "federal_amount": 80000, "non_federal_amount": 0},
            ],
        })
        assert "total_budget" in result

    @pytest.mark.asyncio
    async def test_execute_detect_conflicts(self):
        registry = ToolRegistry()
        result = await registry.execute("detect_conflicts", {
            "reviewer_data": {"reviewer_id": "rev-1", "organization": "University", "financial_interests": [], "personal_relationships": [], "competing_organizations": [], "consulting_relationships": [], "publications": [], "prior_funding_from": []},
            "applicant_data": {"application_id": "app-1", "applicant_name": "Org", "key_personnel": []},
        })
        assert "has_conflict" in result

    @pytest.mark.asyncio
    async def test_execute_assess_narrative(self):
        registry = ToolRegistry()
        result = await registry.execute("assess_narrative", {
            "application_id": "app-1",
            "project_narrative": "An innovative evidence-based approach.",
        })
        assert "overall_narrative_score" in result

    @pytest.mark.asyncio
    async def test_execute_rank_applications(self):
        registry = ToolRegistry()
        result = await registry.execute("rank_applications", {
            "program_id": "prog-1",
            "total_funding": 500000,
            "applications": [
                {"application_id": "a1", "applicant_name": "Org A", "project_title": "P1", "composite_score": 85, "requested_amount": 200000},
                {"application_id": "a2", "applicant_name": "Org B", "project_title": "P2", "composite_score": 75, "requested_amount": 300000},
            ],
        })
        assert result["funded_count"] >= 1

    @pytest.mark.asyncio
    async def test_execute_generate_summary(self):
        registry = ToolRegistry()
        result = await registry.execute("generate_summary", {
            "program_id": "prog-1",
            "program_title": "Test Program",
            "applications_summary": [],
            "panel_statistics": {},
        })
        assert "report" in result


# ---------- Agent ----------

class TestAgent:
    def test_system_prompt_content(self):
        agent = GrantReviewAgent()
        assert "Grant Review" in agent.system_prompt
        assert "2 CFR" in agent.system_prompt

    def test_tool_config_built(self):
        agent = GrantReviewAgent()
        config = agent._build_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 8

    def test_max_iterations_set(self):
        assert GrantReviewAgent.MAX_ITERATIONS == 15

    def test_reset_clears_history(self):
        agent = GrantReviewAgent()
        agent.conversation_history.append({"role": "user", "content": [{"text": "test"}]})
        agent.reset()
        assert len(agent.conversation_history) == 0

    def test_session_context_stored(self):
        ctx = {"user_id": "u1", "role": "admin"}
        agent = GrantReviewAgent(session_context=ctx)
        assert agent.session_context["user_id"] == "u1"

    @pytest.mark.asyncio
    async def test_execute_tool_success(self):
        agent = GrantReviewAgent()
        result = await agent._execute_tool("check_eligibility", {
            "application_data": {"entity_type": "nonprofit_501c3", "sam_registered": True, "applicant_uei": "ABC123DEF456", "requested_amount": 100000, "certifications": {}},
            "program_data": {"eligible_entity_types": ["nonprofit_501c3"], "min_award": 0, "max_award": 1000000},
        })
        assert result["status"] == "success"

    @pytest.mark.asyncio
    async def test_execute_tool_error(self):
        agent = GrantReviewAgent()
        result = await agent._execute_tool("nonexistent", {})
        assert result["status"] == "error"

    @pytest.mark.asyncio
    async def test_run_adds_to_history(self):
        agent = GrantReviewAgent()
        with patch.object(agent, "_call_bedrock") as mock_bedrock:
            mock_bedrock.return_value = {
                "stopReason": "end_turn",
                "output": {"message": {"role": "assistant", "content": [{"text": "Hello"}]}},
                "usage": {},
            }
            result = await agent.run("Hello")
            assert result["response"] == "Hello"
            assert len(agent.conversation_history) == 2  # user + assistant
