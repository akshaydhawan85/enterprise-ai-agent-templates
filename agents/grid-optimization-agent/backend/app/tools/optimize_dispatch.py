"""Tool: optimize_dispatch — Run economic dispatch optimization."""

from __future__ import annotations

from datetime import datetime, timedelta

from ..services.agent import ToolDefinition
from ..services.economic_dispatch import EconomicDispatcher, GeneratorUnit


# Default fleet for tool use (can be overridden by passing generators)
DEFAULT_FLEET = [
    GeneratorUnit(id="nuc1", name="Nuclear-1", fuel_type="nuclear", capacity_mw=1000,
                  min_output_mw=800, ramp_rate_mw_per_min=2, marginal_cost_per_mwh=10,
                  startup_cost=500000, no_load_cost_per_hr=2000, min_run_time_hrs=168,
                  min_down_time_hrs=72, vom_per_mwh=1, must_run=True, is_online=True,
                  current_output_mw=950, hours_running=2000),
    GeneratorUnit(id="coal1", name="Coal-1", fuel_type="coal", capacity_mw=600,
                  min_output_mw=200, ramp_rate_mw_per_min=5, marginal_cost_per_mwh=35,
                  startup_cost=50000, no_load_cost_per_hr=500, min_run_time_hrs=8,
                  min_down_time_hrs=8, vom_per_mwh=3, is_online=True,
                  current_output_mw=400, hours_running=100),
    GeneratorUnit(id="gascc1", name="Gas-CC-1", fuel_type="gas_cc", capacity_mw=500,
                  min_output_mw=150, ramp_rate_mw_per_min=10, marginal_cost_per_mwh=30,
                  startup_cost=20000, no_load_cost_per_hr=300, min_run_time_hrs=4,
                  min_down_time_hrs=4, vom_per_mwh=2, is_online=True,
                  current_output_mw=350, hours_running=50),
    GeneratorUnit(id="gasct1", name="Gas-CT-1", fuel_type="gas_ct", capacity_mw=200,
                  min_output_mw=50, ramp_rate_mw_per_min=20, marginal_cost_per_mwh=60,
                  startup_cost=5000, no_load_cost_per_hr=100, min_run_time_hrs=1,
                  min_down_time_hrs=1, vom_per_mwh=5),
    GeneratorUnit(id="solar1", name="Solar-Farm-1", fuel_type="solar", capacity_mw=400,
                  min_output_mw=0, ramp_rate_mw_per_min=100, marginal_cost_per_mwh=0,
                  startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                  min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                  current_output_mw=300, hours_running=6),
    GeneratorUnit(id="wind1", name="Wind-Farm-1", fuel_type="wind", capacity_mw=300,
                  min_output_mw=0, ramp_rate_mw_per_min=50, marginal_cost_per_mwh=0,
                  startup_cost=0, no_load_cost_per_hr=0, min_run_time_hrs=0,
                  min_down_time_hrs=0, vom_per_mwh=0, is_online=True,
                  current_output_mw=180, hours_running=12),
]


async def handle_optimize_dispatch(
    total_load_mw: float,
    reserve_margin_pct: float = 10.0,
    **kwargs,
) -> dict:
    """Run economic dispatch for the default fleet."""
    dispatcher = EconomicDispatcher(spinning_reserve_pct=reserve_margin_pct)
    now = datetime.utcnow()

    # Deep copy default fleet
    fleet = [
        GeneratorUnit(**{k: getattr(u, k) for k in u.__dataclass_fields__})
        for u in DEFAULT_FLEET
    ]

    solution = dispatcher.dispatch(
        units=fleet,
        total_load_mw=total_load_mw,
        period_start=now,
        period_end=now + timedelta(hours=1),
    )

    dispatch_summary = []
    for d in solution.dispatch:
        dispatch_summary.append({
            "generator": d.generator_name,
            "fuel_type": d.fuel_type,
            "status": d.status.value,
            "output_mw": d.output_mw,
            "marginal_cost": d.marginal_cost_per_mwh,
            "total_cost": d.total_cost,
        })

    return {
        "total_load_mw": solution.total_load_mw,
        "total_generation_mw": solution.total_generation_mw,
        "total_cost": solution.total_cost,
        "reserve_margin_pct": solution.reserve_margin_pct,
        "spinning_reserve_mw": solution.spinning_reserve_mw,
        "renewable_pct": solution.renewable_pct,
        "system_lambda": solution.system_lambda,
        "marginal_unit": solution.marginal_unit,
        "constraints_satisfied": solution.constraints_satisfied,
        "violations": solution.violations,
        "curtailment_mw": solution.curtailment_mw,
        "dispatch": dispatch_summary,
    }


optimize_dispatch_tool = ToolDefinition(
    name="optimize_dispatch",
    description=(
        "Run economic dispatch optimization for the generator fleet. "
        "Provide total load in MW and optional reserve margin percentage. "
        "Returns optimal dispatch schedule with costs and constraint status."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "total_load_mw": {
                "type": "number",
                "description": "Total system load to serve in MW",
            },
            "reserve_margin_pct": {
                "type": "number",
                "description": "Required spinning reserve as % of load (default 10%)",
            },
        },
        "required": ["total_load_mw"],
    },
    handler=handle_optimize_dispatch,
)
