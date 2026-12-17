"""Tests for the Bedrock Converse agent loop and tool dispatch."""

import pytest
import pytest_asyncio
from unittest.mock import patch, MagicMock, AsyncMock
import uuid
from app.services.agent import (
    dispatch_tool,
    build_pv_prompt,
    build_pv_system_prompt,
    run_single_tool,
    _extract_text_from_message,
)


class TestBuildPrompt:
    def test_prompt_contains_narrative(self):
        prompt = build_pv_prompt("Patient had headache", [{"drug_name": "aspirin"}])
        assert "Patient had headache" in prompt

    def test_prompt_contains_drug(self):
        prompt = build_pv_prompt("narrative", [{"drug_name": "sertraline", "dose": "50mg"}])
        assert "sertraline" in prompt

    def test_prompt_with_reporter(self):
        prompt = build_pv_prompt("narrative", [], {"reporter_qualification": "physician", "reporter_country": "US"})
        assert "physician" in prompt

    def test_system_prompt_content(self):
        prompt = build_pv_system_prompt()
        assert "Pharmacovigilance" in prompt
        assert "MedDRA" in prompt
        assert "causality" in prompt.lower()

    def test_prompt_with_multiple_drugs(self):
        drugs = [
            {"drug_name": "drug1", "dose": "10mg"},
            {"drug_name": "drug2", "dose": "20mg"},
        ]
        prompt = build_pv_prompt("narrative", drugs)
        assert "drug1" in prompt
        assert "drug2" in prompt


class TestDispatchTool:
    @pytest.mark.asyncio
    async def test_dispatch_extract_ae(self):
        tool_use = {
            "name": "extract_adverse_events",
            "input": {"narrative": "Patient developed hyponatremia and nausea", "drug_names": ["sertraline"]},
        }
        result = await dispatch_tool(tool_use)
        assert "events" in result
        assert result["event_count"] >= 0

    @pytest.mark.asyncio
    async def test_dispatch_assess_causality(self):
        tool_use = {
            "name": "assess_causality",
            "input": {
                "drug_name": "sertraline",
                "event_pt": "Hyponatraemia",
                "temporal_relationship": True,
                "dechallenge_positive": True,
                "known_pharmacology": True,
            },
        }
        result = await dispatch_tool(tool_use)
        assert "who_umc_category" in result
        assert "naranjo_score" in result

    @pytest.mark.asyncio
    async def test_dispatch_detect_signals(self):
        tool_use = {
            "name": "detect_signals",
            "input": {
                "drug_name": "sertraline",
                "event_pt": "Hyponatraemia",
                "drug_event_count": 50,
                "drug_total": 500,
                "event_total": 300,
                "total_reports": 10000,
            },
        }
        result = await dispatch_tool(tool_use)
        assert "is_signal" in result

    @pytest.mark.asyncio
    async def test_dispatch_generate_icsr(self):
        tool_use = {
            "name": "generate_icsr",
            "input": {
                "case_data": {
                    "case_number": "PV-TEST",
                    "patient": {"age": 50},
                    "drugs": [{"drug_name": "test"}],
                    "events": [{"description": "test event"}],
                },
                "format": "e2b_r3",
            },
        }
        result = await dispatch_tool(tool_use)
        assert "xml_content" in result or "error" in result

    @pytest.mark.asyncio
    async def test_dispatch_search_literature(self):
        tool_use = {
            "name": "search_literature",
            "input": {"drug_name": "sertraline", "event_term": "hyponatremia"},
        }
        result = await dispatch_tool(tool_use)
        assert "results" in result or "evidence_summary" in result

    @pytest.mark.asyncio
    async def test_dispatch_check_labeling(self):
        tool_use = {
            "name": "check_labeling",
            "input": {"drug_name": "sertraline", "event_pt": "Hyponatraemia"},
        }
        result = await dispatch_tool(tool_use)
        assert "is_labeled" in result

    @pytest.mark.asyncio
    async def test_dispatch_calculate_expectedness(self):
        tool_use = {
            "name": "calculate_expectedness",
            "input": {"drug_name": "sertraline", "event_pt": "Hyponatraemia", "is_serious": True},
        }
        result = await dispatch_tool(tool_use)
        assert "is_expected" in result

    @pytest.mark.asyncio
    async def test_dispatch_triage_case(self):
        tool_use = {
            "name": "triage_case",
            "input": {
                "narrative": "Patient was hospitalized for rhabdomyolysis",
                "events": [{"meddra_pt": "Rhabdomyolysis", "is_serious": True}],
            },
        }
        result = await dispatch_tool(tool_use)
        assert "priority" in result

    @pytest.mark.asyncio
    async def test_dispatch_unknown_tool(self):
        tool_use = {"name": "nonexistent_tool", "input": {}}
        result = await dispatch_tool(tool_use)
        assert "error" in result

    @pytest.mark.asyncio
    async def test_dispatch_tool_with_error(self):
        tool_use = {"name": "extract_adverse_events", "input": {}}
        result = await dispatch_tool(tool_use)
        # Should handle gracefully
        assert "events" in result or "error" in result


class TestRunSingleTool:
    @pytest.mark.asyncio
    async def test_run_extract_ae(self):
        result = await run_single_tool("extract_adverse_events", {"narrative": "headache"})
        assert "events" in result

    @pytest.mark.asyncio
    async def test_run_unknown_tool(self):
        result = await run_single_tool("unknown", {})
        assert "error" in result


class TestExtractText:
    def test_extract_text(self):
        message = {"content": [{"text": "Hello"}, {"text": " World"}]}
        assert _extract_text_from_message(message) == "Hello\n World"

    def test_extract_text_empty(self):
        message = {"content": []}
        assert _extract_text_from_message(message) == ""

    def test_extract_text_with_tool_use(self):
        message = {"content": [{"text": "Analysis"}, {"toolUse": {"name": "test"}}]}
        assert "Analysis" in _extract_text_from_message(message)


class TestAgentLoop:
    @pytest.mark.asyncio
    async def test_agent_loop_with_mock(self, mock_bedrock_client, ssri_hyponatremia_case):
        """Test the agent loop with a mocked Bedrock client."""
        with patch("app.services.agent._get_bedrock_client", return_value=mock_bedrock_client):
            from app.services.agent import run_pharmacovigilance_agent
            result = await run_pharmacovigilance_agent(
                case_narrative=ssri_hyponatremia_case["narrative"],
                drugs=ssri_hyponatremia_case["drugs"],
                max_turns=5,
            )
            assert "tool_results" in result or "error" in result
            assert result.get("processing_time_ms", 0) >= 0

    @pytest.mark.asyncio
    async def test_agent_max_turns(self, mock_bedrock_client):
        """Test that agent respects max_turns limit."""
        # Create a mock that always returns tool_use
        always_tool_mock = MagicMock()
        always_tool_mock.converse = lambda **kwargs: {
            "stopReason": "tool_use",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{
                        "toolUse": {
                            "toolUseId": f"t-{uuid.uuid4().hex[:8]}",
                            "name": "extract_adverse_events",
                            "input": {"narrative": "test"},
                        }
                    }],
                }
            },
        }

        with patch("app.services.agent._get_bedrock_client", return_value=always_tool_mock):
            from app.services.agent import run_pharmacovigilance_agent
            result = await run_pharmacovigilance_agent("test", [], max_turns=3)
            assert result["turns_completed"] <= 3
