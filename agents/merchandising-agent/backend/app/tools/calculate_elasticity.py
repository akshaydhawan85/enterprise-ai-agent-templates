"""Tool: Price elasticity calculation from historical data."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy import select

from app.database import get_session_context
from app.models import Product
from app.services.price_optimizer import estimate_own_elasticity, estimate_cross_elasticity


async def calculate_elasticity(
    product_id: str,
    price_quantity_history: Optional[list[dict[str, float]]] = None,
    cross_product_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Calculate own-price and cross-price elasticity for a product.

    Own-price elasticity: E = (%change in quantity) / (%change in price)
    - |E| < 1: inelastic (staples, necessities) -- price increases grow revenue
    - |E| > 1: elastic (discretionary) -- price decreases grow revenue

    Cross-price elasticity: how demand for this product changes when another
    product's price changes.
    - Positive: substitutes (competing products)
    - Negative: complements (bought together)

    If no historical data is provided, simulated data based on the product's
    attributes and category is used.
    """
    async with get_session_context() as session:
        result = await session.execute(
            select(Product).where(Product.id == uuid.UUID(product_id))
        )
        product = result.scalar_one_or_none()
        if not product:
            return {"error": f"Product {product_id} not found"}

        # Build price-quantity pairs
        if price_quantity_history:
            pairs = [(d["price"], d["quantity"]) for d in price_quantity_history]
        else:
            # Simulate historical data based on product characteristics
            base_price = product.retail_price
            base_qty = product.weekly_velocity * 52
            pairs = [
                (base_price * 1.10, base_qty * 0.85),
                (base_price * 1.05, base_qty * 0.92),
                (base_price, base_qty),
                (base_price * 0.95, base_qty * 1.08),
                (base_price * 0.90, base_qty * 1.18),
                (base_price * 0.85, base_qty * 1.30),
                (base_price * 0.80, base_qty * 1.45),
            ]
            if product.is_kvi:
                # KVI items tend to be more elastic (consumers know the price)
                pairs = [
                    (base_price * 1.10, base_qty * 0.75),
                    (base_price * 1.05, base_qty * 0.88),
                    (base_price, base_qty),
                    (base_price * 0.95, base_qty * 1.15),
                    (base_price * 0.90, base_qty * 1.35),
                    (base_price * 0.85, base_qty * 1.55),
                    (base_price * 0.80, base_qty * 1.80),
                ]

        own_result = estimate_own_elasticity(pairs)

        # Cross-price elasticities
        cross_results = []
        if cross_product_ids:
            for cross_id in cross_product_ids:
                cross_result = await session.execute(
                    select(Product).where(Product.id == uuid.UUID(cross_id))
                )
                cross_product = cross_result.scalar_one_or_none()
                if not cross_product:
                    continue

                # Simulate cross-elasticity data
                cross_base_price = cross_product.retail_price
                # If same brand/segment, likely substitute (positive cross-elasticity)
                is_substitute = (
                    product.brand == cross_product.brand
                    or product.segment == cross_product.segment
                )

                if is_substitute:
                    qty_data = [base_qty * (1 + 0.05 * i) for i in range(7)]
                    price_data = [cross_base_price * (0.85 + 0.05 * i) for i in range(7)]
                else:
                    qty_data = [base_qty * (1 - 0.03 * i) for i in range(7)]
                    price_data = [cross_base_price * (0.85 + 0.05 * i) for i in range(7)]

                cross = estimate_cross_elasticity(qty_data, price_data)
                cross_results.append({
                    "cross_product_id": cross_id,
                    "cross_product_sku": cross_product.sku,
                    "cross_product_name": cross_product.name,
                    **cross,
                })

        return {
            "product_id": product_id,
            "sku": product.sku,
            "product_name": product.name,
            "own_elasticity": own_result["elasticity"],
            "abs_elasticity": own_result["abs_elasticity"],
            "elasticity_category": own_result["category"],
            "confidence": own_result["confidence"],
            "data_points": own_result["data_points"],
            "cross_elasticities": cross_results,
            "interpretation": (
                f"{product.name} has {'inelastic' if own_result['abs_elasticity'] < 1 else 'elastic'} "
                f"demand (E = {own_result['elasticity']:.2f}). "
                f"{'Price increases will grow revenue.' if own_result['abs_elasticity'] < 1 else 'Price decreases will grow revenue.'} "
                f"Confidence: {own_result['confidence']:.0%} based on {own_result['data_points']} observations."
            ),
            "rationale": (
                f"Elasticity analysis for {product.name} (SKU: {product.sku}). "
                f"Own-price elasticity: {own_result['elasticity']:.3f} ({own_result['category']}). "
                f"{'This is a KVI item — consumers are highly price-aware.' if product.is_kvi else ''} "
                f"{'Cross-elasticity computed for ' + str(len(cross_results)) + ' products.' if cross_results else 'No cross-elasticity requested.'}"
            ),
        }
