"""Promotional impact modeling.

Calculates baseline demand, promotional lift, cannibalization,
halo effects, post-promotion dip, and diminishing returns for
repeat promotions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PromotionEffect:
    """Result of promotional impact analysis."""

    baseline_demand: float
    promoted_demand: float
    lift_pct: float
    lift_units: float
    cannibalization_pct: float
    cannibalization_units: float
    halo_pct: float
    halo_units: float
    post_promo_dip_pct: float
    post_promo_dip_units: float
    net_incremental_units: float
    net_incremental_revenue: float
    roi: float  # incremental revenue / promo cost
    diminishing_factor: float  # 1.0 for first promo, decays


@dataclass
class PromoHistory:
    """Historical promotion performance record."""

    promo_type: str
    discount_pct: float
    lift_pct: float
    duration_days: int
    recency_rank: int  # 1 = most recent


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


# ── Baseline Estimation ─────────────────────────────────────────────────

def estimate_baseline(
    demand_history: list[float],
    is_promo: list[bool],
) -> float:
    """Estimate baseline demand from non-promotional periods.

    Parameters
    ----------
    demand_history : list[float]
        Historical demand values per period.
    is_promo : list[bool]
        Whether each period had active promotions.
    """
    if len(demand_history) != len(is_promo):
        raise ValueError("demand_history and is_promo must have the same length")

    non_promo = [d for d, p in zip(demand_history, is_promo) if not p]
    if not non_promo:
        # Fall back: use median of all demand as rough baseline
        sorted_d = sorted(demand_history)
        mid = len(sorted_d) // 2
        return sorted_d[mid] if sorted_d else 0.0

    # Trimmed mean (remove top/bottom 10%) to reduce outlier influence
    sorted_np = sorted(non_promo)
    trim = max(1, len(sorted_np) // 10)
    trimmed = sorted_np[trim: -trim] if len(sorted_np) > 2 * trim else sorted_np
    return _mean(trimmed)


# ── Lift Calculation ─────────────────────────────────────────────────────

def calculate_lift(
    promo_demand: float,
    baseline_demand: float,
) -> float:
    """Return promotional lift as a percentage.

    lift% = (promo_demand - baseline) / baseline * 100
    """
    if baseline_demand <= 0:
        return 0.0
    return (promo_demand - baseline_demand) / baseline_demand * 100.0


def estimate_lift_by_type(
    promo_type: str,
    discount_pct: float,
    history: list[PromoHistory] | None = None,
) -> float:
    """Estimate expected lift % for a promotion based on type and discount.

    Uses historical data if available, otherwise heuristic elasticity curves.
    """
    if history:
        # Filter similar promos
        similar = [h for h in history if h.promo_type == promo_type]
        if similar:
            # Weight recent promos more heavily
            weights = [1.0 / h.recency_rank for h in similar]
            total_w = sum(weights)
            return sum(h.lift_pct * w for h, w in zip(similar, weights)) / total_w

    # Heuristic elasticity by promo type
    base_elasticity = {
        "price_discount": 2.5,  # 1% discount -> 2.5% lift
        "bogo": 3.0,
        "display": 1.8,
        "feature_ad": 1.5,
        "bundling": 2.0,
    }

    elasticity = base_elasticity.get(promo_type, 2.0)

    # Diminishing returns on deep discounts
    effective_discount = discount_pct * (1 - 0.3 * discount_pct / 100.0)
    return elasticity * effective_discount


# ── Cannibalization ──────────────────────────────────────────────────────

def estimate_cannibalization(
    promo_type: str,
    category_products: int,
    same_brand: bool = True,
    discount_pct: float = 0.0,
) -> float:
    """Estimate cannibalization % — the portion of lift stolen from other products.

    Returns a percentage (0-100) of promotional lift that is cannibalized.
    """
    # More products in category -> higher cannibalization
    category_factor = min(0.5, 0.05 * category_products)

    # Same-brand products cannibalize less than competitors
    brand_factor = 0.8 if same_brand else 1.0

    # Deeper discounts attract more switchers -> more cannibalization
    discount_factor = 1.0 + 0.5 * discount_pct / 100.0

    # Base cannibalization by type
    base = {
        "price_discount": 15.0,
        "bogo": 20.0,
        "display": 8.0,
        "feature_ad": 10.0,
        "bundling": 5.0,
    }

    cannib = base.get(promo_type, 12.0) * category_factor * brand_factor * discount_factor
    return min(60.0, cannib)  # Cap at 60%


# ── Halo Effect ──────────────────────────────────────────────────────────

def estimate_halo(
    promo_type: str,
    related_products: int,
    brand_strength: float = 0.5,  # 0-1
) -> float:
    """Estimate halo effect % — positive spillover to related products.

    Returns a percentage of baseline demand increase for related items.
    """
    # Display and feature ads create more store traffic -> more halo
    type_factor = {
        "price_discount": 0.5,
        "bogo": 0.6,
        "display": 1.5,
        "feature_ad": 1.2,
        "bundling": 0.8,
    }

    base_halo = 3.0 * type_factor.get(promo_type, 0.8)
    related_factor = math.log1p(related_products) * 0.5
    return base_halo * (0.5 + brand_strength) * (1 + related_factor)


# ── Post-Promotion Dip ──────────────────────────────────────────────────

def estimate_post_promo_dip(
    promo_type: str,
    lift_pct: float,
    product_shelf_life_days: int | None = None,
    is_stockpilable: bool = True,
) -> float:
    """Estimate post-promotion dip as % of lift.

    Represents the pull-forward effect: customers stock up during promo
    and buy less afterward.
    """
    if not is_stockpilable or (product_shelf_life_days and product_shelf_life_days < 30):
        # Perishable or non-stockpilable → minimal dip
        return min(5.0, lift_pct * 0.05)

    # Dip is typically 20-50% of the lift for stockpilable goods
    type_dip_factor = {
        "price_discount": 0.35,
        "bogo": 0.45,
        "display": 0.15,
        "feature_ad": 0.20,
        "bundling": 0.25,
    }

    factor = type_dip_factor.get(promo_type, 0.30)
    return lift_pct * factor


# ── Diminishing Returns ─────────────────────────────────────────────────

def diminishing_returns_factor(
    repeat_count: int,
    decay_rate: float = 0.15,
) -> float:
    """Returns a multiplier (0-1) that reduces lift for repeat promotions.

    First promotion has factor=1.0, subsequent ones decay exponentially.
    """
    if repeat_count <= 1:
        return 1.0
    return math.exp(-decay_rate * (repeat_count - 1))


# ── Full Impact Assessment ───────────────────────────────────────────────

def assess_promotion_impact(
    baseline_demand: float,
    unit_price: float,
    promo_type: str,
    discount_pct: float,
    duration_periods: int = 1,
    category_products: int = 5,
    related_products: int = 3,
    repeat_count: int = 1,
    shelf_life_days: int | None = None,
    promo_cost: float = 0.0,
    history: list[PromoHistory] | None = None,
) -> PromotionEffect:
    """Complete promotional impact assessment."""
    # Lift
    raw_lift_pct = estimate_lift_by_type(promo_type, discount_pct, history)
    dim_factor = diminishing_returns_factor(repeat_count)
    adjusted_lift_pct = raw_lift_pct * dim_factor

    lift_units = baseline_demand * adjusted_lift_pct / 100.0 * duration_periods
    promoted_demand = baseline_demand + lift_units / duration_periods

    # Cannibalization
    cannib_pct = estimate_cannibalization(promo_type, category_products, discount_pct=discount_pct)
    cannib_units = lift_units * cannib_pct / 100.0

    # Halo
    halo_pct = estimate_halo(promo_type, related_products)
    halo_units = baseline_demand * halo_pct / 100.0 * duration_periods

    # Post-promo dip
    is_stockpilable = shelf_life_days is None or shelf_life_days > 30
    dip_pct = estimate_post_promo_dip(promo_type, adjusted_lift_pct, shelf_life_days, is_stockpilable)
    dip_units = baseline_demand * dip_pct / 100.0

    # Net incremental
    net_units = lift_units - cannib_units + halo_units - dip_units
    promo_price = unit_price * (1 - discount_pct / 100.0)
    net_revenue = net_units * promo_price

    # ROI
    total_cost = promo_cost if promo_cost > 0 else (discount_pct / 100.0 * unit_price * promoted_demand * duration_periods)
    roi = net_revenue / total_cost if total_cost > 0 else 0.0

    return PromotionEffect(
        baseline_demand=baseline_demand,
        promoted_demand=promoted_demand,
        lift_pct=round(adjusted_lift_pct, 2),
        lift_units=round(lift_units, 1),
        cannibalization_pct=round(cannib_pct, 2),
        cannibalization_units=round(cannib_units, 1),
        halo_pct=round(halo_pct, 2),
        halo_units=round(halo_units, 1),
        post_promo_dip_pct=round(dip_pct, 2),
        post_promo_dip_units=round(dip_units, 1),
        net_incremental_units=round(net_units, 1),
        net_incremental_revenue=round(net_revenue, 2),
        roi=round(roi, 3),
        diminishing_factor=round(dim_factor, 4),
    )
