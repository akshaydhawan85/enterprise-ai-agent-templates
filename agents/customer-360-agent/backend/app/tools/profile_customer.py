"""Tool: profile_customer - Generate comprehensive 360-degree customer profile."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Customer,
    Interaction,
    Prediction,
    PredictionType,
    Segment,
    SegmentMembership,
    Transaction,
)
from app.tools.tool_registry import register_tool


async def handle_profile_customer(
    db: AsyncSession,
    customer_id: str,
    **kwargs: Any,
) -> dict[str, Any]:
    """Build a comprehensive 360-degree customer profile."""
    cid = uuid.UUID(customer_id)
    now = datetime.now(timezone.utc)

    # Fetch customer record
    cust_result = await db.execute(select(Customer).where(Customer.id == cid))
    customer = cust_result.scalar_one_or_none()
    if not customer:
        return {"error": f"Customer {customer_id} not found"}

    # Transaction summary
    tx_stmt = (
        select(
            func.count(Transaction.id).label("tx_count"),
            func.sum(Transaction.amount).label("total_spend"),
            func.avg(Transaction.amount).label("avg_order_value"),
            func.max(Transaction.transaction_date).label("last_purchase"),
            func.min(Transaction.transaction_date).label("first_purchase"),
            func.count(func.distinct(Transaction.category)).label("categories"),
        )
        .where(Transaction.customer_id == cid, Transaction.is_return == False)
    )
    tx_result = await db.execute(tx_stmt)
    tx = tx_result.one()

    last_dt = tx.last_purchase
    if last_dt and last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=timezone.utc)
    days_since = (now - last_dt).days if last_dt else None

    # Top categories
    cat_stmt = (
        select(
            Transaction.category,
            func.count(Transaction.id).label("count"),
            func.sum(Transaction.amount).label("spend"),
        )
        .where(
            Transaction.customer_id == cid,
            Transaction.is_return == False,
            Transaction.category.isnot(None),
        )
        .group_by(Transaction.category)
        .order_by(func.sum(Transaction.amount).desc())
        .limit(5)
    )
    cat_result = await db.execute(cat_stmt)
    top_categories = [
        {"category": r.category, "purchases": r.count, "spend": round(float(r.spend), 2)}
        for r in cat_result.all()
    ]

    # Segments
    seg_stmt = (
        select(Segment.name, Segment.segment_type, SegmentMembership.score)
        .join(SegmentMembership, Segment.id == SegmentMembership.segment_id)
        .where(SegmentMembership.customer_id == cid)
    )
    seg_result = await db.execute(seg_stmt)
    segments = [
        {"name": r.name, "type": r.segment_type.value, "score": r.score}
        for r in seg_result.all()
    ]

    # Latest predictions
    predictions: dict[str, Any] = {}
    for ptype in [PredictionType.clv, PredictionType.churn]:
        pred_stmt = (
            select(Prediction)
            .where(
                Prediction.customer_id == cid,
                Prediction.prediction_type == ptype,
            )
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        pred_result = await db.execute(pred_stmt)
        pred = pred_result.scalar_one_or_none()
        if pred:
            predictions[ptype.value] = {
                "score": round(pred.score, 2),
                "confidence": round(pred.confidence or 0, 4),
                "horizon_days": pred.horizon_days,
                "model_version": pred.model_version,
                "computed_at": pred.created_at.isoformat() if pred.created_at else None,
            }

    # Recent interactions
    int_stmt = (
        select(Interaction)
        .where(Interaction.customer_id == cid)
        .order_by(Interaction.occurred_at.desc())
        .limit(10)
    )
    int_result = await db.execute(int_stmt)
    recent_interactions = [
        {
            "type": ix.interaction_type.value,
            "channel": ix.channel.value if ix.channel else None,
            "occurred_at": ix.occurred_at.isoformat() if ix.occurred_at else None,
            "sentiment": round(ix.sentiment_score, 4) if ix.sentiment_score else None,
        }
        for ix in int_result.scalars().all()
    ]

    # RFM scores (computed inline for profile)
    rfm = None
    if tx.tx_count and tx.tx_count > 0:
        rfm = {
            "recency_days": days_since,
            "frequency": tx.tx_count,
            "monetary": round(float(tx.total_spend or 0), 2),
            "avg_order_value": round(float(tx.avg_order_value or 0), 2),
        }

    return {
        "customer": {
            "id": str(customer.id),
            "email": customer.email,
            "name": f"{customer.first_name} {customer.last_name}",
            "phone": customer.phone,
            "location": f"{customer.city}, {customer.state}" if customer.city else None,
            "country": customer.country,
            "acquisition_channel": customer.acquisition_channel,
            "acquisition_date": (
                customer.acquisition_date.isoformat() if customer.acquisition_date else None
            ),
            "is_active": customer.is_active,
        },
        "transaction_summary": {
            "total_transactions": tx.tx_count or 0,
            "total_spend": round(float(tx.total_spend or 0), 2),
            "avg_order_value": round(float(tx.avg_order_value or 0), 2),
            "days_since_last_purchase": days_since,
            "distinct_categories": tx.categories or 0,
            "top_categories": top_categories,
        },
        "rfm_scores": rfm,
        "segments": segments,
        "predictions": predictions,
        "recent_interactions": recent_interactions,
    }


register_tool(
    name="profile_customer",
    description=(
        "Generate a comprehensive 360-degree customer profile including demographics, "
        "transaction summary, RFM scores, segment memberships, CLV/churn predictions, "
        "top purchase categories, and recent interactions. Use this as the first step "
        "when a user asks about a specific customer."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "customer_id": {
                "type": "string",
                "description": "Customer UUID to profile",
            },
        },
        "required": ["customer_id"],
    },
    handler=handle_profile_customer,
)
