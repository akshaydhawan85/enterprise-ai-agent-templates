"""CLV and churn prediction routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import PermissionChecker, require_analyst, require_any_role
from app.database import get_db
from app.models import AuditAction, Prediction, PredictionType, User
from app.schemas import (
    CLVSummary,
    ChurnSummary,
    PaginatedResponse,
    PredictionRequest,
    PredictionResponse,
)
from app.services.audit_service import AuditService
from app.services.churn_predictor import ChurnPredictor
from app.services.clv_predictor import CLVPredictor
from app.services.recommendation_engine import RecommendationEngine
from app.services.sentiment_analyzer import SentimentAnalyzer

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/clv")
async def predict_clv(
    body: PredictionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("predictions", "write")),
):
    """Run CLV predictions for specified customers or all."""
    predictor = CLVPredictor(db)
    results = await predictor.predict_clv(
        customer_ids=body.customer_ids,
        horizon_days=body.horizon_days,
        model_version=body.model_version,
        method="heuristic",
    )

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.predict,
        resource_type="clv_prediction",
        user_id=str(user.id),
        details={
            "customer_count": len(results),
            "horizon_days": body.horizon_days,
        },
    )

    return {
        "predictions": results,
        "count": len(results),
        "horizon_days": body.horizon_days,
    }


@router.get("/clv/summary")
async def get_clv_summary(
    horizon_days: int = Query(365),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get portfolio-level CLV summary."""
    predictor = CLVPredictor(db)
    return await predictor.get_clv_summary(horizon_days=horizon_days)


@router.post("/churn")
async def predict_churn(
    body: PredictionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(PermissionChecker("predictions", "write")),
):
    """Run churn risk scoring for specified customers or all."""
    predictor = ChurnPredictor(db)
    results = await predictor.predict_churn(
        customer_ids=body.customer_ids,
        horizon_days=body.horizon_days,
        model_version=body.model_version,
    )

    audit = AuditService(db)
    await audit.log(
        action=AuditAction.predict,
        resource_type="churn_prediction",
        user_id=str(user.id),
        details={
            "customer_count": len(results),
            "horizon_days": body.horizon_days,
        },
    )

    return {
        "predictions": results,
        "count": len(results),
        "horizon_days": body.horizon_days,
    }


@router.get("/churn/summary")
async def get_churn_summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get portfolio-level churn risk summary."""
    predictor = ChurnPredictor(db)
    return await predictor.get_churn_summary()


@router.get("/customer/{customer_id}")
async def get_customer_predictions(
    customer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get all predictions for a specific customer."""
    stmt = (
        select(Prediction)
        .where(Prediction.customer_id == customer_id)
        .order_by(Prediction.created_at.desc())
    )
    result = await db.execute(stmt)
    predictions = result.scalars().all()

    return {
        "customer_id": str(customer_id),
        "predictions": [
            PredictionResponse.model_validate(p) for p in predictions
        ],
    }


@router.get("/recommendations/{customer_id}")
async def get_customer_recommendations(
    customer_id: uuid.UUID,
    include_products: bool = Query(False),
    include_channel: bool = Query(False),
    include_timing: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get next-best-action recommendations for a customer."""
    engine = RecommendationEngine(db)
    result: dict = {}

    nba = await engine.get_next_best_action(customer_id)
    result["next_best_action"] = nba

    if include_products:
        result["product_recommendations"] = await engine.get_product_recommendations(
            customer_id
        )
    if include_channel:
        result["channel_preference"] = await engine.get_channel_preference(customer_id)
    if include_timing:
        result["best_contact_time"] = await engine.get_best_contact_time(customer_id)

    return result


@router.get("/sentiment/{customer_id}")
async def get_customer_sentiment(
    customer_id: uuid.UUID,
    lookback_days: int = Query(365),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get sentiment analysis for a customer."""
    analyzer = SentimentAnalyzer(db)
    return await analyzer.analyze_customer_sentiment(
        customer_id=customer_id, lookback_days=lookback_days
    )


@router.get("/sentiment")
async def get_portfolio_sentiment(
    lookback_days: int = Query(90),
    include_trend: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Get portfolio-level sentiment summary."""
    analyzer = SentimentAnalyzer(db)
    result = await analyzer.get_sentiment_summary(lookback_days=lookback_days)
    if include_trend:
        result["trend"] = await analyzer.get_sentiment_trend(lookback_days=lookback_days)
    return result
