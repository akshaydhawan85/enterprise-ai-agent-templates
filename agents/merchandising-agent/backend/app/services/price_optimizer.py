"""Price optimization service — elasticity, competitive pricing, zone pricing, promo pricing."""

from __future__ import annotations

import logging
import math
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, PriceRule

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Price elasticity calculation
# ---------------------------------------------------------------------------


def estimate_own_elasticity(
    price_quantity_pairs: list[tuple[float, float]],
) -> dict[str, Any]:
    """Estimate own-price elasticity from historical price-quantity observations.

    Uses the midpoint (arc) elasticity formula between consecutive observations:
      E = (ΔQ / avg_Q) / (ΔP / avg_P)

    Returns the average elasticity across all pairs and classification.
    """
    if len(price_quantity_pairs) < 2:
        return {
            "elasticity": -1.0,
            "category": "assumed_elastic",
            "confidence": 0.1,
            "data_points": len(price_quantity_pairs),
        }

    elasticities = []
    for i in range(1, len(price_quantity_pairs)):
        p1, q1 = price_quantity_pairs[i - 1]
        p2, q2 = price_quantity_pairs[i]

        delta_q = q2 - q1
        delta_p = p2 - p1
        avg_q = (q1 + q2) / 2
        avg_p = (p1 + p2) / 2

        if avg_q == 0 or avg_p == 0 or delta_p == 0:
            continue

        e = (delta_q / avg_q) / (delta_p / avg_p)
        elasticities.append(e)

    if not elasticities:
        return {
            "elasticity": -1.0,
            "category": "assumed_elastic",
            "confidence": 0.2,
            "data_points": len(price_quantity_pairs),
        }

    avg_e = sum(elasticities) / len(elasticities)
    abs_e = abs(avg_e)

    if abs_e < 0.5:
        category = "highly_inelastic"
    elif abs_e < 1.0:
        category = "inelastic"
    elif abs_e < 1.5:
        category = "elastic"
    else:
        category = "highly_elastic"

    # Confidence based on number of data points and consistency
    std_dev = (sum((e - avg_e) ** 2 for e in elasticities) / len(elasticities)) ** 0.5
    cv = std_dev / abs(avg_e) if avg_e != 0 else 1.0
    confidence = min(1.0, max(0.1, 1.0 - cv * 0.5)) * min(1.0, len(elasticities) / 10)

    return {
        "elasticity": round(avg_e, 4),
        "abs_elasticity": round(abs_e, 4),
        "category": category,
        "confidence": round(confidence, 3),
        "data_points": len(price_quantity_pairs),
        "std_dev": round(std_dev, 4),
    }


def estimate_cross_elasticity(
    product_a_qty: list[float],
    product_b_price: list[float],
) -> dict[str, Any]:
    """Estimate cross-price elasticity between two products.

    Cross elasticity = (% change in demand A) / (% change in price B)
    - Positive = substitutes (B price up -> A demand up)
    - Negative = complements (B price up -> A demand down)
    """
    if len(product_a_qty) < 2 or len(product_b_price) < 2:
        return {"cross_elasticity": 0.0, "relationship": "unknown", "confidence": 0.0}

    n = min(len(product_a_qty), len(product_b_price))
    elasticities = []
    for i in range(1, n):
        dq = product_a_qty[i] - product_a_qty[i - 1]
        dp = product_b_price[i] - product_b_price[i - 1]
        avg_q = (product_a_qty[i] + product_a_qty[i - 1]) / 2
        avg_p = (product_b_price[i] + product_b_price[i - 1]) / 2

        if avg_q == 0 or avg_p == 0 or dp == 0:
            continue
        elasticities.append((dq / avg_q) / (dp / avg_p))

    if not elasticities:
        return {"cross_elasticity": 0.0, "relationship": "independent", "confidence": 0.1}

    avg = sum(elasticities) / len(elasticities)

    if avg > 0.1:
        relationship = "substitute"
    elif avg < -0.1:
        relationship = "complement"
    else:
        relationship = "independent"

    return {
        "cross_elasticity": round(avg, 4),
        "relationship": relationship,
        "confidence": round(min(1.0, len(elasticities) / 8), 2),
    }


# ---------------------------------------------------------------------------
# Competitive price index
# ---------------------------------------------------------------------------


def competitive_price_index(
    our_price: float,
    competitor_prices: list[dict[str, float]],
) -> dict[str, Any]:
    """Calculate competitive price index relative to competitors.

    Index = our_price / avg_competitor_price * 100
    - 100 = at parity
    - < 100 = we are cheaper
    - > 100 = we are more expensive
    """
    if not competitor_prices:
        return {"index": 100.0, "position": "no_data", "competitors": []}

    comp_values = []
    comp_details = []
    for comp in competitor_prices:
        for name, price in comp.items():
            if price > 0:
                comp_values.append(price)
                index_to_comp = round(our_price / price * 100, 1)
                comp_details.append({
                    "competitor": name,
                    "price": price,
                    "our_index": index_to_comp,
                })

    if not comp_values:
        return {"index": 100.0, "position": "no_data", "competitors": []}

    avg_comp = sum(comp_values) / len(comp_values)
    index = our_price / avg_comp * 100

    if index < 95:
        position = "price_leader"
    elif index < 100:
        position = "slightly_below"
    elif index < 105:
        position = "at_parity"
    elif index < 110:
        position = "slightly_above"
    else:
        position = "premium_priced"

    return {
        "index": round(index, 1),
        "position": position,
        "our_price": our_price,
        "avg_competitor_price": round(avg_comp, 2),
        "competitors": comp_details,
    }


# ---------------------------------------------------------------------------
# Optimal price calculation
# ---------------------------------------------------------------------------


def calculate_optimal_price(
    current_price: float,
    unit_cost: float,
    elasticity: float,
    is_kvi: bool = False,
    competitive_index: float = 100.0,
    target_margin_pct: Optional[float] = None,
) -> dict[str, Any]:
    """Calculate the revenue-maximizing price given elasticity constraints.

    For elastic products (|E| > 1): price reduction increases revenue.
    For inelastic products (|E| < 1): price increase increases revenue.

    Constraints:
    - KVI items must stay within 2% of current price (price-sensitive items).
    - Price must maintain positive margin (above unit_cost).
    - Competitive index must stay within acceptable range.
    - Target margin is a soft constraint.
    """
    abs_e = abs(elasticity) if elasticity != 0 else 1.0

    # Revenue-maximizing price: P* = unit_cost * |E| / (|E| - 1) for |E| > 1
    if abs_e > 1.01:
        theoretic_optimal = unit_cost * abs_e / (abs_e - 1)
    else:
        # Inelastic: revenue increases with price, constrained by competitive position
        theoretic_optimal = current_price * 1.05

    # Floor: maintain positive margin
    min_price = unit_cost * 1.05  # minimum 5% margin
    if target_margin_pct:
        min_price = max(min_price, unit_cost / (1 - target_margin_pct / 100))

    optimal = max(theoretic_optimal, min_price)

    # KVI constraint: don't move more than 2%
    if is_kvi:
        max_change = current_price * 0.02
        optimal = max(current_price - max_change, min(optimal, current_price + max_change))

    # Competitive constraint: don't go above 110 index unless premium positioning
    if competitive_index > 105:
        optimal = min(optimal, current_price * 1.02)

    # Round to nearest .X9 or .X5 for psychological pricing
    cents = optimal % 1
    if cents < 0.25:
        optimal = math.floor(optimal) + 0.19
    elif cents < 0.75:
        optimal = math.floor(optimal) + 0.49
    else:
        optimal = math.floor(optimal) + 0.99

    optimal = max(optimal, min_price)

    # Calculate expected impact
    pct_price_change = (optimal - current_price) / current_price * 100 if current_price > 0 else 0
    pct_volume_change = pct_price_change * elasticity  # negative elasticity means volume moves opposite to price
    new_margin_pct = (optimal - unit_cost) / optimal * 100 if optimal > 0 else 0

    # Revenue impact
    current_revenue_index = current_price * 100  # baseline 100 units
    new_units = 100 * (1 + pct_volume_change / 100)
    new_revenue_index = optimal * new_units
    pct_revenue_change = (new_revenue_index - current_revenue_index) / current_revenue_index * 100

    # Determine price tier
    if optimal > current_price * 1.2:
        price_tier = "best"
    elif optimal > current_price * 0.9:
        price_tier = "better"
    else:
        price_tier = "good"

    return {
        "current_price": current_price,
        "optimized_price": round(optimal, 2),
        "unit_cost": unit_cost,
        "new_margin_pct": round(new_margin_pct, 1),
        "price_change_pct": round(pct_price_change, 2),
        "expected_volume_change_pct": round(pct_volume_change, 2),
        "expected_revenue_change_pct": round(pct_revenue_change, 2),
        "price_tier": price_tier,
        "is_kvi": is_kvi,
        "elasticity_used": elasticity,
    }


# ---------------------------------------------------------------------------
# Promotional price recommendation
# ---------------------------------------------------------------------------


def recommend_promo_price(
    regular_price: float,
    unit_cost: float,
    elasticity: float,
    promo_depth_range: tuple[float, float] = (0.10, 0.30),
) -> dict[str, Any]:
    """Recommend an optimal promotional price (TPR — temporary price reduction).

    Evaluates multiple depth levels and picks the one maximizing incremental profit.
    """
    best_option = None
    best_incremental_profit = -float("inf")
    options = []

    for depth in [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
        if depth < promo_depth_range[0] or depth > promo_depth_range[1]:
            continue

        promo_price = round(regular_price * (1 - depth), 2)
        pct_price_change = -depth * 100

        # Volume uplift from elasticity
        pct_volume_change = pct_price_change * elasticity
        uplift_multiplier = 1 + pct_volume_change / 100

        # Assume weekly baseline of 100 units for comparison
        base_units = 100
        promo_units = base_units * uplift_multiplier
        incremental_units = promo_units - base_units

        regular_profit = (regular_price - unit_cost) * base_units
        promo_profit = (promo_price - unit_cost) * promo_units
        incremental_profit = promo_profit - regular_profit

        option = {
            "depth_pct": round(depth * 100, 0),
            "promo_price": promo_price,
            "volume_uplift_pct": round(pct_volume_change, 1),
            "incremental_units": round(incremental_units, 0),
            "incremental_profit": round(incremental_profit, 2),
            "promo_margin_pct": round((promo_price - unit_cost) / promo_price * 100, 1) if promo_price > 0 else 0,
        }
        options.append(option)

        if incremental_profit > best_incremental_profit:
            best_incremental_profit = incremental_profit
            best_option = option

    return {
        "recommended": best_option,
        "all_options": options,
        "regular_price": regular_price,
        "unit_cost": unit_cost,
        "elasticity": elasticity,
    }


# ---------------------------------------------------------------------------
# Full price optimization (database-aware)
# ---------------------------------------------------------------------------


async def optimize_product_price(
    product_id: str,
    price_zone: str = "standard",
    competitor_prices: Optional[list[dict[str, float]]] = None,
    target_margin_pct: Optional[float] = None,
    include_promo: bool = False,
) -> dict[str, Any]:
    """Full price optimization for a product, querying the database for current state."""
    async with get_session_context() as session:
        result = await session.execute(
            select(Product).where(Product.id == uuid.UUID(product_id))
        )
        product = result.scalar_one_or_none()
        if not product:
            return {"error": f"Product {product_id} not found"}

        # Use stored elasticity or default
        elasticity = product.price_elasticity if product.price_elasticity else -1.2

        # Competitive index
        comp_result = competitive_price_index(
            our_price=product.retail_price,
            competitor_prices=competitor_prices or [],
        )

        # Calculate optimal price
        optimal = calculate_optimal_price(
            current_price=product.retail_price,
            unit_cost=product.unit_cost,
            elasticity=elasticity,
            is_kvi=product.is_kvi,
            competitive_index=comp_result["index"],
            target_margin_pct=target_margin_pct,
        )

        result_dict = {
            "product_id": product_id,
            "sku": product.sku,
            "product_name": product.name,
            "brand": product.brand,
            "current_price": product.retail_price,
            "optimized_price": optimal["optimized_price"],
            "expected_revenue_change_pct": optimal["expected_revenue_change_pct"],
            "expected_volume_change_pct": optimal["expected_volume_change_pct"],
            "price_elasticity": elasticity,
            "competitive_index": comp_result["index"],
            "competitive_position": comp_result["position"],
            "price_tier": optimal["price_tier"],
            "new_margin_pct": optimal["new_margin_pct"],
            "is_kvi": product.is_kvi,
            "price_zone": price_zone,
        }

        # Add promo recommendation if requested
        if include_promo:
            promo = recommend_promo_price(
                regular_price=optimal["optimized_price"],
                unit_cost=product.unit_cost,
                elasticity=elasticity,
            )
            result_dict["promo_recommendation"] = promo["recommended"]
            result_dict["promo_options"] = promo["all_options"]

        result_dict["rationale"] = (
            f"Price optimization for {product.name} (SKU: {product.sku}). "
            f"Current price ${product.retail_price:.2f} -> recommended ${optimal['optimized_price']:.2f} "
            f"({optimal['price_change_pct']:+.1f}%). "
            f"Elasticity {elasticity:.2f} ({optimal['price_tier']} tier). "
            f"Competitive index {comp_result['index']:.0f} ({comp_result['position']}). "
            f"Expected revenue impact: {optimal['expected_revenue_change_pct']:+.1f}%. "
            f"{'KVI item — price change constrained to ±2%.' if product.is_kvi else ''}"
        )

        return result_dict
