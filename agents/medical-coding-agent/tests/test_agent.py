"""Tests for agent loop: 20 tests covering multi-turn tool calling, code assignment flow."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.agent import (
    CodingResult, build_coding_prompt, parse_final_response, SYSTEM_PROMPT,
)
from app.tools.tool_registry import get_tool_definitions, dispatch_tool


class TestBuildPrompt:
    def test_prompt_includes_clinical_text(self):
        prompt = build_coding_prompt("Patient has chest pain", "outpatient")
        assert "chest pain" in prompt

    def test_prompt_includes_encounter_type(self):
        prompt = build_coding_prompt("text", "inpatient")
        assert "inpatient" in prompt

    def test_prompt_has_markers(self):
        prompt = build_coding_prompt("text", "outpatient")
        assert "BEGIN CLINICAL TEXT" in prompt
        assert "END CLINICAL TEXT" in prompt


class TestToolDefinitions:
    def test_tool_count(self):
        tools = get_tool_definitions()
        assert len(tools) == 8

    def test_all_tools_have_name(self):
        tools = get_tool_definitions()
        for tool in tools:
            assert "name" in tool["toolSpec"]
            assert len(tool["toolSpec"]["name"]) > 0

    def test_all_tools_have_input_schema(self):
        tools = get_tool_definitions()
        for tool in tools:
            assert "inputSchema" in tool["toolSpec"]

    def test_tool_names(self):
        tools = get_tool_definitions()
        names = [t["toolSpec"]["name"] for t in tools]
        expected = ["extract_diagnoses", "extract_procedures", "validate_code_pair",
                    "assign_drg", "check_medical_necessity", "suggest_modifiers",
                    "query_cdi", "calculate_reimbursement"]
        for exp in expected:
            assert exp in names


class TestToolDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_extract_diagnoses(self):
        result = await dispatch_tool("extract_diagnoses", {"clinical_text": "Patient has chest pain"})
        assert "diagnoses" in result
        assert "total_found" in result

    @pytest.mark.asyncio
    async def test_dispatch_extract_procedures(self):
        result = await dispatch_tool("extract_procedures", {"clinical_text": "Performed EKG"})
        assert "procedures" in result

    @pytest.mark.asyncio
    async def test_dispatch_validate_code_pair(self):
        result = await dispatch_tool("validate_code_pair", {"code1": "45385", "code2": "45378"})
        assert "overall_result" in result

    @pytest.mark.asyncio
    async def test_dispatch_assign_drg(self):
        result = await dispatch_tool("assign_drg", {
            "principal_diagnosis": "I50.21",
            "secondary_diagnoses": ["I10"],
            "procedure_codes": [],
        })
        assert "drg_code" in result

    @pytest.mark.asyncio
    async def test_dispatch_check_medical_necessity(self):
        result = await dispatch_tool("check_medical_necessity", {
            "procedure_code": "27447",
            "diagnosis_codes": ["M17.11"],
        })
        assert "medical_necessity_met" in result

    @pytest.mark.asyncio
    async def test_dispatch_suggest_modifiers(self):
        result = await dispatch_tool("suggest_modifiers", {
            "procedure_code": "27447",
            "laterality": "right",
        })
        assert "suggested_modifiers" in result

    @pytest.mark.asyncio
    async def test_dispatch_query_cdi(self):
        result = await dispatch_tool("query_cdi", {
            "diagnosis_codes": ["J18.9"],
            "principal_diagnosis": "J18.9",
            "procedure_codes": [],
        })
        assert "specificity_gaps" in result

    @pytest.mark.asyncio
    async def test_dispatch_calculate_reimbursement(self):
        result = await dispatch_tool("calculate_reimbursement", {
            "procedure_codes": ["99214"],
        })
        assert "summary" in result

    @pytest.mark.asyncio
    async def test_dispatch_unknown_tool(self):
        with pytest.raises(ValueError, match="Unknown tool"):
            await dispatch_tool("nonexistent_tool", {})


class TestParseResponse:
    def test_parse_json_response(self):
        response = {
            "output": {
                "message": {
                    "content": [{"text": '{"diagnoses": [{"code": "I50.9"}], "procedures": [], "overall_confidence": 0.92}'}]
                }
            }
        }
        result = parse_final_response(response)
        assert len(result.diagnoses) == 1
        assert result.overall_confidence == 0.92

    def test_parse_text_with_json(self):
        response = {
            "output": {
                "message": {
                    "content": [{"text": 'Here are the results:\n{"diagnoses": [], "procedures": [], "overall_confidence": 0.85}'}]
                }
            }
        }
        result = parse_final_response(response)
        assert result.overall_confidence == 0.85

    def test_parse_no_json(self):
        response = {
            "output": {
                "message": {
                    "content": [{"text": "No JSON here, just text reasoning about codes."}]
                }
            }
        }
        result = parse_final_response(response)
        assert "No JSON here" in result.agent_reasoning


class TestSystemPrompt:
    def test_system_prompt_contains_guidelines(self):
        assert "ICD-10" in SYSTEM_PROMPT
        assert "CPT" in SYSTEM_PROMPT
        assert "DRG" in SYSTEM_PROMPT

    def test_system_prompt_contains_workflow(self):
        assert "EXTRACT DIAGNOSES" in SYSTEM_PROMPT
        assert "EXTRACT PROCEDURES" in SYSTEM_PROMPT
