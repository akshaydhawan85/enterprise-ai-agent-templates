"""Tests for MCP server (15+ tests)."""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "mcp_server"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from handlers import TOOL_HANDLERS, get_tool_list


class TestMCPToolList:
    def test_tool_list_not_empty(self):
        tools = get_tool_list()
        assert len(tools) > 0

    def test_all_tools_have_required_fields(self):
        tools = get_tool_list()
        for tool in tools:
            assert "name" in tool
            assert "description" in tool
            assert "inputSchema" in tool

    def test_expected_tools_present(self):
        tool_names = {t["name"] for t in get_tool_list()}
        expected = {"classify_defect", "run_spc_analysis", "calculate_capability",
                    "create_capa", "determine_sampling", "score_supplier",
                    "analyze_pareto", "check_specifications"}
        assert expected.issubset(tool_names)

    def test_tool_descriptions_non_empty(self):
        for tool in get_tool_list():
            assert len(tool["description"]) > 10


class TestMCPHandlers:
    def test_handlers_match_tool_list(self):
        tool_names = {t["name"] for t in get_tool_list()}
        handler_names = set(TOOL_HANDLERS.keys())
        assert tool_names == handler_names

    def test_classify_defect_handler(self):
        result = TOOL_HANDLERS["classify_defect"]({"description": "solder bridge", "industry": "electronics"})
        assert "defect_code" in result
        assert "severity" in result

    def test_calculate_capability_handler(self):
        import random
        random.seed(42)
        measurements = [round(50 + random.gauss(0, 0.5), 3) for _ in range(30)]
        result = TOOL_HANDLERS["calculate_capability"]({"measurements": measurements, "usl": 55, "lsl": 45})
        assert "cp" in result
        assert "cpk" in result

    def test_determine_sampling_handler(self):
        result = TOOL_HANDLERS["determine_sampling"]({"lot_size": 1000, "aql": 1.0})
        assert "sample_size" in result
        assert result["sample_size"] > 0

    def test_score_supplier_handler(self):
        result = TOOL_HANDLERS["score_supplier"]({
            "quality_ppm": 200, "on_time_delivery": 97,
            "capa_responsiveness_days": 8, "audit_score": 90,
        })
        assert "composite_score" in result
        assert "classification" in result

    def test_create_capa_handler(self):
        result = TOOL_HANDLERS["create_capa"]({"title": "Test CAPA via MCP"})
        assert "title" in result
        assert "next_step" in result

    def test_analyze_pareto_handler(self):
        result = TOOL_HANDLERS["analyze_pareto"]({"defect_counts": {"A": 50, "B": 30, "C": 20}})
        assert "vital_few" in result
        assert "cumulative_percentages" in result

    def test_check_specifications_handler(self):
        result = TOOL_HANDLERS["check_specifications"]({
            "measurements": [10.01, 10.02, 9.99, 10.03, 9.98],
            "nominal": 10.0, "usl": 10.05, "lsl": 9.95,
        })
        assert "conformance_rate" in result
        assert result["verdict"] == "PASS"

    def test_run_spc_handler_xbar_r(self):
        data = [[25.0, 25.1, 24.9, 25.05, 24.95],
                [25.02, 24.98, 25.01, 25.03, 24.99],
                [24.97, 25.03, 25.0, 24.98, 25.02]]
        result = TOOL_HANDLERS["run_spc_analysis"]({"chart_type": "xbar_r", "data": data})
        assert "primary_chart" in result
        assert "is_in_control" in result

    def test_run_spc_handler_imr(self):
        data = [10.0, 10.2, 9.8, 10.1, 10.0, 9.9, 10.3]
        result = TOOL_HANDLERS["run_spc_analysis"]({"chart_type": "i_mr", "data": data})
        assert result["chart_type"] == "i_mr"

    def test_run_spc_handler_c_chart(self):
        data = [5, 3, 7, 2, 4, 6, 3, 5]
        result = TOOL_HANDLERS["run_spc_analysis"]({"chart_type": "c_chart", "data": data})
        assert result["chart_type"] == "c_chart"
