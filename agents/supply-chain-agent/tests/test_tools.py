"""
Tests for tool definitions and the tools_for_specialist helper.
"""

from __future__ import annotations

import pytest

from agent.tools import (
    ALL_TOOLS,
    ASSESS_DISRUPTION_SEVERITY,
    ASSESS_GEOPOLITICAL_RISK,
    CALCULATE_SAFETY_STOCK,
    CALCULATE_SHIPPING_COST,
    CHECK_DEMAND_FORECAST,
    CHECK_SUPPLIER_RISK,
    FIND_ALTERNATIVE_ROUTES,
    FIND_ALTERNATIVE_SUPPLIERS,
    GET_SHIPMENT_STATUS,
    GET_WEATHER_DISRUPTIONS,
    INVENTORY_PLANNER_TOOLS,
    LOGISTICS_COORDINATOR_TOOLS,
    QUERY_INVENTORY,
    REQUEST_EXPEDITE,
    RISK_ANALYST_TOOLS,
    tools_for_specialist,
)


# ---------------------------------------------------------------------------
# Structure validation
# ---------------------------------------------------------------------------


class TestToolStructure:
    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_tool_spec(self, tool):
        assert "toolSpec" in tool

    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_name(self, tool):
        spec = tool["toolSpec"]
        assert "name" in spec
        assert isinstance(spec["name"], str)
        assert len(spec["name"]) > 0

    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_description(self, tool):
        spec = tool["toolSpec"]
        assert "description" in spec
        assert len(spec["description"]) > 10

    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_input_schema(self, tool):
        spec = tool["toolSpec"]
        assert "inputSchema" in spec
        assert "json" in spec["inputSchema"]
        schema = spec["inputSchema"]["json"]
        assert schema["type"] == "object"

    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_required_fields(self, tool):
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "required" in schema
        assert isinstance(schema["required"], list)

    @pytest.mark.parametrize("tool", ALL_TOOLS)
    def test_has_properties(self, tool):
        schema = tool["toolSpec"]["inputSchema"]["json"]
        assert "properties" in schema
        assert len(schema["properties"]) > 0


# ---------------------------------------------------------------------------
# Tool names are unique
# ---------------------------------------------------------------------------


class TestToolUniqueness:
    def test_all_tool_names_unique(self):
        names = [t["toolSpec"]["name"] for t in ALL_TOOLS]
        assert len(names) == len(set(names))

    def test_total_tool_count(self):
        assert len(ALL_TOOLS) == 12


# ---------------------------------------------------------------------------
# Specialist groupings
# ---------------------------------------------------------------------------


class TestSpecialistGroupings:
    def test_risk_analyst_tools_count(self):
        assert len(RISK_ANALYST_TOOLS) == 4

    def test_inventory_planner_tools_count(self):
        assert len(INVENTORY_PLANNER_TOOLS) == 4

    def test_logistics_coordinator_tools_count(self):
        assert len(LOGISTICS_COORDINATOR_TOOLS) == 4

    def test_risk_analyst_tool_names(self):
        names = {t["toolSpec"]["name"] for t in RISK_ANALYST_TOOLS}
        expected = {
            "assess_disruption_severity",
            "check_supplier_risk",
            "get_weather_disruptions",
            "assess_geopolitical_risk",
        }
        assert names == expected

    def test_inventory_planner_tool_names(self):
        names = {t["toolSpec"]["name"] for t in INVENTORY_PLANNER_TOOLS}
        expected = {
            "query_inventory",
            "find_alternative_suppliers",
            "calculate_safety_stock",
            "check_demand_forecast",
        }
        assert names == expected

    def test_logistics_tool_names(self):
        names = {t["toolSpec"]["name"] for t in LOGISTICS_COORDINATOR_TOOLS}
        expected = {
            "get_shipment_status",
            "find_alternative_routes",
            "request_expedite",
            "calculate_shipping_cost",
        }
        assert names == expected


# ---------------------------------------------------------------------------
# tools_for_specialist
# ---------------------------------------------------------------------------


class TestToolsForSpecialist:
    def test_risk_analyst(self):
        tools = tools_for_specialist("risk_analyst")
        assert tools is RISK_ANALYST_TOOLS

    def test_inventory_planner(self):
        tools = tools_for_specialist("inventory_planner")
        assert tools is INVENTORY_PLANNER_TOOLS

    def test_logistics_coordinator(self):
        tools = tools_for_specialist("logistics_coordinator")
        assert tools is LOGISTICS_COORDINATOR_TOOLS

    def test_unknown_returns_all(self):
        tools = tools_for_specialist("unknown_specialist")
        assert tools is ALL_TOOLS


# ---------------------------------------------------------------------------
# Specific tool schema validation
# ---------------------------------------------------------------------------


class TestSpecificToolSchemas:
    def test_assess_severity_required_fields(self):
        schema = ASSESS_DISRUPTION_SEVERITY["toolSpec"]["inputSchema"]["json"]
        assert "disruption_type" in schema["required"]
        assert "region" in schema["required"]
        assert "description" in schema["required"]

    def test_assess_severity_disruption_type_enum(self):
        schema = ASSESS_DISRUPTION_SEVERITY["toolSpec"]["inputSchema"]["json"]
        enum_values = schema["properties"]["disruption_type"]["enum"]
        assert "weather" in enum_values
        assert "geopolitical" in enum_values
        assert len(enum_values) == 8

    def test_get_weather_required_coords(self):
        schema = GET_WEATHER_DISRUPTIONS["toolSpec"]["inputSchema"]["json"]
        assert "latitude" in schema["required"]
        assert "longitude" in schema["required"]

    def test_shipment_status_required_fields(self):
        schema = GET_SHIPMENT_STATUS["toolSpec"]["inputSchema"]["json"]
        assert "tracking_number" in schema["required"]
        assert "carrier" in schema["required"]

    def test_carrier_enum(self):
        schema = GET_SHIPMENT_STATUS["toolSpec"]["inputSchema"]["json"]
        carriers = schema["properties"]["carrier"]["enum"]
        assert "dhl" in carriers
        assert "fedex" in carriers
        assert "maersk" in carriers

    def test_safety_stock_material_required(self):
        schema = CALCULATE_SAFETY_STOCK["toolSpec"]["inputSchema"]["json"]
        assert "material_number" in schema["required"]
        assert "service_level" in schema["properties"]

    def test_shipping_cost_required(self):
        schema = CALCULATE_SHIPPING_COST["toolSpec"]["inputSchema"]["json"]
        assert "origin" in schema["required"]
        assert "destination" in schema["required"]
        assert "weight_kg" in schema["required"]
