"""Tests for the agent service — tool registry, tool execution, agent loop
structure, system prompt.  20+ tests.
"""

import pytest
import pytest_asyncio

from app.tools.tool_registry import TOOL_DEFINITIONS, execute_tool, get_tool_names
from app.tools import (
    detect_anomalies,
    predict_failure,
    analyze_root_cause,
    schedule_maintenance,
    check_parts_inventory,
    estimate_downtime_cost,
    get_maintenance_history,
    generate_work_order,
)
from app.services.agent import SYSTEM_PROMPT, _build_tool_config


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

class TestToolRegistry:
    def test_all_tools_registered(self):
        names = get_tool_names()
        expected = [
            "detect_anomalies", "predict_failure", "analyze_root_cause",
            "schedule_maintenance", "check_parts_inventory",
            "estimate_downtime_cost", "get_maintenance_history",
            "generate_work_order",
        ]
        for e in expected:
            assert e in names

    def test_definitions_have_required_fields(self):
        for defn in TOOL_DEFINITIONS:
            assert "name" in defn
            assert "description" in defn
            assert "input_schema" in defn
            assert defn["input_schema"]["type"] == "object"

    def test_unknown_tool_returns_error(self):
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(execute_tool("nonexistent", {}))
        assert "error" in result

    def test_tool_count(self):
        assert len(TOOL_DEFINITIONS) == 8


# ---------------------------------------------------------------------------
# Individual tool execution
# ---------------------------------------------------------------------------

class TestDetectAnomaliesTool:
    def test_execute(self):
        import asyncio
        params = {
            "asset_id": "a1",
            "sensor_data": [{
                "sensor_id": "s1",
                "values": [2.0] * 20 + [50.0] + [2.0] * 20,
                "timestamps": [f"2026-10-01T{i:02d}:00:00Z" for i in range(41)],
            }],
        }
        result = asyncio.get_event_loop().run_until_complete(
            detect_anomalies.execute(params)
        )
        assert isinstance(result, list)
        assert len(result) > 0

    def test_empty_data(self):
        import asyncio
        params = {"asset_id": "a1", "sensor_data": []}
        result = asyncio.get_event_loop().run_until_complete(detect_anomalies.execute(params))
        assert result == []


class TestPredictFailureTool:
    def test_execute(self):
        import asyncio
        params = {
            "asset_id": "a1",
            "sensor_channels": [{
                "sensor_id": "s1", "sensor_type": "vibration",
                "values": [2.0 + 0.05 * i for i in range(100)],
                "times_hours": [float(i) for i in range(100)],
                "failure_threshold": 10.0,
            }],
        }
        result = asyncio.get_event_loop().run_until_complete(predict_failure.execute(params))
        assert "rul_days" in result
        assert "health_index" in result
        assert result["asset_id"] == "a1"


class TestAnalyzeRootCauseTool:
    def test_execute(self):
        import asyncio
        params = {
            "equipment_type": "pump",
            "failure_mode": "pump_failure",
            "symptoms": ["high_vibration", "low_flow"],
            "criticality": 3,
        }
        result = asyncio.get_event_loop().run_until_complete(analyze_root_cause.execute(params))
        assert "top_causes" in result
        assert "recommended_actions" in result


class TestScheduleMaintenanceTool:
    def test_execute(self):
        import asyncio
        params = {
            "asset_id": "a1", "rul_days": 30, "health_index": 50,
            "failure_cost_per_hour": 10000, "maintenance_cost": 5000,
        }
        result = asyncio.get_event_loop().run_until_complete(schedule_maintenance.execute(params))
        assert "optimal_start" in result
        assert "strategy" in result


class TestCheckPartsTool:
    def test_execute(self, sample_parts):
        import asyncio
        params = {"parts": sample_parts, "service_level": 0.95}
        result = asyncio.get_event_loop().run_until_complete(check_parts_inventory.execute(params))
        assert "parts" in result
        assert result["total_parts_checked"] == len(sample_parts)


class TestEstimateDowntimeTool:
    def test_execute_planned(self):
        import asyncio
        params = {"asset_id": "a1", "downtime_hours": 8, "failure_cost_per_hour": 10000, "is_planned": True}
        result = asyncio.get_event_loop().run_until_complete(estimate_downtime_cost.execute(params))
        assert "total_cost" in result
        assert result["is_planned"] is True

    def test_planned_cheaper_than_unplanned(self):
        import asyncio
        params_planned = {"asset_id": "a1", "downtime_hours": 8, "failure_cost_per_hour": 10000, "is_planned": True}
        params_unplanned = {"asset_id": "a1", "downtime_hours": 8, "failure_cost_per_hour": 10000, "is_planned": False}
        r_p = asyncio.get_event_loop().run_until_complete(estimate_downtime_cost.execute(params_planned))
        r_u = asyncio.get_event_loop().run_until_complete(estimate_downtime_cost.execute(params_unplanned))
        assert r_p["total_cost"] < r_u["total_cost"]


class TestMaintenanceHistoryTool:
    def test_execute(self):
        import asyncio
        params = {"asset_id": "a1"}
        result = asyncio.get_event_loop().run_until_complete(get_maintenance_history.execute(params))
        assert "history" in result
        assert result["asset_id"] == "a1"


class TestGenerateWorkOrderTool:
    def test_execute(self):
        import asyncio
        params = {"asset_id": "a1", "title": "Replace bearing", "priority": "high"}
        result = asyncio.get_event_loop().run_until_complete(generate_work_order.execute(params))
        assert result["status"] == "created"
        assert "work_order" in result


# ---------------------------------------------------------------------------
# Agent infrastructure
# ---------------------------------------------------------------------------

class TestAgentInfrastructure:
    def test_system_prompt_not_empty(self):
        assert len(SYSTEM_PROMPT) > 100

    def test_system_prompt_mentions_capabilities(self):
        assert "Anomaly Detection" in SYSTEM_PROMPT
        assert "Failure Prediction" in SYSTEM_PROMPT
        assert "Root Cause" in SYSTEM_PROMPT

    def test_build_tool_config(self):
        config = _build_tool_config()
        assert "tools" in config
        assert len(config["tools"]) == 8
        for tool in config["tools"]:
            assert "toolSpec" in tool
            assert "name" in tool["toolSpec"]
