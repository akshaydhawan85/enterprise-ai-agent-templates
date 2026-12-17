"""Tool: check_stability — Check grid stability metrics."""

from __future__ import annotations

from ..services.agent import ToolDefinition
from ..services.stability_monitor import StabilityMonitor


async def handle_check_stability(
    frequency_hz: float = 60.0,
    voltage_pu: float = 1.0,
    total_load_mw: float = 5000.0,
    total_generation_mw: float = 6000.0,
    spinning_reserve_mw: float = 500.0,
    non_spinning_reserve_mw: float = 300.0,
    largest_contingency_mw: float = 800.0,
    zone_name: str = "System",
    **kwargs,
) -> dict:
    """Check grid stability: frequency, voltage, reserves, and overall status."""
    monitor = StabilityMonitor()

    assessment = monitor.assess_stability(
        frequency_hz=frequency_hz,
        voltages=[{
            "zone_name": zone_name,
            "voltage_pu": voltage_pu,
            "reactive_power_mvar": 0,
        }],
        total_load_mw=total_load_mw,
        total_available_capacity_mw=total_generation_mw,
        spinning_reserve_mw=spinning_reserve_mw,
        non_spinning_reserve_mw=non_spinning_reserve_mw,
        largest_contingency_mw=largest_contingency_mw,
        contingency_elements=[{
            "name": "Largest Generator",
            "capacity_mw": largest_contingency_mw,
        }],
    )

    voltage_results = []
    for v in assessment.voltages:
        voltage_results.append({
            "zone_name": v.zone_name,
            "voltage_pu": v.voltage_pu,
            "deviation_pct": v.voltage_pct_deviation,
            "alert_level": v.alert_level.value,
        })

    contingency_results = []
    for c in assessment.contingencies:
        contingency_results.append({
            "type": c.contingency_type,
            "element": c.element_lost,
            "reserve_adequate": c.reserve_adequate,
            "frequency_nadir_hz": c.frequency_nadir_hz,
            "alert_level": c.alert_level.value,
        })

    return {
        "overall_status": assessment.overall_level.value,
        "timestamp": assessment.timestamp.isoformat(),
        "frequency": {
            "value_hz": assessment.frequency.frequency_hz,
            "deviation_hz": assessment.frequency.deviation_hz,
            "alert_level": assessment.frequency.alert_level.value,
            "requires_agc": assessment.frequency.requires_agc,
            "message": assessment.frequency.message,
        },
        "voltages": voltage_results,
        "reserves": {
            "spinning_mw": assessment.reserves.spinning_reserve_mw,
            "non_spinning_mw": assessment.reserves.non_spinning_reserve_mw,
            "total_mw": assessment.reserves.total_reserve_mw,
            "requirement_mw": assessment.reserves.reserve_requirement_mw,
            "margin_pct": assessment.reserves.reserve_margin_pct,
            "alert_level": assessment.reserves.alert_level.value,
        },
        "contingencies": contingency_results,
        "alerts": assessment.alerts,
        "recommendations": assessment.recommendations,
    }


check_stability_tool = ToolDefinition(
    name="check_stability",
    description=(
        "Check grid stability by evaluating frequency, voltage, reserves, "
        "and contingency conditions. Returns overall status with alerts "
        "and recommendations."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "frequency_hz": {
                "type": "number",
                "description": "System frequency in Hz (nominal 60)",
            },
            "voltage_pu": {
                "type": "number",
                "description": "System voltage in per-unit (nominal 1.0)",
            },
            "total_load_mw": {
                "type": "number",
                "description": "Total system load in MW",
            },
            "total_generation_mw": {
                "type": "number",
                "description": "Total available generation capacity in MW",
            },
            "spinning_reserve_mw": {
                "type": "number",
                "description": "Available spinning reserve in MW",
            },
            "non_spinning_reserve_mw": {
                "type": "number",
                "description": "Available non-spinning reserve in MW",
            },
            "largest_contingency_mw": {
                "type": "number",
                "description": "Capacity of largest single contingency in MW",
            },
            "zone_name": {
                "type": "string",
                "description": "Name of the zone to check (default: System)",
            },
        },
        "required": [],
    },
    handler=handle_check_stability,
)
