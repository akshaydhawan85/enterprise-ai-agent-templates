"""Tool: Validate measurements against engineering specifications."""

from __future__ import annotations

import math
from typing import Any


TOOL_DEFINITION = {
    "name": "check_specifications",
    "description": (
        "Validate a set of measurements against engineering specifications (nominal, USL, LSL). "
        "Returns conformance rate, in-spec/out-of-spec counts, worst deviation, and per-measurement detail."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "measurements": {
                "type": "array",
                "items": {"type": "number"},
                "description": "List of measurement values to check",
            },
            "nominal": {"type": "number", "description": "Nominal/target dimension"},
            "usl": {"type": "number", "description": "Upper Specification Limit"},
            "lsl": {"type": "number", "description": "Lower Specification Limit"},
            "unit": {"type": "string", "description": "Unit of measurement (mm, in, etc.)", "default": "mm"},
        },
        "required": ["measurements", "nominal", "usl", "lsl"],
    },
}


def check_specifications(
    measurements: list[float],
    nominal: float,
    usl: float,
    lsl: float,
    unit: str = "mm",
) -> dict[str, Any]:
    """Validate measurements against engineering specifications.

    Args:
        measurements: List of measured values.
        nominal: Target/nominal value.
        usl: Upper Specification Limit.
        lsl: Lower Specification Limit.
        unit: Unit of measurement.

    Returns:
        Specification check results.
    """
    if not measurements:
        raise ValueError("At least one measurement is required")
    if usl <= lsl:
        raise ValueError("USL must be greater than LSL")

    tolerance = usl - lsl
    n = len(measurements)

    in_spec = 0
    out_of_spec = 0
    worst_deviation = 0.0
    worst_measurement = measurements[0]
    detail = []

    for i, m in enumerate(measurements):
        is_in = lsl <= m <= usl
        deviation = m - nominal
        abs_deviation = abs(deviation)

        if abs_deviation > abs(worst_deviation):
            worst_deviation = deviation
            worst_measurement = m

        if is_in:
            in_spec += 1
        else:
            out_of_spec += 1

        # Calculate which zone (percentage of tolerance)
        if m > usl:
            zone = "above_usl"
            margin = m - usl
        elif m < lsl:
            zone = "below_lsl"
            margin = lsl - m
        else:
            zone = "in_spec"
            margin_upper = usl - m
            margin_lower = m - lsl
            margin = min(margin_upper, margin_lower)

        detail.append({
            "index": i + 1,
            "value": round(m, 6),
            "deviation_from_nominal": round(deviation, 6),
            "in_spec": is_in,
            "zone": zone,
            "margin_to_nearest_limit": round(margin, 6),
        })

    # Statistics
    mean = sum(measurements) / n
    if n > 1:
        std_dev = math.sqrt(sum((x - mean) ** 2 for x in measurements) / (n - 1))
    else:
        std_dev = 0.0

    conformance_rate = (in_spec / n) * 100

    result = {
        "total_measurements": n,
        "in_spec_count": in_spec,
        "out_of_spec_count": out_of_spec,
        "conformance_rate": round(conformance_rate, 2),
        "specification": {
            "nominal": nominal,
            "usl": usl,
            "lsl": lsl,
            "tolerance": round(tolerance, 6),
            "unit": unit,
        },
        "statistics": {
            "mean": round(mean, 6),
            "std_dev": round(std_dev, 6),
            "min": round(min(measurements), 6),
            "max": round(max(measurements), 6),
            "range": round(max(measurements) - min(measurements), 6),
        },
        "worst_deviation": round(abs(worst_deviation), 6),
        "worst_measurement": round(worst_measurement, 6),
        "measurements_detail": detail,
        "verdict": "PASS" if out_of_spec == 0 else "FAIL",
    }

    if out_of_spec > 0:
        result["failure_details"] = (
            f"{out_of_spec} of {n} measurements out of specification. "
            f"Worst deviation: {abs(worst_deviation):.4f} {unit} "
            f"(measurement: {worst_measurement:.4f} {unit})."
        )

    return result


def check_specifications_tool(params: dict[str, Any]) -> dict[str, Any]:
    """Execute the specification check tool."""
    return check_specifications(
        measurements=params["measurements"],
        nominal=params["nominal"],
        usl=params["usl"],
        lsl=params["lsl"],
        unit=params.get("unit", "mm"),
    )
