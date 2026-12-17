"""Tool: analyze_congestion — Identify transmission congestion points."""

from __future__ import annotations

from ..services.agent import ToolDefinition
from ..services.congestion_analyzer import (
    CongestionAnalyzer,
    TransmissionLine,
    ZoneData,
)


# Default transmission network for tool use
DEFAULT_LINES = [
    TransmissionLine(id="L1", name="North-South 345kV", from_zone="North", to_zone="South",
                     capacity_mw=1500, impedance_pu=0.01, current_flow_mw=1200, voltage_kv=345),
    TransmissionLine(id="L2", name="East-West 230kV", from_zone="East", to_zone="West",
                     capacity_mw=800, impedance_pu=0.02, current_flow_mw=400, voltage_kv=230),
    TransmissionLine(id="L3", name="North-East 345kV", from_zone="North", to_zone="East",
                     capacity_mw=1200, impedance_pu=0.015, current_flow_mw=950, voltage_kv=345),
    TransmissionLine(id="L4", name="South-West 138kV", from_zone="South", to_zone="West",
                     capacity_mw=500, impedance_pu=0.03, current_flow_mw=480, voltage_kv=138),
]

DEFAULT_ZONES = [
    ZoneData(id="Z1", name="North", load_mw=3000, generation_mw=4000, marginal_cost_per_mwh=30),
    ZoneData(id="Z2", name="South", load_mw=4000, generation_mw=3500, marginal_cost_per_mwh=45),
    ZoneData(id="Z3", name="East", load_mw=2500, generation_mw=2000, marginal_cost_per_mwh=35),
    ZoneData(id="Z4", name="West", load_mw=1500, generation_mw=1500, marginal_cost_per_mwh=50),
]


async def handle_analyze_congestion(**kwargs) -> dict:
    """Analyze transmission congestion across the default network."""
    analyzer = CongestionAnalyzer()
    report = analyzer.generate_report(DEFAULT_ZONES, DEFAULT_LINES)

    congested = []
    for c in report.congested_lines:
        congested.append({
            "line_name": c.line_name,
            "from_zone": c.from_zone,
            "to_zone": c.to_zone,
            "flow_mw": c.flow_mw,
            "capacity_mw": c.capacity_mw,
            "utilization_pct": c.utilization_pct,
            "shadow_price": c.shadow_price_per_mwh,
        })

    lmps = []
    for l in report.lmp_by_zone:
        lmps.append({
            "zone": l.zone_name,
            "lmp_total": l.lmp_total,
            "energy": l.energy_component,
            "congestion": l.congestion_component,
            "losses": l.loss_component,
        })

    return {
        "timestamp": report.timestamp.isoformat(),
        "total_congestion_cost": report.total_congestion_cost,
        "max_utilization_pct": report.max_utilization_pct,
        "congested_lines": congested,
        "lmp_by_zone": lmps,
        "recommendations": report.recommendations,
    }


analyze_congestion_tool = ToolDefinition(
    name="analyze_congestion",
    description=(
        "Analyze transmission congestion across the grid. Returns congested "
        "lines, utilization percentages, shadow prices, LMP by zone, and "
        "congestion cost. No input required — uses current system state."
    ),
    input_schema={
        "type": "object",
        "properties": {},
        "required": [],
    },
    handler=handle_analyze_congestion,
)
