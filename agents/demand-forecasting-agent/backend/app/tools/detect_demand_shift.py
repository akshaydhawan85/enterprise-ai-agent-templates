"""Tool: detect_demand_shift — detect structural shifts in demand patterns."""

from __future__ import annotations

from ..services import demand_sensing as ds


async def detect_demand_shift(
    demand_history: list[float],
    statistical_forecast: list[float] | None = None,
    leading_indicators: dict[str, list[float]] | None = None,
) -> dict:
    """Detect structural breaks, regime changes, outliers, and trend shifts."""
    result = ds.sense_demand(
        data=demand_history,
        statistical_forecast=statistical_forecast,
        leading_indicators=leading_indicators,
    )

    signals = []
    for s in result.signals:
        signals.append({
            "signal_type": s.signal_type,
            "period_index": s.period_index,
            "severity": s.severity,
            "description": s.description,
            "recommended_action": s.recommended_action,
            "confidence": s.confidence,
        })

    return {
        "signals": signals,
        "signal_count": len(signals),
        "adjusted_forecast": [round(v, 2) for v in result.adjusted_forecast] if result.adjusted_forecast else None,
        "overall_confidence": result.overall_confidence,
    }


TOOL_DEF = {
    "name": "detect_demand_shift",
    "description": "Detect structural breaks, regime changes, outliers, trend shifts, and end-of-life patterns in demand data. Optionally adjusts the forecast based on detected signals.",
    "parameters": {
        "type": "object",
        "properties": {
            "demand_history": {"type": "array", "items": {"type": "number"}, "description": "Historical demand values"},
            "statistical_forecast": {"type": "array", "items": {"type": "number"}, "description": "Optional statistical forecast to adjust"},
            "leading_indicators": {
                "type": "object",
                "additionalProperties": {"type": "array", "items": {"type": "number"}},
                "description": "Optional dict of indicator_name -> values",
            },
        },
        "required": ["demand_history"],
    },
}
