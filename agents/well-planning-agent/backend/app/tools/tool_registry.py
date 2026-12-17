"""Tool registry for the Bedrock Converse agent.

Defines tool schemas in Bedrock toolConfig format and dispatches
tool invocations to the appropriate handler functions.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.tools.design_trajectory import handle_design_trajectory
from app.tools.design_casing import handle_design_casing
from app.tools.select_mud import handle_select_mud
from app.tools.estimate_cost import handle_estimate_cost
from app.tools.assess_drilling_risk import handle_assess_drilling_risk
from app.tools.analyze_formation import handle_analyze_formation
from app.tools.optimize_rop import handle_optimize_rop
from app.tools.check_regulations import handle_check_regulations


# Bedrock Converse tool definitions
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "design_trajectory",
            "description": (
                "Design a directional well trajectory with survey points computed using the minimum curvature method. "
                "Calculates TVD, northing, easting, vertical section, and dogleg severity for each station. "
                "Also performs torque and drag analysis using the side-force model."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "well_type": {
                            "type": "string",
                            "description": "Well type: vertical, deviated_s, deviated_j, horizontal, extended_reach",
                            "enum": ["vertical", "deviated_s", "deviated_j", "horizontal", "extended_reach"],
                        },
                        "total_depth_md_ft": {"type": "number", "description": "Total measured depth in feet"},
                        "total_depth_tvd_ft": {"type": "number", "description": "Total true vertical depth in feet"},
                        "kickoff_depth_ft": {"type": "number", "description": "Kickoff point depth in feet MD"},
                        "build_rate": {"type": "number", "description": "Build rate in degrees per 100 ft"},
                        "target_inclination": {"type": "number", "description": "Target inclination angle in degrees"},
                        "target_azimuth": {"type": "number", "description": "Target azimuth angle in degrees"},
                        "drop_rate": {"type": "number", "description": "Drop rate for S-curve in degrees per 100 ft"},
                        "turn_rate": {"type": "number", "description": "Turn rate in degrees per 100 ft"},
                    },
                    "required": ["well_type", "total_depth_md_ft", "total_depth_tvd_ft", "kickoff_depth_ft"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "design_casing",
            "description": (
                "Design a casing string with burst, collapse, and tension analysis per API 5CT standards. "
                "Calculates safety factors and performs biaxial (von Mises) combined loading check. "
                "Also estimates cement volume requirements."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "casing_type": {
                            "type": "string",
                            "description": "Casing string type",
                            "enum": ["conductor", "surface", "intermediate", "production", "liner"],
                        },
                        "od_inches": {"type": "number", "description": "Outer diameter in inches"},
                        "weight_ppf": {"type": "number", "description": "Casing weight in lb/ft"},
                        "grade": {"type": "string", "description": "API 5CT grade (e.g., J-55, N-80, P-110, Q-125)"},
                        "setting_depth_tvd_ft": {"type": "number", "description": "Casing shoe TVD in feet"},
                        "mud_weight_ppg": {"type": "number", "description": "Mud weight in ppg"},
                        "pore_pressure_ppg": {"type": "number", "description": "Pore pressure gradient in ppg"},
                        "frac_gradient_ppg": {"type": "number", "description": "Fracture gradient in ppg"},
                    },
                    "required": ["casing_type", "od_inches", "weight_ppf", "grade", "setting_depth_tvd_ft"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "select_mud",
            "description": (
                "Select and design a drilling fluid system for a hole section. "
                "Recommends WBM, OBM, or SBM based on conditions. Calculates ECD, "
                "analyzes mud weight window, and recommends additives."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "mud_type": {
                            "type": "string",
                            "description": "Mud system type",
                            "enum": ["wbm", "obm", "sbm"],
                        },
                        "mud_weight_ppg": {"type": "number", "description": "Target mud weight in ppg"},
                        "depth_from_ft": {"type": "number", "description": "Top of hole section in feet"},
                        "depth_to_ft": {"type": "number", "description": "Bottom of hole section in feet"},
                        "pore_pressure_ppg": {"type": "number", "description": "Pore pressure gradient in ppg"},
                        "frac_gradient_ppg": {"type": "number", "description": "Fracture gradient in ppg"},
                        "hole_size_inches": {"type": "number", "description": "Hole diameter in inches"},
                        "temperature_f": {"type": "number", "description": "Bottomhole temperature in Fahrenheit"},
                    },
                    "required": ["mud_type", "mud_weight_ppg", "depth_from_ft", "depth_to_ft"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "estimate_cost",
            "description": (
                "Generate an AFE (Authorization for Expenditure) cost estimate for a drilling program. "
                "Includes rig costs, services, materials, and contingency. "
                "Produces a time-depth curve and detailed cost breakdown."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "total_depth_ft": {"type": "number", "description": "Total depth in feet"},
                        "drilling_days": {"type": "number", "description": "Estimated drilling days"},
                        "rig_day_rate_usd": {"type": "number", "description": "Rig day rate in USD"},
                        "directional_services_usd": {"type": "number", "description": "Directional services cost"},
                        "mud_chemicals_usd": {"type": "number", "description": "Mud and chemicals cost"},
                        "bits_usd": {"type": "number", "description": "Drill bit costs"},
                        "casing_tubing_usd": {"type": "number", "description": "Casing and tubing costs"},
                        "completion_usd": {"type": "number", "description": "Completion costs"},
                        "contingency_percent": {"type": "number", "description": "Contingency percentage (0-50)"},
                    },
                    "required": ["total_depth_ft", "drilling_days", "rig_day_rate_usd"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "assess_drilling_risk",
            "description": (
                "Assess drilling risks for a well. Identifies hazards including lost circulation, "
                "stuck pipe, kicks, wellbore instability, equipment failure, and H2S exposure. "
                "Provides risk scores, mitigations, and monitoring plans."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "well_depth_ft": {"type": "number", "description": "Well total depth in feet"},
                        "well_type": {"type": "string", "description": "Well type for risk context"},
                        "has_h2s": {"type": "boolean", "description": "H2S present in area"},
                        "is_offshore": {"type": "boolean", "description": "Offshore location"},
                        "has_depleted_zones": {"type": "boolean", "description": "Depleted reservoirs present"},
                        "has_reactive_shales": {"type": "boolean", "description": "Reactive shales present"},
                        "has_abnormal_pressure": {"type": "boolean", "description": "Abnormal pore pressure expected"},
                        "specific_category": {
                            "type": "string",
                            "description": "Assess a specific risk category only",
                            "enum": [
                                "lost_circulation", "stuck_pipe", "kick",
                                "wellbore_instability", "equipment_failure",
                                "h2s_exposure", "shallow_water_flow", "environmental",
                            ],
                        },
                    },
                    "required": ["well_depth_ft"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "analyze_formation",
            "description": (
                "Analyze formation properties including pore pressure prediction (Eaton's method), "
                "fracture gradient estimation, overburden gradient, and geomechanical stress analysis. "
                "Generates the mud weight window plot data."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "total_depth_ft": {"type": "number", "description": "Total analysis depth in feet"},
                        "interval_ft": {"type": "number", "description": "Depth interval for analysis in feet"},
                        "has_overpressure": {"type": "boolean", "description": "Overpressure expected"},
                        "overpressure_start_ft": {"type": "number", "description": "Depth where overpressure begins"},
                        "planned_mud_weight_ppg": {"type": "number", "description": "Planned mud weight for window plot"},
                        "include_geomechanics": {"type": "boolean", "description": "Include geomechanical analysis"},
                    },
                    "required": ["total_depth_ft"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "optimize_rop",
            "description": (
                "Optimize rate of penetration (ROP) by recommending drill bit type, "
                "weight on bit (WOB), rotary speed (RPM), and hydraulic parameters "
                "for the given formation characteristics."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "formation_type": {
                            "type": "string",
                            "description": "Formation lithology",
                            "enum": ["sandstone", "shale", "limestone", "dolomite", "salt", "anhydrite", "granite"],
                        },
                        "depth_ft": {"type": "number", "description": "Current depth in feet"},
                        "hole_size_inches": {"type": "number", "description": "Hole size in inches"},
                        "mud_weight_ppg": {"type": "number", "description": "Current mud weight in ppg"},
                        "current_rop_ft_hr": {"type": "number", "description": "Current ROP in ft/hr if known"},
                        "compressive_strength_psi": {"type": "number", "description": "Rock UCS in psi if known"},
                    },
                    "required": ["formation_type", "depth_ft", "hole_size_inches"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "check_regulations",
            "description": (
                "Check regulatory compliance requirements for drilling operations. "
                "Covers state and federal permits, BOP testing, casing requirements, "
                "environmental regulations, and reporting obligations."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "state": {"type": "string", "description": "State where well is located (e.g., Texas, Louisiana)"},
                        "is_offshore": {"type": "boolean", "description": "Offshore location (federal jurisdiction)"},
                        "has_h2s": {"type": "boolean", "description": "H2S present"},
                        "well_type": {"type": "string", "description": "Well type for permit requirements"},
                        "depth_ft": {"type": "number", "description": "Planned total depth in feet"},
                    },
                    "required": ["state"],
                },
            },
        },
    },
]


class ToolRegistry:
    """Dispatches tool invocations to handler functions."""

    HANDLERS = {
        "design_trajectory": handle_design_trajectory,
        "design_casing": handle_design_casing,
        "select_mud": handle_select_mud,
        "estimate_cost": handle_estimate_cost,
        "assess_drilling_risk": handle_assess_drilling_risk,
        "analyze_formation": handle_analyze_formation,
        "optimize_rop": handle_optimize_rop,
        "check_regulations": handle_check_regulations,
    }

    async def invoke(
        self,
        tool_name: str,
        params: dict[str, Any],
        db: Optional[AsyncSession] = None,
        well_id: Optional[uuid.UUID] = None,
    ) -> dict[str, Any]:
        """Invoke a tool by name with the given parameters.

        Args:
            tool_name: Name of the tool to invoke.
            params: Tool input parameters.
            db: Database session for tools that need persistence.
            well_id: Well ID for context.

        Returns:
            Tool result dict.

        Raises:
            ValueError: If tool_name is not registered.
        """
        handler = self.HANDLERS.get(tool_name)
        if handler is None:
            raise ValueError(f"Unknown tool: {tool_name}. Available: {list(self.HANDLERS.keys())}")

        return await handler(params=params, db=db, well_id=well_id)
