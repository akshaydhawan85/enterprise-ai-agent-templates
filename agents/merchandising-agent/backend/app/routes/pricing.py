"""Price optimization API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_permission
from app.database import get_session
from app.models import PriceRule, Product, AuditAction, User
from app.schemas import (
    ElasticityResult,
    PriceOptimizationRequest,
    PriceOptimizationResult,
)
from app.services.audit_service import record_audit
from app.services.price_optimizer import optimize_product_price
from app.tools.calculate_elasticity import calculate_elasticity

router = APIRouter(prefix="/pricing", tags=["pricing"])


@router.get("/rules/{product_id}")
async def get_price_rules(
    product_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("pricing:read")),
):
    """Get all price rules for a product across zones."""
    result = await session.execute(
        select(PriceRule).where(PriceRule.product_id == product_id)
    )
    rules = result.scalars().all()
    return [
        {
            "id": str(r.id),
            "product_id": str(r.product_id),
            "price_zone": r.price_zone,
            "base_price": r.base_price,
            "optimized_price": r.optimized_price,
            "competitive_index": r.competitive_index,
            "price_tier": r.price_tier,
            "promo_price": r.promo_price,
            "elasticity_estimate": r.elasticity_estimate,
            "is_active": r.is_active,
        }
        for r in rules
    ]


@router.post("/optimize", response_model=PriceOptimizationResult)
async def optimize_price(
    body: PriceOptimizationRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("pricing:write")),
):
    """Run price optimization for a product."""
    result = await optimize_product_price(
        product_id=str(body.product_id),
        price_zone=body.price_zone,
        competitor_prices=body.competitor_prices,
        target_margin_pct=body.target_margin_pct,
        include_promo=body.include_promo,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.AGENT_RECOMMENDATION,
        entity_type="price_rule",
        entity_id=str(body.product_id),
        details={
            "optimized_price": result.get("optimized_price"),
            "current_price": result.get("current_price"),
            "price_zone": body.price_zone,
        },
    )

    return PriceOptimizationResult(
        product_id=body.product_id,
        sku=result.get("sku", ""),
        current_price=result.get("current_price", 0),
        optimized_price=result.get("optimized_price", 0),
        expected_revenue_change_pct=result.get("expected_revenue_change_pct", 0),
        expected_volume_change_pct=result.get("expected_volume_change_pct", 0),
        price_elasticity=result.get("price_elasticity", 0),
        competitive_index=result.get("competitive_index", 100),
        price_tier=result.get("price_tier", "better"),
        promo_recommendation=result.get("promo_recommendation"),
        rationale=result.get("rationale", ""),
    )


@router.post("/optimize/{product_id}/apply")
async def apply_price_optimization(
    product_id: uuid.UUID,
    price_zone: str = "standard",
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_permission("pricing:approve")),
):
    """Apply an optimized price to the active price rule (requires director approval)."""
    # Get the optimization result
    result = await optimize_product_price(
        product_id=str(product_id),
        price_zone=price_zone,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    # Find or create price rule
    rule_result = await session.execute(
        select(PriceRule).where(
            PriceRule.product_id == product_id,
            PriceRule.price_zone == price_zone,
        )
    )
    rule = rule_result.scalar_one_or_none()

    if rule:
        rule.optimized_price = result["optimized_price"]
        rule.competitive_index = result.get("competitive_index")
        rule.price_tier = result.get("price_tier", "better")
        rule.elasticity_estimate = result.get("price_elasticity")
    else:
        rule = PriceRule(
            product_id=product_id,
            price_zone=price_zone,
            base_price=result["current_price"],
            optimized_price=result["optimized_price"],
            competitive_index=result.get("competitive_index"),
            price_tier=result.get("price_tier", "better"),
            elasticity_estimate=result.get("price_elasticity"),
        )
        session.add(rule)

    await session.flush()

    await record_audit(
        session=session,
        user_id=user.id,
        action=AuditAction.APPROVE,
        entity_type="price_rule",
        entity_id=str(rule.id),
        details={
            "applied_price": result["optimized_price"],
            "previous_price": result["current_price"],
        },
    )

    return {
        "status": "applied",
        "rule_id": str(rule.id),
        "optimized_price": result["optimized_price"],
    }


@router.post("/elasticity/{product_id}", response_model=ElasticityResult)
async def get_elasticity(
    product_id: uuid.UUID,
    cross_product_ids: list[uuid.UUID] | None = None,
    user: User = Depends(require_permission("pricing:read")),
):
    """Calculate price elasticity for a product."""
    result = await calculate_elasticity(
        product_id=str(product_id),
        cross_product_ids=[str(pid) for pid in cross_product_ids] if cross_product_ids else None,
    )

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return ElasticityResult(
        product_id=product_id,
        sku=result.get("sku", ""),
        own_elasticity=result.get("own_elasticity", 0),
        cross_elasticities=result.get("cross_elasticities", []),
        elasticity_category=result.get("elasticity_category", "unknown"),
        confidence=result.get("confidence", 0),
        data_points=result.get("data_points", 0),
    )
