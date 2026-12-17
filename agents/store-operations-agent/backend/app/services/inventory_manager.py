"""Perpetual inventory management, cycle counting, and accuracy analysis."""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import ABCClass, InventoryCount, InventoryItem
from app.schemas import InventoryAuditResponse

logger = logging.getLogger(__name__)


class InventoryManager:
    """Manages perpetual inventory, cycle counts, and on-hand accuracy."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def run_accuracy_audit(
        self,
        store_id: uuid.UUID,
        department: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> InventoryAuditResponse:
        """Analyze inventory accuracy across all or filtered counts.

        Computes:
        - Overall on-hand accuracy percentage
        - Variance totals (units and dollar value)
        - Per-department breakdown
        - Discrepancy list for items exceeding threshold
        - Actionable recommendations
        """
        if date_to is None:
            date_to = date.today()
        if date_from is None:
            date_from = date_to - timedelta(days=30)

        stmt = (
            select(InventoryCount, InventoryItem)
            .join(InventoryItem, InventoryCount.item_id == InventoryItem.id)
            .where(
                InventoryCount.store_id == store_id,
                InventoryCount.count_date >= date_from,
                InventoryCount.count_date <= date_to,
            )
        )
        if department:
            stmt = stmt.where(InventoryItem.department == department)
        stmt = stmt.order_by(InventoryCount.count_date.desc())

        result = await self.db.execute(stmt)
        rows = result.all()

        if not rows:
            return InventoryAuditResponse(
                total_skus_counted=0,
                on_hand_accuracy_pct=0.0,
                total_variance_units=0,
                total_variance_value=0.0,
                discrepancies=[],
                department_breakdown={},
                recommendations=["No inventory counts found for the selected period. Schedule cycle counts."],
            )

        total_skus = len(rows)
        accurate_count = 0
        total_variance_units = 0
        total_variance_value = 0.0
        discrepancies: List[Dict[str, Any]] = []

        dept_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "total_counted": 0, "accurate": 0, "variance_units": 0, "variance_value": 0.0,
        })

        for count_row, item_row in rows:
            dept = item_row.department
            dept_stats[dept]["total_counted"] += 1
            total_variance_units += abs(count_row.variance)
            total_variance_value += abs(count_row.variance_value)
            dept_stats[dept]["variance_units"] += abs(count_row.variance)
            dept_stats[dept]["variance_value"] += abs(count_row.variance_value)

            is_accurate = count_row.variance_pct <= self.settings.inventory_variance_threshold_pct
            if is_accurate:
                accurate_count += 1
                dept_stats[dept]["accurate"] += 1
            else:
                discrepancies.append({
                    "sku": item_row.sku,
                    "item_name": item_row.name,
                    "department": dept,
                    "abc_class": item_row.abc_class.value,
                    "system_on_hand": count_row.system_on_hand,
                    "physical_count": count_row.physical_count,
                    "variance": count_row.variance,
                    "variance_pct": round(count_row.variance_pct, 2),
                    "variance_value": round(count_row.variance_value, 2),
                    "count_date": str(count_row.count_date),
                })

        on_hand_accuracy = (accurate_count / total_skus * 100) if total_skus > 0 else 0

        department_breakdown: Dict[str, Any] = {}
        for dept, stats in dept_stats.items():
            dept_accuracy = (stats["accurate"] / stats["total_counted"] * 100) if stats["total_counted"] > 0 else 0
            department_breakdown[dept] = {
                "total_counted": stats["total_counted"],
                "accuracy_pct": round(dept_accuracy, 2),
                "variance_units": stats["variance_units"],
                "variance_value": round(stats["variance_value"], 2),
            }

        # Sort discrepancies by absolute variance value descending (biggest dollar impact first)
        discrepancies.sort(key=lambda d: abs(d["variance_value"]), reverse=True)

        recommendations = self._generate_recommendations(
            on_hand_accuracy, discrepancies, department_breakdown, total_variance_value
        )

        return InventoryAuditResponse(
            total_skus_counted=total_skus,
            on_hand_accuracy_pct=round(on_hand_accuracy, 2),
            total_variance_units=total_variance_units,
            total_variance_value=round(total_variance_value, 2),
            discrepancies=discrepancies[:50],  # top 50 discrepancies
            department_breakdown=department_breakdown,
            recommendations=recommendations,
        )

    async def get_cycle_count_schedule(self, store_id: uuid.UUID) -> List[Dict[str, Any]]:
        """Determine which items are due for a cycle count based on ABC classification."""
        today = date.today()
        items_result = await self.db.execute(
            select(InventoryItem).where(InventoryItem.is_active == True).order_by(InventoryItem.abc_class)
        )
        items = items_result.scalars().all()

        schedule: List[Dict[str, Any]] = []
        for item in items:
            # Find most recent count for this item at this store
            last_count_result = await self.db.execute(
                select(InventoryCount.count_date)
                .where(InventoryCount.store_id == store_id, InventoryCount.item_id == item.id)
                .order_by(InventoryCount.count_date.desc())
                .limit(1)
            )
            last_count_date = last_count_result.scalar_one_or_none()

            frequency_days = {
                ABCClass.A: self.settings.cycle_count_a_frequency_days,
                ABCClass.B: self.settings.cycle_count_b_frequency_days,
                ABCClass.C: self.settings.cycle_count_c_frequency_days,
            }[item.abc_class]

            if last_count_date is None:
                due = True
                days_overdue = frequency_days
            else:
                next_due = last_count_date + timedelta(days=frequency_days)
                due = today >= next_due
                days_overdue = (today - next_due).days if due else 0

            if due:
                schedule.append({
                    "item_id": str(item.id),
                    "sku": item.sku,
                    "name": item.name,
                    "department": item.department,
                    "abc_class": item.abc_class.value,
                    "last_counted": str(last_count_date) if last_count_date else "never",
                    "days_overdue": days_overdue,
                    "priority": "high" if item.abc_class == ABCClass.A else ("medium" if item.abc_class == ABCClass.B else "low"),
                })

        schedule.sort(key=lambda x: (-x["days_overdue"], x["abc_class"]))
        return schedule

    async def compute_days_of_supply(self, store_id: uuid.UUID, item_id: uuid.UUID) -> Dict[str, Any]:
        """Calculate days of supply for an item: on_hand / daily_sell_through."""
        thirty_days_ago = date.today() - timedelta(days=30)

        last_count = await self.db.execute(
            select(InventoryCount.physical_count)
            .where(InventoryCount.store_id == store_id, InventoryCount.item_id == item_id)
            .order_by(InventoryCount.count_date.desc())
            .limit(1)
        )
        on_hand = last_count.scalar_one_or_none() or 0

        # Estimate daily sell-through from recent counts (system_on_hand deltas)
        counts_result = await self.db.execute(
            select(InventoryCount)
            .where(
                InventoryCount.store_id == store_id,
                InventoryCount.item_id == item_id,
                InventoryCount.count_date >= thirty_days_ago,
            )
            .order_by(InventoryCount.count_date)
        )
        counts = counts_result.scalars().all()

        if len(counts) >= 2:
            first = counts[0]
            last = counts[-1]
            days_span = (last.count_date - first.count_date).days or 1
            units_sold = max(0, first.system_on_hand - last.physical_count)
            daily_sell_through = units_sold / days_span
        else:
            daily_sell_through = 1.0  # fallback

        dos = on_hand / daily_sell_through if daily_sell_through > 0 else 999

        return {
            "item_id": str(item_id),
            "on_hand": on_hand,
            "daily_sell_through": round(daily_sell_through, 2),
            "days_of_supply": round(dos, 1),
            "status": "healthy" if 14 <= dos <= 60 else ("low" if dos < 14 else "overstock"),
        }

    def _generate_recommendations(
        self,
        accuracy: float,
        discrepancies: List[Dict[str, Any]],
        dept_breakdown: Dict[str, Any],
        total_variance_value: float,
    ) -> List[str]:
        """Generate actionable recommendations based on audit results."""
        recs: List[str] = []

        target = self.settings.on_hand_accuracy_target
        if accuracy < target:
            gap = target - accuracy
            recs.append(
                f"On-hand accuracy is {accuracy:.1f}%, which is {gap:.1f} points below the {target}% target. "
                "Increase cycle count frequency for high-variance departments."
            )
        else:
            recs.append(f"On-hand accuracy is {accuracy:.1f}%, meeting the {target}% target. Maintain current cycle count cadence.")

        # Identify worst department
        if dept_breakdown:
            worst_dept = min(dept_breakdown.items(), key=lambda x: x[1]["accuracy_pct"])
            if worst_dept[1]["accuracy_pct"] < target:
                recs.append(
                    f"Department '{worst_dept[0]}' has the lowest accuracy at {worst_dept[1]['accuracy_pct']:.1f}%. "
                    "Investigate receiving processes and shelf replenishment procedures."
                )

        # High-value discrepancies
        high_value = [d for d in discrepancies if abs(d["variance_value"]) > 500]
        if high_value:
            recs.append(
                f"{len(high_value)} items have variance exceeding $500. "
                "Prioritize root cause investigation on these SKUs."
            )

        # A-class items with variance
        a_class_issues = [d for d in discrepancies if d["abc_class"] == "A"]
        if a_class_issues:
            recs.append(
                f"{len(a_class_issues)} A-class (high-value) items have discrepancies. "
                "These should be recounted and reconciled within 48 hours."
            )

        if total_variance_value > 10000:
            recs.append(
                f"Total variance value is ${total_variance_value:,.2f}. "
                "Consider a full physical inventory to reset baseline."
            )

        # Phantom inventory check
        phantom_candidates = [d for d in discrepancies if d["variance"] < 0 and abs(d["variance_pct"]) > 20]
        if phantom_candidates:
            recs.append(
                f"{len(phantom_candidates)} items may be phantom inventory (system shows stock but not on shelf). "
                "Walk the sales floor to verify shelf presence."
            )

        return recs
