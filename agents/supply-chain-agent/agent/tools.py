"""
Bedrock Converse toolSpec definitions for all specialist tools.

Each tool is defined in the format expected by the Amazon Bedrock Converse API:
    {"toolSpec": {"name": ..., "description": ..., "inputSchema": {"json": ...}}}
"""

from typing import Any

# ── Risk Analyst Tools ───────────────────────────────────────────────

ASSESS_DISRUPTION_SEVERITY = {
    "toolSpec": {
        "name": "assess_disruption_severity",
        "description": (
            "Assess the severity of a supply chain disruption on a 1-5 scale. "
            "Considers disruption type, region, affected suppliers and materials, "
            "and historical patterns to produce a severity rating with justification."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "disruption_type": {
                        "type": "string",
                        "enum": [
                            "weather", "geopolitical", "supplier_failure",
                            "logistics_delay", "quality_issue", "demand_spike",
                            "port_congestion", "raw_material_shortage",
                        ],
                        "description": "Category of disruption.",
                    },
                    "region": {
                        "type": "string",
                        "description": "Geographic region affected (e.g. 'East Asia', 'US Gulf Coast').",
                    },
                    "affected_supplier_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "IDs of suppliers affected.",
                    },
                    "affected_material_numbers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Material numbers impacted.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Free-text description of the disruption.",
                    },
                },
                "required": ["disruption_type", "region", "description"],
            }
        },
    }
}

CHECK_SUPPLIER_RISK = {
    "toolSpec": {
        "name": "check_supplier_risk",
        "description": (
            "Look up risk profile for a given supplier including reliability score, "
            "geographic risk, financial health indicators, and past disruption history."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "supplier_id": {
                        "type": "string",
                        "description": "Unique identifier of the supplier.",
                    },
                    "include_financial": {
                        "type": "boolean",
                        "description": "Include financial health indicators.",
                        "default": True,
                    },
                    "include_history": {
                        "type": "boolean",
                        "description": "Include historical disruption events for this supplier.",
                        "default": True,
                    },
                },
                "required": ["supplier_id"],
            }
        },
    }
}

GET_WEATHER_DISRUPTIONS = {
    "toolSpec": {
        "name": "get_weather_disruptions",
        "description": (
            "Fetch active weather alerts and forecasts for a region from NOAA / "
            "weather services that could impact supply chain operations."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "latitude": {"type": "number", "description": "Latitude of area."},
                    "longitude": {"type": "number", "description": "Longitude of area."},
                    "radius_km": {
                        "type": "number",
                        "description": "Search radius in kilometres.",
                        "default": 100,
                    },
                },
                "required": ["latitude", "longitude"],
            }
        },
    }
}

ASSESS_GEOPOLITICAL_RISK = {
    "toolSpec": {
        "name": "assess_geopolitical_risk",
        "description": (
            "Assess geopolitical risk for a country/region including trade sanctions, "
            "political stability, conflict zones, and regulatory changes that may "
            "affect supply chains."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "country": {"type": "string", "description": "ISO-3166 country code or name."},
                    "risk_categories": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": ["sanctions", "conflict", "political_stability", "regulatory", "trade_policy"],
                        },
                        "description": "Which categories to evaluate.",
                    },
                },
                "required": ["country"],
            }
        },
    }
}

# ── Inventory Planner Tools ──────────────────────────────────────────

QUERY_INVENTORY = {
    "toolSpec": {
        "name": "query_inventory",
        "description": (
            "Query current inventory positions for a material across plants, "
            "including unrestricted stock, in-transit, on-order, and safety stock levels."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "material_number": {"type": "string", "description": "SAP material number."},
                    "plant": {
                        "type": "string",
                        "description": "Plant code. Omit for all plants.",
                    },
                    "include_pipeline": {
                        "type": "boolean",
                        "description": "Include in-transit and on-order quantities.",
                        "default": True,
                    },
                },
                "required": ["material_number"],
            }
        },
    }
}

FIND_ALTERNATIVE_SUPPLIERS = {
    "toolSpec": {
        "name": "find_alternative_suppliers",
        "description": (
            "Find alternative suppliers for a material, ranked by reliability, "
            "lead time, and cost. Excludes any suppliers currently disrupted."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "material_number": {"type": "string", "description": "Material to source."},
                    "exclude_supplier_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Supplier IDs to exclude (e.g. disrupted).",
                    },
                    "max_lead_time_days": {
                        "type": "number",
                        "description": "Maximum acceptable lead time.",
                    },
                    "min_reliability": {
                        "type": "number",
                        "description": "Minimum reliability score 0-1.",
                        "default": 0.7,
                    },
                },
                "required": ["material_number"],
            }
        },
    }
}

CALCULATE_SAFETY_STOCK = {
    "toolSpec": {
        "name": "calculate_safety_stock",
        "description": (
            "Calculate recommended safety stock level for a material given demand "
            "variability, lead time variability, and desired service level."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "material_number": {"type": "string", "description": "Material number."},
                    "service_level": {
                        "type": "number",
                        "description": "Target service level (e.g. 0.95 for 95%).",
                        "default": 0.95,
                    },
                    "lead_time_days": {
                        "type": "number",
                        "description": "Average lead time in days.",
                    },
                    "demand_per_day": {
                        "type": "number",
                        "description": "Average daily demand in units.",
                    },
                    "demand_std_dev": {
                        "type": "number",
                        "description": "Standard deviation of daily demand.",
                    },
                    "lead_time_std_dev": {
                        "type": "number",
                        "description": "Standard deviation of lead time in days.",
                    },
                },
                "required": ["material_number"],
            }
        },
    }
}

CHECK_DEMAND_FORECAST = {
    "toolSpec": {
        "name": "check_demand_forecast",
        "description": (
            "Retrieve demand forecast for a material over a planning horizon, "
            "including historical trend and any demand-sensing signals."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "material_number": {"type": "string", "description": "Material number."},
                    "plant": {"type": "string", "description": "Plant code."},
                    "horizon_days": {
                        "type": "integer",
                        "description": "Forecast horizon in days.",
                        "default": 90,
                    },
                },
                "required": ["material_number"],
            }
        },
    }
}

# ── Logistics Coordinator Tools ──────────────────────────────────────

GET_SHIPMENT_STATUS = {
    "toolSpec": {
        "name": "get_shipment_status",
        "description": (
            "Get real-time status and tracking events for a shipment by "
            "tracking number or shipment ID."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "tracking_number": {"type": "string", "description": "Carrier tracking number."},
                    "carrier": {
                        "type": "string",
                        "enum": ["dhl", "fedex", "maersk", "ups", "other"],
                        "description": "Carrier name.",
                    },
                },
                "required": ["tracking_number", "carrier"],
            }
        },
    }
}

FIND_ALTERNATIVE_ROUTES = {
    "toolSpec": {
        "name": "find_alternative_routes",
        "description": (
            "Find alternative shipping routes between origin and destination, "
            "considering current disruptions, transit times, and costs."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin location/port code."},
                    "destination": {"type": "string", "description": "Destination location/port code."},
                    "weight_kg": {"type": "number", "description": "Total shipment weight in kg."},
                    "mode": {
                        "type": "string",
                        "enum": ["sea", "air", "rail", "road", "multimodal"],
                        "description": "Preferred transport mode.",
                    },
                    "max_transit_days": {
                        "type": "integer",
                        "description": "Maximum acceptable transit time.",
                    },
                },
                "required": ["origin", "destination"],
            }
        },
    }
}

REQUEST_EXPEDITE = {
    "toolSpec": {
        "name": "request_expedite",
        "description": (
            "Request expedited handling for an existing shipment. Contacts the "
            "carrier to upgrade service level or prioritise the shipment."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "shipment_id": {"type": "string", "description": "Internal shipment ID."},
                    "tracking_number": {"type": "string", "description": "Carrier tracking number."},
                    "carrier": {"type": "string", "description": "Carrier name."},
                    "reason": {"type": "string", "description": "Reason for expedite."},
                    "target_delivery_date": {
                        "type": "string",
                        "description": "Desired delivery date (ISO 8601).",
                    },
                },
                "required": ["shipment_id", "carrier", "reason"],
            }
        },
    }
}

CALCULATE_SHIPPING_COST = {
    "toolSpec": {
        "name": "calculate_shipping_cost",
        "description": (
            "Estimate shipping cost for a consignment across multiple carriers "
            "and service levels."
        ),
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin location."},
                    "destination": {"type": "string", "description": "Destination location."},
                    "weight_kg": {"type": "number", "description": "Total weight in kg."},
                    "dimensions_cm": {
                        "type": "object",
                        "properties": {
                            "length": {"type": "number"},
                            "width": {"type": "number"},
                            "height": {"type": "number"},
                        },
                        "description": "Package dimensions in cm.",
                    },
                    "service_levels": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": ["economy", "standard", "express", "priority"],
                        },
                        "description": "Service levels to quote.",
                    },
                    "carriers": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Carriers to get quotes from.",
                    },
                },
                "required": ["origin", "destination", "weight_kg"],
            }
        },
    }
}


# ── Grouped collections ─────────────────────────────────────────────

RISK_ANALYST_TOOLS: list[dict[str, Any]] = [
    ASSESS_DISRUPTION_SEVERITY,
    CHECK_SUPPLIER_RISK,
    GET_WEATHER_DISRUPTIONS,
    ASSESS_GEOPOLITICAL_RISK,
]

INVENTORY_PLANNER_TOOLS: list[dict[str, Any]] = [
    QUERY_INVENTORY,
    FIND_ALTERNATIVE_SUPPLIERS,
    CALCULATE_SAFETY_STOCK,
    CHECK_DEMAND_FORECAST,
]

LOGISTICS_COORDINATOR_TOOLS: list[dict[str, Any]] = [
    GET_SHIPMENT_STATUS,
    FIND_ALTERNATIVE_ROUTES,
    REQUEST_EXPEDITE,
    CALCULATE_SHIPPING_COST,
]

ALL_TOOLS: list[dict[str, Any]] = (
    RISK_ANALYST_TOOLS + INVENTORY_PLANNER_TOOLS + LOGISTICS_COORDINATOR_TOOLS
)


def tools_for_specialist(specialist: str) -> list[dict[str, Any]]:
    """Return the tool list for a given specialist name."""
    mapping = {
        "risk_analyst": RISK_ANALYST_TOOLS,
        "inventory_planner": INVENTORY_PLANNER_TOOLS,
        "logistics_coordinator": LOGISTICS_COORDINATOR_TOOLS,
    }
    return mapping.get(specialist, ALL_TOOLS)
