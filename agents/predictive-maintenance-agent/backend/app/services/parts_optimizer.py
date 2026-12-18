"""Spare parts inventory optimisation using EOQ, safety stock, and reorder
point calculations with criticality classification.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Optional


@dataclass
class InventoryParams:
    """Calculated inventory parameters for a spare part."""

    part_id: str
    part_number: str
    eoq: int
    safety_stock: int
    reorder_point: int
    annual_holding_cost: float
    annual_order_cost: float
    total_annual_cost: float
    service_level: float
    criticality_class: str  # "vital", "essential", "desirable"
    abc_class: str  # "A", "B", "C"


@dataclass
class PartDemand:
    """Demand characteristics for a spare part."""

    part_id: str
    part_number: str
    annual_demand: int
    demand_std_dev: float
    unit_cost: float
    order_cost: float
    holding_cost_rate: float
    lead_time_days: int
    service_level: float
    criticality: str  # "vital", "essential", "desirable"
    current_stock: int = 0


# ---------------------------------------------------------------------------
# EOQ (Economic Order Quantity)
# ---------------------------------------------------------------------------


def calculate_eoq(
    annual_demand: int,
    order_cost: float,
    holding_cost_per_unit: float,
) -> int:
    """Classic EOQ: Q* = sqrt(2 * D * S / H).

    Parameters
    ----------
    annual_demand : int
        Annual demand in units (D).
    order_cost : float
        Fixed cost per order (S).
    holding_cost_per_unit : float
        Annual holding cost per unit (H).

    Returns
    -------
    int
        Optimal order quantity, minimum 1.
    """
    if annual_demand <= 0 or order_cost <= 0 or holding_cost_per_unit <= 0:
        return 1
    eoq = math.sqrt(2 * annual_demand * order_cost / holding_cost_per_unit)
    return max(1, round(eoq))


def calculate_eoq_with_shortage(
    annual_demand: int,
    order_cost: float,
    holding_cost_per_unit: float,
    shortage_cost_per_unit: float,
) -> int:
    """EOQ with planned shortages (backorder model).

    Q* = sqrt(2DS/H) * sqrt((H+B)/B)
    """
    if any(x <= 0 for x in [annual_demand, order_cost, holding_cost_per_unit, shortage_cost_per_unit]):
        return 1
    base_eoq = math.sqrt(2 * annual_demand * order_cost / holding_cost_per_unit)
    factor = math.sqrt((holding_cost_per_unit + shortage_cost_per_unit) / shortage_cost_per_unit)
    return max(1, round(base_eoq * factor))


# ---------------------------------------------------------------------------
# Safety stock
# ---------------------------------------------------------------------------


def z_score_for_service_level(service_level: float) -> float:
    """Approximate Z-score for a given service level using rational
    approximation of the inverse normal CDF."""
    if service_level <= 0.0:
        return 0.0
    if service_level >= 1.0:
        return 4.0

    p = service_level
    if p < 0.5:
        p = 1 - p

    # Rational approximation (Abramowitz and Stegun 26.2.23)
    t = math.sqrt(-2 * math.log(1 - p))
    c0, c1, c2 = 2.515517, 0.802853, 0.010328
    d1, d2, d3 = 1.432788, 0.189269, 0.001308
    z = t - (c0 + c1 * t + c2 * t * t) / (1 + d1 * t + d2 * t * t + d3 * t * t * t)

    return round(z, 4) if service_level >= 0.5 else round(-z, 4)


def calculate_safety_stock(
    service_level: float,
    demand_std_dev: float,
    lead_time_days: int,
) -> int:
    """Safety stock: SS = Z * sigma_d * sqrt(L).

    Parameters
    ----------
    service_level : float
        Target fill rate (e.g. 0.95 for 95%).
    demand_std_dev : float
        Standard deviation of daily demand.
    lead_time_days : int
        Supplier lead time in days.

    Returns
    -------
    int
        Safety stock quantity, minimum 0.
    """
    if demand_std_dev <= 0 or lead_time_days <= 0:
        return 0
    z = z_score_for_service_level(service_level)
    ss = z * demand_std_dev * math.sqrt(lead_time_days)
    return max(0, math.ceil(ss))


def calculate_safety_stock_with_lead_time_variability(
    service_level: float,
    avg_daily_demand: float,
    demand_std_dev: float,
    avg_lead_time_days: float,
    lead_time_std_dev: float,
) -> int:
    """Safety stock with both demand and lead time variability.

    SS = Z * sqrt(L * sigma_d^2 + d_avg^2 * sigma_L^2)
    """
    if avg_lead_time_days <= 0:
        return 0
    z = z_score_for_service_level(service_level)
    variance = (avg_lead_time_days * demand_std_dev ** 2 +
                avg_daily_demand ** 2 * lead_time_std_dev ** 2)
    ss = z * math.sqrt(variance)
    return max(0, math.ceil(ss))


# ---------------------------------------------------------------------------
# Reorder point
# ---------------------------------------------------------------------------


def calculate_reorder_point(
    avg_daily_demand: float,
    lead_time_days: int,
    safety_stock: int,
) -> int:
    """Reorder point: ROP = d_avg * L + SS."""
    rop = avg_daily_demand * lead_time_days + safety_stock
    return max(0, math.ceil(rop))


# ---------------------------------------------------------------------------
# Criticality classification
# ---------------------------------------------------------------------------


def classify_ved(criticality: str) -> int:
    """VED priority score (lower = more critical)."""
    return {"vital": 1, "essential": 2, "desirable": 3}.get(criticality, 3)


def classify_abc(
    parts: list[dict],
) -> dict[str, str]:
    """ABC classification based on annual spend (unit_cost * annual_demand).

    A: top 20% by value (~80% of total spend)
    B: next 30%
    C: remaining 50%
    """
    if not parts:
        return {}

    for p in parts:
        p["annual_spend"] = p.get("unit_cost", 0) * p.get("annual_demand", 0)

    sorted_parts = sorted(parts, key=lambda p: p["annual_spend"], reverse=True)
    total_spend = sum(p["annual_spend"] for p in sorted_parts)

    result: dict[str, str] = {}
    cumulative = 0.0

    for p in sorted_parts:
        # Class by where the part's spend starts: the part that crosses 80% is still an A part
        # (using the share after adding it put a single dominant part in C)
        fraction = cumulative / total_spend if total_spend > 0 else 0
        cumulative += p["annual_spend"]
        if fraction < 0.80:
            result[p["part_id"]] = "A"
        elif fraction < 0.95:
            result[p["part_id"]] = "B"
        else:
            result[p["part_id"]] = "C"

    return result


def combined_criticality_score(ved_class: str, abc_class: str) -> int:
    """Combined VED-ABC score for prioritisation (lower = higher priority).

    Matrix:
        A   B   C
    V   1   2   3
    E   2   3   4
    D   3   4   5
    """
    ved_map = {"vital": 0, "essential": 1, "desirable": 2}
    abc_map = {"A": 0, "B": 1, "C": 2}
    return ved_map.get(ved_class, 2) + abc_map.get(abc_class, 2) + 1


# ---------------------------------------------------------------------------
# Total cost
# ---------------------------------------------------------------------------


def calculate_total_annual_cost(
    annual_demand: int,
    order_quantity: int,
    order_cost: float,
    holding_cost_per_unit: float,
) -> dict:
    """Calculate total annual inventory cost.

    TAC = (D/Q) * S + (Q/2) * H
    """
    if order_quantity <= 0:
        return {"order_cost": 0, "holding_cost": 0, "total": 0}

    annual_order_cost = (annual_demand / order_quantity) * order_cost
    annual_holding_cost = (order_quantity / 2) * holding_cost_per_unit
    total = annual_order_cost + annual_holding_cost

    return {
        "order_cost": round(annual_order_cost, 2),
        "holding_cost": round(annual_holding_cost, 2),
        "total": round(total, 2),
    }


# ---------------------------------------------------------------------------
# Stock-out risk
# ---------------------------------------------------------------------------


def calculate_stockout_risk(
    current_stock: int,
    avg_daily_demand: float,
    lead_time_days: int,
    demand_std_dev: float,
) -> dict:
    """Calculate the risk of stockout during the next lead time period."""
    demand_during_lead = avg_daily_demand * lead_time_days
    if demand_std_dev <= 0 or lead_time_days <= 0:
        return {
            "days_of_stock": current_stock / avg_daily_demand if avg_daily_demand > 0 else float("inf"),
            "stockout_probability": 0.0 if current_stock >= demand_during_lead else 1.0,
            "expected_shortage": max(0, demand_during_lead - current_stock),
        }

    demand_std_during_lead = demand_std_dev * math.sqrt(lead_time_days)
    if demand_std_during_lead == 0:
        prob = 0.0 if current_stock >= demand_during_lead else 1.0
    else:
        z = (current_stock - demand_during_lead) / demand_std_during_lead
        # Approximate normal CDF
        prob = 1.0 - _approx_normal_cdf(z)

    days_of_stock = current_stock / avg_daily_demand if avg_daily_demand > 0 else float("inf")
    expected_shortage = max(0, demand_during_lead - current_stock)

    return {
        "days_of_stock": round(days_of_stock, 1),
        "stockout_probability": round(prob, 4),
        "expected_shortage": round(expected_shortage, 1),
    }


def _approx_normal_cdf(z: float) -> float:
    """Approximate standard normal CDF."""
    if z < -6:
        return 0.0
    if z > 6:
        return 1.0
    # Horner's form approximation
    t = 1.0 / (1.0 + 0.2316419 * abs(z))
    d = 0.3989422802 * math.exp(-z * z / 2)
    p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))))
    return 1 - p if z > 0 else p


# ---------------------------------------------------------------------------
# Obsolescence risk
# ---------------------------------------------------------------------------


def assess_obsolescence_risk(
    equipment_age_years: float,
    expected_life_years: float,
    part_availability: str = "available",  # "available", "limited", "discontinued"
    last_demand_months_ago: int = 0,
) -> dict:
    """Assess obsolescence risk for a spare part."""
    risk_score = 0.0

    # Age factor
    age_ratio = equipment_age_years / expected_life_years if expected_life_years > 0 else 1.0
    risk_score += min(40, age_ratio * 30)

    # Availability factor
    avail_scores = {"available": 0, "limited": 25, "discontinued": 50}
    risk_score += avail_scores.get(part_availability, 0)

    # Demand recency factor
    if last_demand_months_ago > 24:
        risk_score += 20
    elif last_demand_months_ago > 12:
        risk_score += 10

    risk_level = "low" if risk_score < 30 else "medium" if risk_score < 60 else "high"

    return {
        "risk_score": round(min(100, risk_score), 2),
        "risk_level": risk_level,
        "recommendation": (
            "Monitor" if risk_level == "low"
            else "Source alternatives" if risk_level == "medium"
            else "Urgently procure or find substitute"
        ),
    }


# ---------------------------------------------------------------------------
# Full optimization pipeline
# ---------------------------------------------------------------------------


def optimize_inventory(demand: PartDemand) -> InventoryParams:
    """Full inventory optimisation for a single spare part."""
    holding_cost_per_unit = demand.unit_cost * demand.holding_cost_rate
    eoq = calculate_eoq(demand.annual_demand, demand.order_cost, holding_cost_per_unit)

    avg_daily_demand = demand.annual_demand / 365.0
    safety = calculate_safety_stock(demand.service_level, demand.demand_std_dev, demand.lead_time_days)
    rop = calculate_reorder_point(avg_daily_demand, demand.lead_time_days, safety)

    costs = calculate_total_annual_cost(demand.annual_demand, eoq, demand.order_cost, holding_cost_per_unit)

    abc_class = "A" if demand.unit_cost * demand.annual_demand > 10000 else "B" if demand.unit_cost * demand.annual_demand > 1000 else "C"

    return InventoryParams(
        part_id=demand.part_id,
        part_number=demand.part_number,
        eoq=eoq,
        safety_stock=safety,
        reorder_point=rop,
        annual_holding_cost=costs["holding_cost"],
        annual_order_cost=costs["order_cost"],
        total_annual_cost=costs["total"],
        service_level=demand.service_level,
        criticality_class=demand.criticality,
        abc_class=abc_class,
    )


def check_reorder_needed(
    current_stock: int,
    reorder_point: int,
    pending_orders: int = 0,
) -> dict:
    """Check if a reorder is needed for a part."""
    effective_stock = current_stock + pending_orders
    needs_reorder = effective_stock <= reorder_point
    urgency = "none"
    if needs_reorder:
        if current_stock == 0:
            urgency = "emergency"
        elif current_stock <= reorder_point * 0.5:
            urgency = "high"
        else:
            urgency = "normal"

    return {
        "needs_reorder": needs_reorder,
        "current_stock": current_stock,
        "reorder_point": reorder_point,
        "pending_orders": pending_orders,
        "effective_stock": effective_stock,
        "urgency": urgency,
    }
