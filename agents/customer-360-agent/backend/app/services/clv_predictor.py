"""Customer Lifetime Value prediction: simple heuristic, BG/NBD, Gamma-Gamma.

Provides multiple CLV estimation approaches from straightforward heuristic
calculations to probabilistic BG/NBD and Gamma-Gamma models, with support
for margin-based CLV and NPV discounting.
"""

from __future__ import annotations

import math
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Customer, Prediction, PredictionType, Transaction


# ---------------------------------------------------------------------------
# BG/NBD default hyperparameters (calibrated for a typical retail dataset)
# ---------------------------------------------------------------------------
DEFAULT_BGNBD_PARAMS = {"r": 0.25, "alpha": 4.0, "a": 0.8, "b": 2.5}
DEFAULT_DISCOUNT_RATE = 0.10  # 10% annual
DEFAULT_MARGIN_PCT = 0.30  # 30% average margin


class CLVPredictor:
    """Compute customer lifetime value using multiple models."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def predict_clv(
        self,
        customer_ids: Optional[list[uuid.UUID]] = None,
        horizon_days: int = 365,
        model_version: str = "v1",
        method: str = "heuristic",
    ) -> list[dict[str, Any]]:
        """Run CLV prediction for the specified customers (or all)."""
        metrics = await self._fetch_customer_metrics(customer_ids, horizon_days)
        if not metrics:
            return []

        results: list[dict[str, Any]] = []
        for m in metrics:
            if method == "bgnbd":
                clv, details = self._bgnbd_clv(m, horizon_days)
            elif method == "margin":
                clv, details = self._margin_clv(m, horizon_days)
            else:
                clv, details = self._heuristic_clv(m, horizon_days)

            confidence = self._compute_confidence(m)

            prediction = Prediction(
                customer_id=m["customer_id"],
                prediction_type=PredictionType.clv,
                score=round(clv, 2),
                confidence=round(confidence, 4),
                horizon_days=horizon_days,
                model_version=model_version,
                details=details,
            )
            self.db.add(prediction)

            results.append(
                {
                    "customer_id": str(m["customer_id"]),
                    "clv": round(clv, 2),
                    "confidence": round(confidence, 4),
                    "method": method,
                    "details": details,
                }
            )

        await self.db.flush()
        return results

    async def get_clv_summary(
        self, horizon_days: int = 365
    ) -> dict[str, Any]:
        """Portfolio-level CLV summary: total, average, median, deciles."""
        stmt = (
            select(Prediction)
            .where(
                Prediction.prediction_type == PredictionType.clv,
                Prediction.horizon_days == horizon_days,
            )
            .order_by(Prediction.created_at.desc())
        )
        result = await self.db.execute(stmt)
        predictions = result.scalars().all()

        if not predictions:
            return {
                "total_portfolio_clv": 0,
                "avg_clv": 0,
                "median_clv": 0,
                "clv_deciles": [],
                "top_customers": [],
            }

        # Deduplicate: keep latest prediction per customer
        seen: dict[uuid.UUID, Prediction] = {}
        for p in predictions:
            if p.customer_id not in seen:
                seen[p.customer_id] = p

        scores = sorted([p.score for p in seen.values()])
        n = len(scores)
        total = sum(scores)
        avg = total / n
        median = scores[n // 2] if n % 2 == 1 else (scores[n // 2 - 1] + scores[n // 2]) / 2

        deciles = []
        for d in range(1, 11):
            idx = min(int(n * d / 10) - 1, n - 1)
            deciles.append({"decile": d, "max_clv": round(scores[idx], 2)})

        top = sorted(seen.values(), key=lambda p: p.score, reverse=True)[:20]
        top_customers = [
            {
                "customer_id": str(p.customer_id),
                "clv": round(p.score, 2),
                "confidence": round(p.confidence or 0, 4),
            }
            for p in top
        ]

        return {
            "total_portfolio_clv": round(total, 2),
            "avg_clv": round(avg, 2),
            "median_clv": round(median, 2),
            "clv_deciles": deciles,
            "top_customers": top_customers,
        }

    # ------------------------------------------------------------------
    # Heuristic CLV
    # ------------------------------------------------------------------
    def _heuristic_clv(
        self, m: dict[str, Any], horizon_days: int
    ) -> tuple[float, dict]:
        """CLV = avg_order_value x purchase_frequency x projected_lifespan."""
        aov = m["avg_order_value"]
        freq_per_year = m["frequency"] / max(m["observation_days"], 1) * 365
        lifespan_years = horizon_days / 365

        clv = aov * freq_per_year * lifespan_years

        details = {
            "method": "heuristic",
            "avg_order_value": round(aov, 2),
            "annual_frequency": round(freq_per_year, 2),
            "lifespan_years": round(lifespan_years, 2),
            "total_spend": round(m["total_spend"], 2),
            "transaction_count": m["frequency"],
        }
        return max(clv, 0), details

    # ------------------------------------------------------------------
    # BG/NBD + Gamma-Gamma CLV
    # ------------------------------------------------------------------
    def _bgnbd_clv(
        self, m: dict[str, Any], horizon_days: int
    ) -> tuple[float, dict]:
        """Simplified BG/NBD expected transactions x Gamma-Gamma monetary value."""
        r = DEFAULT_BGNBD_PARAMS["r"]
        alpha = DEFAULT_BGNBD_PARAMS["alpha"]
        a = DEFAULT_BGNBD_PARAMS["a"]
        b = DEFAULT_BGNBD_PARAMS["b"]

        x = m["frequency"]
        t_x = m["recency_days"]
        T = m["observation_days"]
        t = horizon_days

        # Expected number of transactions in forecast period (simplified)
        if T == 0 or x == 0:
            expected_transactions = 0.0
        else:
            lambda_est = (x + r) / (T + alpha)
            p_alive = self._prob_alive(x, t_x, T, r, alpha, a, b)
            expected_transactions = lambda_est * t * p_alive

        # Gamma-Gamma expected average transaction value
        if x > 0 and m["avg_order_value"] > 0:
            p_gg = 1.0
            q_gg = 1.0
            gamma_gg = 1.0
            expected_avg_value = (
                (gamma_gg + m["avg_order_value"] * x)
                / (p_gg + x - 1)
                if (p_gg + x - 1) > 0
                else m["avg_order_value"]
            )
        else:
            expected_avg_value = m["avg_order_value"]

        # Discounted CLV
        annual_discount = DEFAULT_DISCOUNT_RATE
        periods = horizon_days / 365
        discount_factor = 1 / (1 + annual_discount) ** periods if periods > 0 else 1

        clv = expected_transactions * expected_avg_value * discount_factor

        details = {
            "method": "bgnbd_gamma_gamma",
            "expected_transactions": round(expected_transactions, 2),
            "expected_avg_value": round(expected_avg_value, 2),
            "prob_alive": round(
                self._prob_alive(x, t_x, T, r, alpha, a, b), 4
            ),
            "discount_factor": round(discount_factor, 4),
            "total_spend": round(m["total_spend"], 2),
            "transaction_count": m["frequency"],
        }
        return max(clv, 0), details

    def _prob_alive(
        self,
        x: int,
        t_x: float,
        T: float,
        r: float,
        alpha: float,
        a: float,
        b: float,
    ) -> float:
        """Approximate probability that a customer is still 'alive' (BG/NBD)."""
        if T == 0:
            return 1.0

        # Simplified approximation based on recency
        recency_ratio = t_x / T if T > 0 else 0
        base_prob = 1.0 / (1.0 + (a / b) * ((alpha + T) / (alpha + t_x)) ** (r + x))
        return min(max(base_prob, 0.0), 1.0)

    # ------------------------------------------------------------------
    # Margin-based CLV
    # ------------------------------------------------------------------
    def _margin_clv(
        self, m: dict[str, Any], horizon_days: int
    ) -> tuple[float, dict]:
        """Revenue CLV x average margin %, with NPV discounting."""
        rev_clv, base_details = self._heuristic_clv(m, horizon_days)
        margin_clv = rev_clv * DEFAULT_MARGIN_PCT

        # NPV discounting
        periods = horizon_days / 365
        discount_factor = 1 / (1 + DEFAULT_DISCOUNT_RATE) ** periods if periods > 0 else 1
        npv_clv = margin_clv * discount_factor

        details = {
            "method": "margin_npv",
            "revenue_clv": round(rev_clv, 2),
            "margin_pct": DEFAULT_MARGIN_PCT,
            "margin_clv": round(margin_clv, 2),
            "discount_rate": DEFAULT_DISCOUNT_RATE,
            "discount_factor": round(discount_factor, 4),
            "npv_clv": round(npv_clv, 2),
            **{k: v for k, v in base_details.items() if k != "method"},
        }
        return max(npv_clv, 0), details

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def _fetch_customer_metrics(
        self,
        customer_ids: Optional[list[uuid.UUID]],
        horizon_days: int,
    ) -> list[dict[str, Any]]:
        """Fetch aggregated transaction metrics per customer."""
        now = datetime.now(timezone.utc)
        stmt = (
            select(
                Transaction.customer_id,
                func.count(Transaction.id).label("frequency"),
                func.sum(Transaction.amount).label("total_spend"),
                func.avg(Transaction.amount).label("avg_order_value"),
                func.max(Transaction.transaction_date).label("last_purchase"),
                func.min(Transaction.transaction_date).label("first_purchase"),
            )
            .where(Transaction.is_return == False)
            .group_by(Transaction.customer_id)
        )
        if customer_ids:
            stmt = stmt.where(Transaction.customer_id.in_(customer_ids))

        result = await self.db.execute(stmt)
        rows = result.all()

        metrics = []
        for row in rows:
            last_dt = row.last_purchase.replace(tzinfo=timezone.utc) if row.last_purchase else now
            first_dt = row.first_purchase.replace(tzinfo=timezone.utc) if row.first_purchase else now
            observation_days = max((now - first_dt).days, 1)
            recency_days = (now - last_dt).days

            metrics.append(
                {
                    "customer_id": row.customer_id,
                    "frequency": row.frequency,
                    "total_spend": float(row.total_spend or 0),
                    "avg_order_value": float(row.avg_order_value or 0),
                    "recency_days": recency_days,
                    "observation_days": observation_days,
                }
            )
        return metrics

    def _compute_confidence(self, m: dict[str, Any]) -> float:
        """Confidence in CLV prediction based on data quality."""
        freq = m["frequency"]
        obs_days = m["observation_days"]

        freq_factor = min(freq / 10, 1.0)
        obs_factor = min(obs_days / 365, 1.0)
        return 0.5 * freq_factor + 0.5 * obs_factor
