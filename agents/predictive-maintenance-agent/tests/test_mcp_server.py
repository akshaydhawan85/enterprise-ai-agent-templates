"""Tests for the MCP server — protocol handling, tool dispatch, resource
serving.  15+ tests.
"""

import asyncio
import json

import pytest

from mcp_server.server import handle_request, TOOL_DEFINITIONS, RESOURCE_DEFINITIONS
from mcp_server.handlers import (
    handle_detect_anomalies,
    handle_predict_failure,
    handle_analyze_root_cause,
    handle_schedule_maintenance,
    handle_check_parts,
    handle_estimate_downtime,
    handle_get_maintenance_history,
    handle_generate_work_order,
    get_failure_modes_knowledge,
)


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# ---------------------------------------------------------------------------
# Protocol handling
# ---------------------------------------------------------------------------

class TestMCPProtocol:
    def test_initialize(self):
        resp = _run(handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}))
        assert resp["result"]["protocolVersion"] == "2024-11-05"
        assert "tools" in resp["result"]["capabilities"]

    def test_tools_list(self):
        resp = _run(handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}))
        tools = resp["result"]["tools"]
        assert len(tools) == 8
        names = [t["name"] for t in tools]
        assert "detect_anomalies" in names
        assert "predict_failure" in names

    def test_resources_list(self):
        resp = _run(handle_request({"jsonrpc": "2.0", "id": 3, "method": "resources/list", "params": {}}))
        resources = resp["result"]["resources"]
        assert len(resources) == 2

    def test_unknown_method(self):
        resp = _run(handle_request({"jsonrpc": "2.0", "id": 4, "method": "unknown/method", "params": {}}))
        assert "error" in resp

    def test_notification_no_response(self):
        resp = _run(handle_request({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}))
        assert resp is None

    def test_unknown_tool_call(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "nonexistent", "arguments": {}},
        }))
        assert resp["error"]["code"] == -32601


# ---------------------------------------------------------------------------
# Tool call dispatch
# ---------------------------------------------------------------------------

class TestMCPToolCalls:
    def test_detect_anomalies_call(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {
                "name": "detect_anomalies",
                "arguments": {
                    "asset_id": "a1",
                    "sensor_data": [{
                        "sensor_id": "s1",
                        "values": [2.0] * 20 + [50.0] + [2.0] * 20,
                        "timestamps": [f"2026-10-01T{i:02d}:00:00Z" for i in range(41)],
                    }],
                },
            },
        }))
        assert "result" in resp
        content = resp["result"]["content"]
        assert len(content) > 0

    def test_predict_failure_call(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 11, "method": "tools/call",
            "params": {
                "name": "predict_failure",
                "arguments": {
                    "asset_id": "a1",
                    "sensor_channels": [{
                        "sensor_id": "s1", "sensor_type": "vibration",
                        "values": [2.0 + 0.05 * i for i in range(50)],
                        "times_hours": list(range(50)),
                        "failure_threshold": 10.0,
                    }],
                },
            },
        }))
        assert "result" in resp

    def test_analyze_root_cause_call(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 12, "method": "tools/call",
            "params": {
                "name": "analyze_root_cause",
                "arguments": {
                    "equipment_type": "pump",
                    "failure_mode": "pump_failure",
                    "symptoms": ["high_vibration"],
                },
            },
        }))
        assert "result" in resp


# ---------------------------------------------------------------------------
# Resource reading
# ---------------------------------------------------------------------------

class TestMCPResources:
    def test_read_fleet_overview(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 20, "method": "resources/read",
            "params": {"uri": "maintenance://assets/fleet-overview"},
        }))
        assert "result" in resp

    def test_read_failure_modes(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 21, "method": "resources/read",
            "params": {"uri": "maintenance://knowledge/failure-modes"},
        }))
        content = resp["result"]["contents"][0]["text"]
        data = json.loads(content)
        assert "equipment_types" in data

    def test_unknown_resource(self):
        resp = _run(handle_request({
            "jsonrpc": "2.0", "id": 22, "method": "resources/read",
            "params": {"uri": "maintenance://nonexistent"},
        }))
        assert "error" in resp


# ---------------------------------------------------------------------------
# Handler functions
# ---------------------------------------------------------------------------

class TestHandlers:
    def test_failure_modes_knowledge(self):
        data = get_failure_modes_knowledge()
        assert "equipment_types" in data
        assert "pump" in data["equipment_types"]
        assert "symptom_cause_matrix" in data

    def test_generate_work_order_handler(self):
        result = _run(handle_generate_work_order({
            "asset_id": "a1", "title": "Test WO", "priority": "medium",
        }))
        assert result["status"] == "created"

    def test_maintenance_history_handler(self):
        result = _run(handle_get_maintenance_history({"asset_id": "a1"}))
        assert "history" in result
