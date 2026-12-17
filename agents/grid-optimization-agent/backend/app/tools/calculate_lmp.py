"""Tool: calculate_lmp — Calculate Locational Marginal Prices."""

from __future__ import annotations

from ..services.agent import ToolDefinition
from ..services.congestion_analyzer import CongestionAnalyzer, ZoneData


async def handle_calculate_lmp(
    zone_name: str,
    marginal_cost_per_mwh: float,
    congestion_component: float = 0.0,
    loss_factor: float = 0.02,
    load_mw: float = 1000.0,
    generation_mw: float = 1000.0,
    **kwargs,
) -> dict:
    """Calculate LMP for a specific zone."""
    analyzer = CongestionAnalyzer()

    zone = ZoneData(
        id=f"Z-{zone_name}",
        name=zone_name,
        load_mw=load_mw,
        generation_mw=generation_mw,
        marginal_cost_per_mwh=marginal_cost_per_mwh,
    )

    lmp = analyzer.calculate_lmp(zone, congestion_component, loss_factor)

    return {
        "zone_name": lmp.zone_name,
        "lmp_total": lmp.lmp_total,
        "energy_component": lmp.energy_component,
        "congestion_component": lmp.congestion_component,
        "loss_component": lmp.loss_component,
        "timestamp": lmp.timestamp.isoformat(),
    }


calculate_lmp_tool = ToolDefinition(
    name="calculate_lmp",
    description=(
        "Calculate the Locational Marginal Price (LMP) for a zone. "
        "LMP = Energy + Congestion + Losses. Provide the marginal cost, "
        "congestion component, and loss factor."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "zone_name": {
                "type": "string",
                "description": "Name of the zone",
            },
            "marginal_cost_per_mwh": {
                "type": "number",
                "description": "System marginal energy cost in $/MWh",
            },
            "congestion_component": {
                "type": "number",
                "description": "Congestion component in $/MWh (positive=constrained-on)",
            },
            "loss_factor": {
                "type": "number",
                "description": "Marginal loss factor (fraction, default 0.02)",
            },
            "load_mw": {
                "type": "number",
                "description": "Zone load in MW",
            },
            "generation_mw": {
                "type": "number",
                "description": "Zone generation in MW",
            },
        },
        "required": ["zone_name", "marginal_cost_per_mwh"],
    },
    handler=handle_calculate_lmp,
)
