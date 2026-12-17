"""
Tests for agent/tools.py -- all 7 tool definitions.
"""

from __future__ import annotations

import pytest

from agent.tools import TOOL_DEFINITIONS


# ---------------------------------------------------------------------------
# Tool definition validation
# ---------------------------------------------------------------------------

class TestToolDefinitions:
    def test_seven_tools_defined(self):
        assert len(TOOL_DEFINITIONS) == 7

    def test_all_tool_names(self):
        names = {t["toolSpec"]["name"] for t in TOOL_DEFINITIONS}
        expected = {
            "search_documents",
            "extract_clauses",
            "detect_red_flags",
            "cross_reference_findings",
            "get_deal_summary",
            "create_finding",
            "update_finding_status",
        }
        assert names == expected

    def test_each_tool_has_description(self):
        for tool in TOOL_DEFINITIONS:
            spec = tool["toolSpec"]
            assert "description" in spec
            assert len(spec["description"]) > 20

    def test_each_tool_has_input_schema(self):
        for tool in TOOL_DEFINITIONS:
            spec = tool["toolSpec"]
            assert "inputSchema" in spec
            schema = spec["inputSchema"]["json"]
            assert schema["type"] == "object"
            assert "properties" in schema

    def test_search_documents_schema(self):
        tool = _find_tool("search_documents")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "query" in schema["properties"]
        assert "query" in schema["required"]
        assert "doc_type" in schema["properties"]
        assert "document_ids" in schema["properties"]
        assert "top_k" in schema["properties"]

    def test_extract_clauses_schema(self):
        tool = _find_tool("extract_clauses")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "query" in schema["required"]
        assert "clause_types" in schema["properties"]

    def test_detect_red_flags_schema(self):
        tool = _find_tool("detect_red_flags")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "categories" in schema["properties"]
        assert "document_ids" in schema["properties"]
        # No required params
        assert schema.get("required", []) == []

    def test_cross_reference_findings_schema(self):
        tool = _find_tool("cross_reference_findings")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "check_names" in schema["properties"]
        # check_names references the 5 standard checks
        desc = schema["properties"]["check_names"]["description"]
        for check_name in [
            "contract_vs_financial",
            "litigation_vs_reserves",
            "ip_schedule_vs_assignments",
            "insurance_vs_risks",
            "employment_vs_disclosures",
        ]:
            assert check_name in desc

    def test_get_deal_summary_schema(self):
        tool = _find_tool("get_deal_summary")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        # No properties or required fields
        assert schema["properties"] == {}

    def test_create_finding_schema(self):
        tool = _find_tool("create_finding")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        required = schema["required"]
        for field in ["title", "description", "category", "severity", "citations"]:
            assert field in required
        # Citations should be an array of objects
        citations_schema = schema["properties"]["citations"]
        assert citations_schema["type"] == "array"
        item_props = citations_schema["items"]["properties"]
        for key in ["document_id", "filename", "page", "exact_quote"]:
            assert key in item_props

    def test_update_finding_status_schema(self):
        tool = _find_tool("update_finding_status")
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "finding_id" in schema["required"]
        assert "change_reason" in schema["required"]
        assert "submit_for_review" in schema["properties"]

    def test_tool_descriptions_mention_key_concepts(self):
        search_tool = _find_tool("search_documents")
        assert "hybrid" in search_tool["toolSpec"]["description"].lower()

        red_flag_tool = _find_tool("detect_red_flags")
        desc = red_flag_tool["toolSpec"]["description"]
        for category in ["change_of_control", "mac_clause", "ip_assignment_gap"]:
            assert category in desc

    def test_top_k_defaults(self):
        search_tool = _find_tool("search_documents")
        top_k = search_tool["toolSpec"]["inputSchema"]["json"]["properties"]["top_k"]
        assert top_k.get("default") == 10

    def test_submit_for_review_default_false(self):
        update_tool = _find_tool("update_finding_status")
        submit = update_tool["toolSpec"]["inputSchema"]["json"]["properties"]["submit_for_review"]
        assert submit.get("default") is False


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _find_tool(name: str) -> dict:
    for tool in TOOL_DEFINITIONS:
        if tool["toolSpec"]["name"] == name:
            return tool
    raise ValueError(f"Tool {name} not found")
