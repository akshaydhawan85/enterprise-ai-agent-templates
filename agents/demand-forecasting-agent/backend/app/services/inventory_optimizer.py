"""Inventory optimisation: safety stock, reorder point, EOQ, service levels, ABC-XYZ."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class InventoryParams:
    """Optimised inventory parameters for a single product."""

    safety_stock: float
    reorder_point: float
    reorder_quantity: float  # EOQ or policy order quantity
    days_of_supply: float
    cycle_service_level: float
    fill_rate: float
    abc_class: str  # A, B, C
    xyz_class: str  # X, Y, Z
    annual_holding_cost: float
    annual_ordering_cost: float
    total_annual_cost: float


# ── Lookup helpers ───────────────────────────────────────────────────────

_Z_TABLE: dict[float, float] = {
    0.50: 0.000, 0.60: 0.253, 0.70: 0.524, 0.75: 0.674,
    0.80: 0.842, 0.85: 1.036, 0.90: 1.282, 0.92: 1.405,
    0.95: 1.645, 0.96: 1.751, 0.97: 1.881, 0.98: 2.054,
    0.99: 2.326, 0.995: 2.576, 0.999: 3.090, 0.9999: 3.719,
}


def z_score(service_level: float) -> float:
    """Approximate z-score for a given cycle service level."""
    if service_level <= 0.5:
        return 0.0
    if service_level >= 0.9999:
        return 3.719
    # Find two nearest keys and interpolate linearly
    keys = sorted(_Z_TABLE.keys())
    for i in range(len(keys) - 1):
        if keys[i] <= service_level <= keys[i + 1]:
            lo, hi = keys[i], keys[i + 1]
            frac = (service_level - lo) / (hi - lo)
            return _Z_TABLE[lo] + frac * (_Z_TABLE[hi] - _Z_TABLE[lo])
    return _Z_TABLE[keys[-1]]


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


# ── Safety Stock ─────────────────────────────────────────────────────────

def safety_stock_simple(
    demand_std: float,
    lead_time_days: float,
    review_period_days: float,
    service_level: float = 0.95,
) -> float:
    """SS = Z * sigma_d * sqrt(LT + RP) — constant lead time, variable demand."""
    z = z_score(service_level)
    return z * demand_std * math.sqrt((lead_time_days + review_period_days) / 30.0)


def safety_stock_variable(
    avg_demand: float,
    demand_std: float,
    avg_lead_time_days: float,
    lead_time_std_days: float,
    service_level: float = 0.95,
) -> float:
    """SS = Z * sqrt(LT*sigma_d^2 + d_bar^2 * sigma_LT^2) — variable demand AND lead time."""
    z = z_score(service_level)
    lt = avg_lead_time_days / 30.0  # convert to same unit as demand (monthly)
    lt_std = lead_time_std_days / 30.0
    variance = lt * demand_std ** 2 + avg_demand ** 2 * lt_std ** 2
    return z * math.sqrt(max(0.0, variance))


# ── Reorder Point ────────────────────────────────────────────────────────

def reorder_point(
    avg_demand_per_day: float,
    lead_time_days: float,
    safety_stock_qty: float,
) -> float:
    """ROP = avg_daily_demand * LT + SS."""
    return avg_demand_per_day * lead_time_days + safety_stock_qty


# ── Economic Order Quantity ──────────────────────────────────────────────

def eoq(
    annual_demand: float,
    ordering_cost: float,
    holding_cost_per_unit: float,
) -> float:
    """Q* = sqrt(2*D*S / H) — classic EOQ model."""
    if holding_cost_per_unit <= 0 or annual_demand <= 0:
        return 0.0
    return math.sqrt(2 * annual_demand * ordering_cost / holding_cost_per_unit)


# ── Service Level Calculations ───────────────────────────────────────────

def fill_rate(
    safety_stock_qty: float,
    demand_std: float,
    order_quantity: float,
) -> float:
    """Approximate fill rate (fraction of demand served from stock).

    FR = 1 - (sigma_d * L(z)) / Q
    where L(z) is the standard normal loss function.
    """
    if order_quantity <= 0 or demand_std <= 0:
        return 1.0

    z = safety_stock_qty / demand_std if demand_std > 0 else 0.0

    # Approximate loss function: L(z) = phi(z) - z*(1-Phi(z))
    # Using simplified approximation
    phi = math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)
    # Phi approximation using logistic function
    big_phi = 1.0 / (1.0 + math.exp(-1.7 * z - 0.7 * z ** 3 / 6))
    loss = phi - z * (1 - big_phi)

    fr = 1.0 - (demand_std * max(0.0, loss)) / order_quantity
    return max(0.0, min(1.0, fr))


def days_of_supply(
    on_hand: float,
    in_transit: float,
    avg_demand_per_day: float,
) -> float:
    """Days of supply = (on_hand + in_transit) / avg_daily_demand."""
    if avg_demand_per_day <= 0:
        return float("inf")
    return (on_hand + in_transit) / avg_demand_per_day


# ── ABC-XYZ Classification ──────────────────────────────────────────────

def classify_abc(
    products: list[dict],
    value_key: str = "annual_revenue",
) -> dict[str, str]:
    """Classify products into ABC by revenue contribution.

    A = top 80%, B = next 15%, C = bottom 5%.
    Returns dict[product_id -> "A"|"B"|"C"].
    """
    sorted_products = sorted(products, key=lambda p: p[value_key], reverse=True)
    total = sum(p[value_key] for p in sorted_products)
    if total == 0:
        return {p["id"]: "C" for p in sorted_products}

    result = {}
    cumulative = 0.0
    for p in sorted_products:
        cumulative += p[value_key]
        pct = cumulative / total
        if pct <= 0.80:
            result[p["id"]] = "A"
        elif pct <= 0.95:
            result[p["id"]] = "B"
        else:
            result[p["id"]] = "C"

    return result


def classify_xyz(
    products: list[dict],
    demand_key: str = "demand_history",
) -> dict[str, str]:
    """Classify products by demand variability (coefficient of variation).

    X: CV < 0.5 (stable), Y: 0.5 <= CV < 1.0 (variable), Z: CV >= 1.0 (erratic).
    Returns dict[product_id -> "X"|"Y"|"Z"].
    """
    result = {}
    for p in products:
        history = p[demand_key]
        if not history or len(history) < 2:
            result[p["id"]] = "Z"
            continue
        avg = _mean(history)
        if avg == 0:
            result[p["id"]] = "Z"
            continue
        cv = _std(history) / avg
        if cv < 0.5:
            result[p["id"]] = "X"
        elif cv < 1.0:
            result[p["id"]] = "Y"
        else:
            result[p["id"]] = "Z"

    return result


# ── Total Cost Calculation ───────────────────────────────────────────────

def total_annual_cost(
    annual_demand: float,
    order_quantity: float,
    ordering_cost: float,
    unit_cost: float,
    holding_cost_pct: float = 0.25,
    safety_stock_qty: float = 0.0,
) -> tuple[float, float, float]:
    """Return (holding_cost, ordering_cost, total_cost) per year."""
    if order_quantity <= 0:
        return 0.0, 0.0, 0.0

    h = unit_cost * holding_cost_pct
    avg_inventory = order_quantity / 2 + safety_stock_qty
    annual_holding = avg_inventory * h
    annual_ordering = (annual_demand / order_quantity) * ordering_cost
    return round(annual_holding, 2), round(annual_ordering, 2), round(annual_holding + annual_ordering, 2)


# ── Full Optimization ───────────────────────────────────────────────────

def optimize(
    demand_history: list[float],
    lead_time_days: float = 14.0,
    lead_time_std_days: float = 3.0,
    review_period_days: float = 7.0,
    service_level: float = 0.95,
    unit_cost: float = 10.0,
    ordering_cost: float = 50.0,
    holding_cost_pct: float = 0.25,
    on_hand: float = 0.0,
    in_transit: float = 0.0,
) -> InventoryParams:
    """Full inventory optimization for a single product."""
    if not demand_history or len(demand_history) < 2:
        raise ValueError("Need at least 2 periods of demand history")

    avg_demand = _mean(demand_history)
    demand_std_val = _std(demand_history)
    annual_demand = avg_demand * 12  # assuming monthly periods

    # Safety stock with variable lead time
    ss = safety_stock_variable(
        avg_demand=avg_demand,
        demand_std=demand_std_val,
        avg_lead_time_days=lead_time_days,
        lead_time_std_days=lead_time_std_days,
        service_level=service_level,
    )

    # EOQ
    h_per_unit = unit_cost * holding_cost_pct
    order_qty = eoq(annual_demand, ordering_cost, h_per_unit) if h_per_unit > 0 else avg_demand
    order_qty = max(1.0, order_qty)

    # Reorder point
    avg_daily = avg_demand / 30.0  # monthly -> daily
    rop = reorder_point(avg_daily, lead_time_days, ss)

    # Fill rate
    fr = fill_rate(ss, demand_std_val, order_qty)

    # Days of supply
    dos = days_of_supply(on_hand, in_transit, avg_daily) if avg_daily > 0 else 0.0

    # ABC/XYZ (single product – simplified)
    cv = demand_std_val / avg_demand if avg_demand > 0 else 999.0
    xyz = "X" if cv < 0.5 else ("Y" if cv < 1.0 else "Z")
    # ABC needs portfolio context – default to "B" for single product
    abc = "B"

    # Costs
    annual_holding, annual_ordering, total_cost = total_annual_cost(
        annual_demand, order_qty, ordering_cost, unit_cost, holding_cost_pct, ss
    )

    return InventoryParams(
        safety_stock=round(ss, 1),
        reorder_point=round(rop, 1),
        reorder_quantity=round(order_qty, 1),
        days_of_supply=round(dos, 1),
        cycle_service_level=service_level,
        fill_rate=round(fr, 4),
        abc_class=abc,
        xyz_class=xyz,
        annual_holding_cost=annual_holding,
        annual_ordering_cost=annual_ordering,
        total_annual_cost=total_cost,
    )
