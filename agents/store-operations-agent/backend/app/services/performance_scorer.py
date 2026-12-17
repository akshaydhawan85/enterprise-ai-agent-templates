"""Store performance scorecard and peer benchmarking."""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import PerformanceMetric, Store
from app.schemas import BenchmarkResponse, ScorecardResponse

logger = logging.getLogger(__name__)

# KPI weights for composite score (must sum to 1.0)
KPI_WEIGHTS = {
    "comp_sales": 0.20,
    "sales_per_sqft": 0.10,
    "conversion_rate": 0.15,
    "upt": 0.10,
    "atv": 0.10,
    "labor_pct": 0.10,
    "shrinkage_pct": 0.10,
    "csat": 0.10,
    "safety": 0.05,
}


class PerformanceScorer:
    """Calculates store scorecards and benchmarks against peer stores."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def calculate_scorecard(
        self,
        store_id: uuid.UUID,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        include_peer_comparison: bool = True,
    ) -> ScorecardResponse:
        """Build a comprehensive store performance scorecard."""
        if date_to is None:
            date_to = date.today()
        if date_from is None:
            date_from = date_to - timedelta(days=30)

        store = await self._get_store(store_id)
        metrics = await self._load_metrics(store_id, date_from, date_to)

        if not metrics:
            return ScorecardResponse(
                store_id=store_id,
                store_name=store.name,
                period={"from": str(date_from), "to": str(date_to)},
                kpis={},
                composite_score=0.0,
                recommendations=["No performance data available for the selected period."],
            )

        kpis = self._compute_kpis(metrics, store)
        composite = self._compute_composite_score(kpis)

        peer_ranking = None
        if include_peer_comparison:
            peer_ranking = await self._compute_peer_ranking(store, kpis, date_from, date_to)

        recommendations = self._generate_recommendations(kpis, composite, peer_ranking)

        return ScorecardResponse(
            store_id=store_id,
            store_name=store.name,
            period={"from": str(date_from), "to": str(date_to)},
            kpis=kpis,
            composite_score=round(composite, 1),
            peer_ranking=peer_ranking,
            recommendations=recommendations,
        )

    async def benchmark(
        self,
        store_id: uuid.UUID,
        comparison_group: str = "district",
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> BenchmarkResponse:
        """Benchmark a store against its district or region peers."""
        if date_to is None:
            date_to = date.today()
        if date_from is None:
            date_from = date_to - timedelta(days=30)

        store = await self._get_store(store_id)
        store_metrics = await self._load_metrics(store_id, date_from, date_to)
        store_kpis = self._compute_kpis(store_metrics, store) if store_metrics else {}

        peer_stores = await self._get_peer_stores(store, comparison_group)
        peer_kpi_list: List[Dict[str, Any]] = []
        for ps in peer_stores:
            if ps.id == store_id:
                continue
            pm = await self._load_metrics(ps.id, date_from, date_to)
            if pm:
                peer_kpi_list.append(self._compute_kpis(pm, ps))

        percentiles = self._compute_percentiles(store_kpis, peer_kpi_list)
        strengths, improvements = self._identify_strengths_and_improvements(percentiles)

        return BenchmarkResponse(
            store_id=store_id,
            comparison_group=comparison_group,
            metrics=store_kpis,
            percentiles=percentiles,
            strengths=strengths,
            improvement_areas=improvements,
        )

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    async def _get_store(self, store_id: uuid.UUID) -> Store:
        result = await self.db.execute(select(Store).where(Store.id == store_id))
        store = result.scalar_one_or_none()
        if not store:
            raise ValueError(f"Store {store_id} not found")
        return store

    async def _load_metrics(self, store_id: uuid.UUID, date_from: date, date_to: date) -> List[PerformanceMetric]:
        result = await self.db.execute(
            select(PerformanceMetric)
            .where(
                PerformanceMetric.store_id == store_id,
                PerformanceMetric.metric_date >= date_from,
                PerformanceMetric.metric_date <= date_to,
            )
            .order_by(PerformanceMetric.metric_date)
        )
        return list(result.scalars().all())

    async def _get_peer_stores(self, store: Store, group: str) -> List[Store]:
        if group == "region":
            filter_col = Store.region == store.region
        else:
            filter_col = Store.district == store.district
        result = await self.db.execute(
            select(Store).where(filter_col, Store.is_active == True)
        )
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # KPI computation
    # ------------------------------------------------------------------

    def _compute_kpis(self, metrics: List[PerformanceMetric], store: Store) -> Dict[str, Any]:
        """Aggregate daily metrics into KPIs for the period."""
        days = len(metrics) or 1
        total_sales = sum(m.net_sales for m in metrics)
        total_transactions = sum(m.transaction_count for m in metrics)
        total_traffic = sum(m.traffic_count for m in metrics)
        total_units = sum(m.units_sold for m in metrics)
        total_labor_hours = sum(m.labor_hours for m in metrics)
        total_labor_cost = sum(m.labor_cost for m in metrics)
        total_shrinkage = sum(m.shrinkage_amount for m in metrics)
        total_safety = sum(m.safety_incidents for m in metrics)
        csat_values = [m.csat_score for m in metrics if m.csat_score is not None]
        comp_values = [m.comp_sales_pct for m in metrics if m.comp_sales_pct is not None]

        avg_daily_sales = total_sales / days
        conversion_rate = (total_transactions / total_traffic * 100) if total_traffic > 0 else 0
        upt = total_units / total_transactions if total_transactions > 0 else 0
        atv = total_sales / total_transactions if total_transactions > 0 else 0
        labor_pct = (total_labor_cost / total_sales * 100) if total_sales > 0 else 0
        shrinkage_pct = (total_shrinkage / total_sales * 100) if total_sales > 0 else 0
        sales_per_sqft = total_sales / store.square_footage if store.square_footage > 0 else 0
        sales_per_labor_hour = total_sales / total_labor_hours if total_labor_hours > 0 else 0
        avg_csat = sum(csat_values) / len(csat_values) if csat_values else None
        avg_comp = sum(comp_values) / len(comp_values) if comp_values else None

        # OSHA safety rate: incidents per 200,000 hours worked
        safety_rate = (total_safety / total_labor_hours * 200000) if total_labor_hours > 0 else 0

        return {
            "total_sales": round(total_sales, 2),
            "avg_daily_sales": round(avg_daily_sales, 2),
            "sales_per_sqft": round(sales_per_sqft, 2),
            "sales_per_labor_hour": round(sales_per_labor_hour, 2),
            "comp_sales": round(avg_comp, 2) if avg_comp is not None else None,
            "total_traffic": total_traffic,
            "avg_daily_traffic": round(total_traffic / days, 0),
            "conversion_rate": round(conversion_rate, 2),
            "upt": round(upt, 2),
            "atv": round(atv, 2),
            "labor_pct": round(labor_pct, 2),
            "total_labor_hours": round(total_labor_hours, 1),
            "total_labor_cost": round(total_labor_cost, 2),
            "shrinkage_pct": round(shrinkage_pct, 3),
            "total_shrinkage": round(total_shrinkage, 2),
            "csat": round(avg_csat, 1) if avg_csat is not None else None,
            "safety_rate": round(safety_rate, 2),
            "safety_incidents": total_safety,
            "days_in_period": days,
        }

    def _compute_composite_score(self, kpis: Dict[str, Any]) -> float:
        """Compute a weighted composite score (0-100 scale)."""
        scores: Dict[str, float] = {}

        # Each KPI is normalized to a 0-100 scale based on targets
        targets = self.settings

        # Comp sales: +5% is excellent (100), 0% is baseline (50), -5% is poor (0)
        comp = kpis.get("comp_sales")
        if comp is not None:
            scores["comp_sales"] = max(0, min(100, 50 + comp * 10))
        else:
            scores["comp_sales"] = 50

        # Sales per sqft: higher is better, use $50/sqft/month as baseline
        sqft = kpis.get("sales_per_sqft", 0)
        scores["sales_per_sqft"] = max(0, min(100, (sqft / 50) * 50))

        # Conversion rate: target is 25%
        conv = kpis.get("conversion_rate", 0)
        scores["conversion_rate"] = max(0, min(100, (conv / targets.default_conversion_target) * 50))

        # UPT: target is 3.0
        upt = kpis.get("upt", 0)
        scores["upt"] = max(0, min(100, (upt / targets.default_upt_target) * 50))

        # ATV: target is $45
        atv = kpis.get("atv", 0)
        scores["atv"] = max(0, min(100, (atv / targets.default_atv_target) * 50))

        # Labor %: lower is better (within reason). 12% target, 8% perfect, 20% poor
        labor = kpis.get("labor_pct", 12)
        if labor <= 8:
            scores["labor_pct"] = 100
        elif labor <= targets.default_labor_pct_target:
            scores["labor_pct"] = 100 - (labor - 8) * (50 / (targets.default_labor_pct_target - 8))
        else:
            scores["labor_pct"] = max(0, 50 - (labor - targets.default_labor_pct_target) * 6)

        # Shrinkage %: lower is better. 0% perfect, 1.4% target, 3% very poor
        shrink = kpis.get("shrinkage_pct", 1.4)
        if shrink <= 0:
            scores["shrinkage_pct"] = 100
        elif shrink <= targets.default_shrinkage_target:
            scores["shrinkage_pct"] = 100 - (shrink / targets.default_shrinkage_target) * 30
        else:
            scores["shrinkage_pct"] = max(0, 70 - (shrink - targets.default_shrinkage_target) * 20)

        # CSAT: 90+ excellent, 80 good, 70 poor
        csat = kpis.get("csat")
        if csat is not None:
            scores["csat"] = max(0, min(100, (csat - 60) * 2.5))
        else:
            scores["csat"] = 50

        # Safety: 0 incidents = 100, each incident reduces score
        safety = kpis.get("safety_incidents", 0)
        scores["safety"] = max(0, 100 - safety * 25)

        # Weighted composite
        composite = sum(scores.get(k, 50) * w for k, w in KPI_WEIGHTS.items())
        return composite

    # ------------------------------------------------------------------
    # Peer comparison
    # ------------------------------------------------------------------

    async def _compute_peer_ranking(
        self, store: Store, store_kpis: Dict[str, Any], date_from: date, date_to: date
    ) -> Dict[str, Any]:
        """Rank the store within its district peers."""
        peers = await self._get_peer_stores(store, "district")
        peer_composites: List[Dict[str, Any]] = []

        for ps in peers:
            pm = await self._load_metrics(ps.id, date_from, date_to)
            if pm:
                pk = self._compute_kpis(pm, ps)
                pc = self._compute_composite_score(pk)
                peer_composites.append({"store_id": str(ps.id), "store_name": ps.name, "score": pc})

        if not peer_composites:
            return {"rank": 1, "total_peers": 1, "percentile": 100}

        peer_composites.sort(key=lambda x: x["score"], reverse=True)
        store_score = self._compute_composite_score(store_kpis)
        rank = 1
        for pc in peer_composites:
            if pc["store_id"] == str(store.id):
                break
            if pc["score"] > store_score:
                rank += 1

        total = len(peer_composites)
        percentile = round(((total - rank) / total) * 100, 1) if total > 0 else 100

        return {
            "rank": rank,
            "total_peers": total,
            "percentile": percentile,
            "district": store.district,
        }

    def _compute_percentiles(
        self, store_kpis: Dict[str, Any], peer_kpis_list: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """Compute percentile rank for each KPI vs peers."""
        if not peer_kpis_list:
            return {k: 50.0 for k in KPI_WEIGHTS}

        percentiles: Dict[str, float] = {}
        compare_keys = [
            "sales_per_sqft", "conversion_rate", "upt", "atv",
            "labor_pct", "shrinkage_pct", "csat",
        ]

        for key in compare_keys:
            store_val = store_kpis.get(key)
            if store_val is None:
                percentiles[key] = 50.0
                continue
            peer_vals = [pk.get(key) for pk in peer_kpis_list if pk.get(key) is not None]
            if not peer_vals:
                percentiles[key] = 50.0
                continue

            # For labor_pct and shrinkage_pct, lower is better
            reverse = key in ("labor_pct", "shrinkage_pct")
            below_count = sum(1 for pv in peer_vals if (pv > store_val if reverse else pv < store_val))
            percentiles[key] = round((below_count / len(peer_vals)) * 100, 1)

        return percentiles

    def _identify_strengths_and_improvements(
        self, percentiles: Dict[str, float]
    ) -> tuple[List[str], List[str]]:
        """Classify KPIs as strengths (>70th percentile) or improvement areas (<30th)."""
        labels = {
            "sales_per_sqft": "Sales per Square Foot",
            "conversion_rate": "Conversion Rate",
            "upt": "Units per Transaction",
            "atv": "Average Transaction Value",
            "labor_pct": "Labor Cost Efficiency",
            "shrinkage_pct": "Shrinkage Control",
            "csat": "Customer Satisfaction",
        }
        strengths = [labels.get(k, k) for k, v in percentiles.items() if v >= 70]
        improvements = [labels.get(k, k) for k, v in percentiles.items() if v <= 30]
        return strengths, improvements

    # ------------------------------------------------------------------
    # Recommendations
    # ------------------------------------------------------------------

    def _generate_recommendations(
        self,
        kpis: Dict[str, Any],
        composite: float,
        peer_ranking: Optional[Dict[str, Any]],
    ) -> List[str]:
        recs: List[str] = []
        targets = self.settings

        if composite >= 75:
            recs.append(f"Composite score of {composite:.1f} indicates strong overall performance. Focus on sustaining results.")
        elif composite >= 50:
            recs.append(f"Composite score of {composite:.1f} is average. Target 2-3 KPI improvements to reach top quartile.")
        else:
            recs.append(f"Composite score of {composite:.1f} is below average. Develop a focused improvement plan with district manager.")

        conv = kpis.get("conversion_rate", 0)
        if conv < targets.default_conversion_target:
            recs.append(
                f"Conversion rate ({conv:.1f}%) is below target ({targets.default_conversion_target}%). "
                "Ensure adequate floor coverage during peak hours and improve greeting/engagement."
            )

        upt = kpis.get("upt", 0)
        if upt < targets.default_upt_target:
            recs.append(
                f"UPT ({upt:.2f}) is below target ({targets.default_upt_target}). "
                "Train associates on suggestive selling and outfit building."
            )

        labor = kpis.get("labor_pct", 12)
        if labor > targets.default_labor_pct_target * 1.1:
            recs.append(
                f"Labor % ({labor:.1f}%) exceeds target ({targets.default_labor_pct_target}%). "
                "Review schedule efficiency and align staffing to traffic patterns."
            )

        shrink = kpis.get("shrinkage_pct", 0)
        if shrink > targets.default_shrinkage_target:
            recs.append(
                f"Shrinkage ({shrink:.2f}%) exceeds target ({targets.default_shrinkage_target}%). "
                "Run a shrinkage root cause analysis and develop department-specific action plans."
            )

        if peer_ranking and peer_ranking.get("percentile", 50) < 25:
            recs.append(
                f"Store is in the bottom quartile of the district (rank {peer_ranking['rank']} of {peer_ranking['total_peers']}). "
                "Schedule a performance review with district leadership."
            )

        return recs
