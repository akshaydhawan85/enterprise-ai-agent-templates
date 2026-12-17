"""Markdown management engine — sell-through, cadence, clearance optimization, GMROI."""

from __future__ import annotations

import logging
import math
import uuid
from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session_context
from app.models import Product, Markdown

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Sell-through analysis
# ---------------------------------------------------------------------------


def calculate_sell_through(units_sold: int, units_received: int) -> float:
    """Sell-through rate = units sold / units received x 100%."""
    if units_received == 0:
        return 0.0
    return round((units_sold / units_received) * 100, 2)


def sell_through_targets_by_week() -> dict[int, float]:
    """Standard sell-through targets by week since receipt.

    These represent industry-standard seasonal merchandise sell-through pacing:
      Week 4:  40%
      Week 8:  65%
      Week 12: 80%
      Week 16: 90%
      Week 20: 95%
    """
    return {
        1: 12.0, 2: 22.0, 3: 32.0, 4: 40.0,
        5: 46.0, 6: 52.0, 7: 58.0, 8: 65.0,
        9: 69.0, 10: 73.0, 11: 76.0, 12: 80.0,
        13: 83.0, 14: 85.0, 15: 87.0, 16: 90.0,
        17: 91.5, 18: 93.0, 19: 94.0, 20: 95.0,
    }


def assess_sell_through_health(
    current_sell_through_pct: float,
    weeks_on_hand: int,
) -> dict[str, Any]:
    """Assess whether sell-through is on target, ahead, or behind schedule.

    Returns health status and recommended action.
    """
    targets = sell_through_targets_by_week()
    target = targets.get(weeks_on_hand, targets.get(20, 95.0))

    variance = current_sell_through_pct - target

    if variance >= 5:
        status = "ahead"
        action = "hold_price"
        urgency = "low"
    elif variance >= -5:
        status = "on_track"
        action = "monitor"
        urgency = "low"
    elif variance >= -15:
        status = "behind"
        action = "initial_markdown"
        urgency = "medium"
    else:
        status = "critical"
        action = "deep_markdown"
        urgency = "high"

    return {
        "status": status,
        "target_pct": target,
        "actual_pct": current_sell_through_pct,
        "variance_pct": round(variance, 1),
        "recommended_action": action,
        "urgency": urgency,
        "weeks_on_hand": weeks_on_hand,
    }


# ---------------------------------------------------------------------------
# Weeks of supply
# ---------------------------------------------------------------------------


def calculate_weeks_of_supply(
    current_inventory: int,
    weekly_sell_rate: float,
) -> float:
    """Weeks of supply = current inventory / weekly sell-through rate."""
    if weekly_sell_rate <= 0:
        return float("inf") if current_inventory > 0 else 0.0
    return round(current_inventory / weekly_sell_rate, 1)


# ---------------------------------------------------------------------------
# GMROI
# ---------------------------------------------------------------------------


def calculate_gmroi(gross_margin_dollars: float, avg_inventory_cost: float) -> float:
    """Gross Margin Return on Inventory Investment.

    GMROI = Gross Margin $ / Average Inventory Cost
    - > 3.0 = excellent
    - 2.0-3.0 = good
    - 1.0-2.0 = needs improvement
    - < 1.0 = losing money on inventory investment
    """
    if avg_inventory_cost <= 0:
        return 0.0
    return round(gross_margin_dollars / avg_inventory_cost, 2)


# ---------------------------------------------------------------------------
# Aging analysis
# ---------------------------------------------------------------------------


def aging_analysis(
    inventory_by_age_days: dict[str, int],
) -> dict[str, Any]:
    """Analyze inventory age distribution.

    Input: dict with age bucket keys and unit counts.
    Expected keys: "0-30", "31-60", "61-90", "90+"
    """
    total = sum(inventory_by_age_days.values())
    if total == 0:
        return {
            "buckets": {},
            "total_units": 0,
            "avg_age_bucket": "N/A",
            "risk_level": "none",
        }

    buckets = {}
    for bucket, units in inventory_by_age_days.items():
        buckets[bucket] = {
            "units": units,
            "pct": round(units / total * 100, 1),
        }

    # Risk assessment
    old_pct = buckets.get("90+", {}).get("pct", 0) + buckets.get("61-90", {}).get("pct", 0)
    if old_pct > 50:
        risk_level = "critical"
    elif old_pct > 30:
        risk_level = "high"
    elif old_pct > 15:
        risk_level = "moderate"
    else:
        risk_level = "low"

    return {
        "buckets": buckets,
        "total_units": total,
        "old_inventory_pct": round(old_pct, 1),
        "risk_level": risk_level,
    }


# ---------------------------------------------------------------------------
# Markdown cadence optimization
# ---------------------------------------------------------------------------


def generate_markdown_cadence(
    original_price: float,
    unit_cost: float,
    current_inventory: int,
    weekly_sell_rate: float,
    weeks_until_exit: int,
    target_sell_through_pct: float = 80.0,
    max_markdown_pct: float = 75.0,
    elasticity: float = -1.5,
) -> dict[str, Any]:
    """Generate an optimal markdown cadence schedule.

    Strategy: Earlier, shallower markdowns often outperform late, deep markdowns.

    The algorithm:
    1. Project sell-through at current price.
    2. If projected sell-through < target, schedule markdowns.
    3. Cadence: Initial (20-30%) -> Deeper (40-50%) -> Clearance (60-75%).
    4. Each markdown increases velocity based on price elasticity.
    5. Minimize total markdown dollars while achieving sell-through.
    """
    if weeks_until_exit <= 0:
        return {"error": "Season exit date is in the past or today"}

    schedule = []
    remaining_inventory = current_inventory
    total_units_to_sell = int(current_inventory * target_sell_through_pct / 100)
    total_sold = 0
    total_revenue = 0.0
    total_markdown_cost = 0.0
    current_price = original_price
    current_velocity = weekly_sell_rate

    # Standard markdown depths
    markdown_depths = [
        {"depth_pct": 20, "label": "Initial markdown"},
        {"depth_pct": 35, "label": "Second markdown"},
        {"depth_pct": 50, "label": "Third markdown"},
        {"depth_pct": 65, "label": "Clearance"},
        {"depth_pct": max_markdown_pct, "label": "Final clearance"},
    ]

    # Phase 1: Sell at regular price
    weeks_at_regular = max(1, weeks_until_exit // 4)
    for week in range(1, weeks_at_regular + 1):
        units_this_week = min(int(current_velocity), remaining_inventory)
        total_sold += units_this_week
        remaining_inventory -= units_this_week
        total_revenue += units_this_week * current_price

        schedule.append({
            "week": week,
            "price": current_price,
            "markdown_pct": 0,
            "projected_units": units_this_week,
            "cumulative_sold": total_sold,
            "remaining_inventory": remaining_inventory,
            "sell_through_pct": round(total_sold / current_inventory * 100, 1) if current_inventory > 0 else 0,
            "phase": "Regular price",
        })

        if remaining_inventory <= 0 or total_sold >= total_units_to_sell:
            break

    # Phase 2+: Apply markdowns as needed
    md_index = 0
    week_num = weeks_at_regular + 1

    while week_num <= weeks_until_exit and remaining_inventory > 0 and total_sold < total_units_to_sell and md_index < len(markdown_depths):
        md = markdown_depths[md_index]
        depth = md["depth_pct"] / 100
        new_price = round(original_price * (1 - depth), 2)

        # Ensure we don't go below cost (minimum 5% margin on clearance)
        floor_price = unit_cost * 1.05
        new_price = max(new_price, floor_price)

        # Velocity uplift from price reduction
        pct_price_drop = (current_price - new_price) / current_price * 100 if current_price > 0 else 0
        velocity_multiplier = 1 + abs(pct_price_drop * elasticity) / 100
        new_velocity = current_velocity * velocity_multiplier

        markdown_cost_per_unit = current_price - new_price
        current_price = new_price
        current_velocity = new_velocity

        # How many weeks at this markdown level
        weeks_at_level = max(1, (weeks_until_exit - week_num + 1) // (len(markdown_depths) - md_index))

        for w in range(weeks_at_level):
            if week_num > weeks_until_exit or remaining_inventory <= 0 or total_sold >= total_units_to_sell:
                break

            units_this_week = min(int(new_velocity), remaining_inventory)
            total_sold += units_this_week
            remaining_inventory -= units_this_week
            total_revenue += units_this_week * current_price
            total_markdown_cost += units_this_week * markdown_cost_per_unit

            schedule.append({
                "week": week_num,
                "price": current_price,
                "markdown_pct": round(depth * 100, 0),
                "projected_units": units_this_week,
                "cumulative_sold": total_sold,
                "remaining_inventory": remaining_inventory,
                "sell_through_pct": round(total_sold / current_inventory * 100, 1) if current_inventory > 0 else 0,
                "phase": md["label"],
            })

            week_num += 1

        md_index += 1

    final_sell_through = round(total_sold / current_inventory * 100, 1) if current_inventory > 0 else 0
    wos = calculate_weeks_of_supply(remaining_inventory, current_velocity)
    gross_margin = total_revenue - (total_sold * unit_cost)
    avg_inv_cost = (current_inventory * unit_cost) / 2
    gmroi = calculate_gmroi(gross_margin, avg_inv_cost)

    return {
        "schedule": schedule,
        "summary": {
            "total_weeks": len(schedule),
            "total_sold": total_sold,
            "remaining_inventory": remaining_inventory,
            "final_sell_through_pct": final_sell_through,
            "target_sell_through_pct": target_sell_through_pct,
            "target_met": final_sell_through >= target_sell_through_pct,
            "total_revenue": round(total_revenue, 2),
            "total_markdown_cost": round(total_markdown_cost, 2),
            "markdown_cost_pct": round(total_markdown_cost / (original_price * total_sold) * 100, 1) if total_sold > 0 else 0,
            "gross_margin": round(gross_margin, 2),
            "gmroi": gmroi,
            "weeks_of_supply_at_end": wos,
            "original_price": original_price,
            "final_price": current_price,
        },
    }


# ---------------------------------------------------------------------------
# Full markdown schedule (database-aware)
# ---------------------------------------------------------------------------


async def schedule_product_markdown(
    product_id: str,
    current_inventory_units: int,
    original_price: float,
    season_exit_date: str,
    target_sell_through_pct: float = 80.0,
    max_markdown_pct: float = 75.0,
) -> dict[str, Any]:
    """Generate a complete markdown schedule for a product."""
    async with get_session_context() as session:
        result = await session.execute(
            select(Product).where(Product.id == uuid.UUID(product_id))
        )
        product = result.scalar_one_or_none()
        if not product:
            return {"error": f"Product {product_id} not found"}

        exit_date = date.fromisoformat(season_exit_date) if isinstance(season_exit_date, str) else season_exit_date
        today = date.today()
        weeks_until_exit = max(0, (exit_date - today).days // 7)

        elasticity = product.price_elasticity if product.price_elasticity else -1.5
        weekly_sell_rate = product.weekly_velocity if product.weekly_velocity > 0 else 5.0

        cadence = generate_markdown_cadence(
            original_price=original_price,
            unit_cost=product.unit_cost,
            current_inventory=current_inventory_units,
            weekly_sell_rate=weekly_sell_rate,
            weeks_until_exit=weeks_until_exit,
            target_sell_through_pct=target_sell_through_pct,
            max_markdown_pct=max_markdown_pct,
            elasticity=elasticity,
        )

        # Build aging analysis (simulated based on weeks of supply)
        wos = calculate_weeks_of_supply(current_inventory_units, weekly_sell_rate)
        if wos > 12:
            aging = {"0-30": int(current_inventory_units * 0.15), "31-60": int(current_inventory_units * 0.20),
                     "61-90": int(current_inventory_units * 0.25), "90+": int(current_inventory_units * 0.40)}
        elif wos > 8:
            aging = {"0-30": int(current_inventory_units * 0.25), "31-60": int(current_inventory_units * 0.30),
                     "61-90": int(current_inventory_units * 0.25), "90+": int(current_inventory_units * 0.20)}
        elif wos > 4:
            aging = {"0-30": int(current_inventory_units * 0.35), "31-60": int(current_inventory_units * 0.30),
                     "61-90": int(current_inventory_units * 0.20), "90+": int(current_inventory_units * 0.15)}
        else:
            aging = {"0-30": int(current_inventory_units * 0.50), "31-60": int(current_inventory_units * 0.25),
                     "61-90": int(current_inventory_units * 0.15), "90+": int(current_inventory_units * 0.10)}

        aging_result = aging_analysis(aging)

        summary = cadence.get("summary", {})
        return {
            "product_id": product_id,
            "sku": product.sku,
            "product_name": product.name,
            "schedule": cadence.get("schedule", []),
            "projected_sell_through_pct": summary.get("final_sell_through_pct", 0),
            "projected_revenue": summary.get("total_revenue", 0),
            "total_markdown_cost": summary.get("total_markdown_cost", 0),
            "weeks_of_supply": wos,
            "gmroi": summary.get("gmroi", 0),
            "aging_analysis": aging_result,
            "rationale": (
                f"Markdown schedule for {product.name} (SKU: {product.sku}). "
                f"Starting inventory: {current_inventory_units} units at ${original_price:.2f}. "
                f"Season exit: {exit_date.isoformat()}, {weeks_until_exit} weeks remaining. "
                f"Current WOS: {wos:.1f}. "
                f"Projected sell-through: {summary.get('final_sell_through_pct', 0):.1f}% "
                f"(target: {target_sell_through_pct}%). "
                f"Total markdown cost: ${summary.get('total_markdown_cost', 0):,.0f}. "
                f"Inventory age risk: {aging_result['risk_level']}. "
                f"Strategy: {'Aggressive early markdowns needed' if aging_result['risk_level'] in ('high', 'critical') else 'Standard cadence recommended'}."
            ),
        }
