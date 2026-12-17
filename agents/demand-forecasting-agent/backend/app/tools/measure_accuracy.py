"""Tool: measure_accuracy — calculate forecast accuracy metrics."""

from __future__ import annotations

from ..services import accuracy_tracker as at


async def measure_accuracy(
    actual: list[float],
    forecast: list[float],
    product_id: str = "unknown",
    bias_threshold: float = 10.0,
    tracking_signal_limit: float = 4.0,
) -> dict:
    """Calculate comprehensive forecast accuracy metrics."""
    report = at.generate_accuracy_report(
        product_id=product_id,
        actual=actual,
        forecast=forecast,
        bias_threshold=bias_threshold,
        tracking_signal_limit=tracking_signal_limit,
    )
    outliers = at.detect_outliers(actual, forecast)

    return {
        "product_id": report.product_id,
        "periods_evaluated": report.periods_evaluated,
        "mape": report.mape,
        "wmape": report.wmape,
        "bias_pct": report.bias_pct,
        "tracking_signal": report.tracking_signal,
        "mad": report.mad,
        "rmse": report.rmse,
        "forecast_value_added": report.forecast_value_added,
        "is_biased": report.is_biased,
        "bias_direction": report.bias_direction,
        "outliers": outliers,
    }


TOOL_DEF = {
    "name": "measure_accuracy",
    "description": "Calculate forecast accuracy metrics: MAPE, WMAPE, bias, tracking signal, MAD, RMSE, and forecast value added. Also detects outlier periods.",
    "parameters": {
        "type": "object",
        "properties": {
            "actual": {"type": "array", "items": {"type": "number"}, "description": "Actual demand values"},
            "forecast": {"type": "array", "items": {"type": "number"}, "description": "Forecasted demand values"},
            "product_id": {"type": "string", "default": "unknown"},
            "bias_threshold": {"type": "number", "default": 10.0},
            "tracking_signal_limit": {"type": "number", "default": 4.0},
        },
        "required": ["actual", "forecast"],
    },
}
