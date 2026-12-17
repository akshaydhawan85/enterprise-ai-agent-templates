"""MCP tool handlers — thin wrappers around the core service functions.

Each handler is an async function that accepts keyword arguments matching
the tool's inputSchema and returns a dict result.
"""

from __future__ import annotations

import sys
import os

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services import (
    accuracy_tracker as at,
    demand_decomposer as dd,
    demand_sensing as ds,
    inventory_optimizer as inv,
    promotion_modeler as pm,
    statistical_forecaster as sf,
)
from app.tools.reconcile_hierarchy import reconcile_hierarchy as _reconcile
from app.tools.generate_sop_summary import generate_sop_summary as _sop


# ── Handlers ─────────────────────────────────────────────────────────────

async def handle_generate_forecast(**kwargs) -> dict:
    history = kwargs["demand_history"]
    horizon = kwargs.get("horizon", 12)
    method = kwargs.get("method", "auto")
    sp = kwargs.get("seasonal_period", 12)
    conf = kwargs.get("confidence_level", 0.95)

    method_map = {
        "sma": lambda: sf.sma(history, window=min(6, len(history)), horizon=horizon, confidence=conf),
        "ema": lambda: sf.ema(history, horizon=horizon, confidence=conf),
        "holt": lambda: sf.holt_linear(history, horizon=horizon, confidence=conf),
        "holt_winters_additive": lambda: sf.holt_winters(history, seasonal_period=sp, horizon=horizon, confidence=conf, multiplicative=False),
        "holt_winters_multiplicative": lambda: sf.holt_winters(history, seasonal_period=sp, horizon=horizon, confidence=conf, multiplicative=True),
        "croston": lambda: sf.croston(history, horizon=horizon, confidence=conf),
        "auto": lambda: sf.auto_select(history, seasonal_period=sp, horizon=horizon, confidence=conf),
    }
    result = method_map.get(method, method_map["auto"])()
    return {
        "method": result.method,
        "forecast": [round(v, 2) for v in result.values],
        "lower_bound": [round(v, 2) for v in result.lower],
        "upper_bound": [round(v, 2) for v in result.upper],
        "params": result.params,
    }


async def handle_decompose_demand(**kwargs) -> dict:
    history = kwargs["demand_history"]
    period = kwargs.get("seasonal_period", 12)
    model = kwargs.get("model_type", "auto")
    result = dd.decompose(history, period=period, model_type=model)
    return {
        "model_type": result.model_type,
        "trend_direction": result.trend_direction,
        "seasonality_strength": round(result.seasonality_strength, 3),
        "seasonal_indices": [round(v, 4) for v in result.seasonal_indices],
    }


async def handle_model_promotion(**kwargs) -> dict:
    effect = pm.assess_promotion_impact(
        baseline_demand=kwargs["baseline_demand"],
        unit_price=kwargs["unit_price"],
        promo_type=kwargs.get("promo_type", "price_discount"),
        discount_pct=kwargs.get("discount_pct", 15.0),
        duration_periods=kwargs.get("duration_periods", 1),
        category_products=kwargs.get("category_products", 5),
        related_products=kwargs.get("related_products", 3),
        repeat_count=kwargs.get("repeat_count", 1),
        shelf_life_days=kwargs.get("shelf_life_days"),
        promo_cost=kwargs.get("promo_cost", 0.0),
    )
    return {
        "lift_pct": effect.lift_pct,
        "net_incremental_units": effect.net_incremental_units,
        "net_incremental_revenue": effect.net_incremental_revenue,
        "roi": effect.roi,
    }


async def handle_optimize_inventory(**kwargs) -> dict:
    params = inv.optimize(
        demand_history=kwargs["demand_history"],
        lead_time_days=kwargs.get("lead_time_days", 14.0),
        lead_time_std_days=kwargs.get("lead_time_std_days", 3.0),
        review_period_days=kwargs.get("review_period_days", 7.0),
        service_level=kwargs.get("service_level", 0.95),
        unit_cost=kwargs.get("unit_cost", 10.0),
        ordering_cost=kwargs.get("ordering_cost", 50.0),
        holding_cost_pct=kwargs.get("holding_cost_pct", 0.25),
        on_hand=kwargs.get("on_hand", 0.0),
        in_transit=kwargs.get("in_transit", 0.0),
    )
    return {
        "safety_stock": params.safety_stock,
        "reorder_point": params.reorder_point,
        "reorder_quantity": params.reorder_quantity,
        "fill_rate": params.fill_rate,
        "total_annual_cost": params.total_annual_cost,
    }


async def handle_measure_accuracy(**kwargs) -> dict:
    report = at.generate_accuracy_report(
        product_id=kwargs.get("product_id", "unknown"),
        actual=kwargs["actual"],
        forecast=kwargs["forecast"],
    )
    return {
        "mape": report.mape,
        "wmape": report.wmape,
        "bias_pct": report.bias_pct,
        "tracking_signal": report.tracking_signal,
        "is_biased": report.is_biased,
        "bias_direction": report.bias_direction,
    }


async def handle_detect_demand_shift(**kwargs) -> dict:
    result = ds.sense_demand(
        data=kwargs["demand_history"],
        statistical_forecast=kwargs.get("statistical_forecast"),
        leading_indicators=kwargs.get("leading_indicators"),
    )
    return {
        "signal_count": len(result.signals),
        "signals": [
            {"type": s.signal_type, "severity": s.severity, "description": s.description}
            for s in result.signals
        ],
        "overall_confidence": result.overall_confidence,
    }


async def handle_reconcile_hierarchy(**kwargs) -> dict:
    return await _reconcile(**kwargs)


async def handle_generate_sop_summary(**kwargs) -> dict:
    return await _sop(**kwargs)


# ── Registries ───────────────────────────────────────────────────────────

TOOL_HANDLERS = {
    "generate_forecast": handle_generate_forecast,
    "decompose_demand": handle_decompose_demand,
    "model_promotion": handle_model_promotion,
    "optimize_inventory": handle_optimize_inventory,
    "measure_accuracy": handle_measure_accuracy,
    "detect_demand_shift": handle_detect_demand_shift,
    "reconcile_hierarchy": handle_reconcile_hierarchy,
    "generate_sop_summary": handle_generate_sop_summary,
}

# Re-use TOOL_DEF schemas from the backend tools
from app.tools.tool_registry import TOOL_DEFINITIONS

TOOL_SCHEMAS = {td["name"]: td for td in TOOL_DEFINITIONS}
