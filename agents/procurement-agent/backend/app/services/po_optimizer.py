"""Purchase order optimization service.

Capabilities:
  - PO consolidation: merge multiple small POs to same vendor for volume discount
  - Blanket orders: set up master agreements for recurring purchases
  - Payment term optimization: early payment discount analysis (2/10 net 30 = 36.7% APR)
  - Volume discount optimization: order quantity to hit next price break
  - Timing optimization: coordinate orders for full truck loads
  - Split award: divide volume among multiple suppliers for risk vs savings balance
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional


@dataclass
class POItem:
    """A purchase order for optimization analysis."""
    po_id: str
    vendor_id: str
    vendor_name: str
    category: str
    items: list[dict[str, Any]]  # {description, quantity, unit_price}
    total_amount: float
    payment_terms: str = "net 30"
    delivery_date: Optional[datetime] = None
    created_date: Optional[datetime] = None
    business_unit: str = ""
    cost_center: str = ""
    is_recurring: bool = False
    frequency_days: int = 0  # 0 = one-time


@dataclass
class VolumeBreak:
    """A price break threshold."""
    min_quantity: float
    unit_price: float
    discount_pct: float = 0.0


@dataclass
class ConsolidationOpportunity:
    """A PO consolidation recommendation."""
    vendor_id: str
    vendor_name: str
    po_ids: list[str]
    current_total: float
    consolidated_total: float
    estimated_savings: float
    savings_pct: float
    rationale: str


@dataclass
class BlanketOrderRecommendation:
    """Recommendation to set up a blanket/master order."""
    vendor_id: str
    vendor_name: str
    category: str
    annual_spend: float
    order_frequency: int  # orders per year
    recommended_blanket_value: float
    estimated_savings: float
    rationale: str


@dataclass
class PaymentTermOptimization:
    """Early payment discount analysis."""
    vendor_name: str
    current_terms: str
    discount_terms: str
    discount_rate: float
    discount_days: int
    full_term_days: int
    annualized_rate: float
    annual_spend: float
    annual_discount_value: float
    recommendation: str


@dataclass
class OptimizationResult:
    """Complete PO optimization results."""
    consolidation_opportunities: list[ConsolidationOpportunity] = field(default_factory=list)
    blanket_recommendations: list[BlanketOrderRecommendation] = field(default_factory=list)
    payment_optimizations: list[PaymentTermOptimization] = field(default_factory=list)
    volume_discount_opportunities: list[dict[str, Any]] = field(default_factory=list)
    timing_recommendations: list[dict[str, Any]] = field(default_factory=list)
    split_award_analysis: list[dict[str, Any]] = field(default_factory=list)
    total_estimated_savings: float = 0.0
    summary: str = ""


def identify_consolidation(
    orders: list[POItem],
    min_orders_to_consolidate: int = 3,
    consolidation_savings_pct: float = 0.05,
) -> list[ConsolidationOpportunity]:
    """Identify POs that can be consolidated for volume discounts.

    Groups POs by vendor and suggests consolidation where multiple small orders
    could be combined into fewer, larger orders.
    """
    # Group POs by vendor
    by_vendor: dict[str, list[POItem]] = defaultdict(list)
    for order in orders:
        by_vendor[order.vendor_id].append(order)

    opportunities = []
    for vendor_id, vendor_orders in by_vendor.items():
        if len(vendor_orders) < min_orders_to_consolidate:
            continue

        current_total = sum(o.total_amount for o in vendor_orders)
        # Volume discount increases with order size
        dynamic_savings_pct = min(consolidation_savings_pct * (1 + len(vendor_orders) * 0.1), 0.15)
        estimated_savings = round(current_total * dynamic_savings_pct, 2)

        opportunities.append(ConsolidationOpportunity(
            vendor_id=vendor_id,
            vendor_name=vendor_orders[0].vendor_name,
            po_ids=[o.po_id for o in vendor_orders],
            current_total=round(current_total, 2),
            consolidated_total=round(current_total - estimated_savings, 2),
            estimated_savings=estimated_savings,
            savings_pct=round(dynamic_savings_pct * 100, 2),
            rationale=(
                f"Consolidate {len(vendor_orders)} POs (${current_total:,.0f} total) "
                f"into fewer orders for ~{dynamic_savings_pct*100:.1f}% volume discount."
            ),
        ))

    opportunities.sort(key=lambda o: o.estimated_savings, reverse=True)
    return opportunities


def recommend_blanket_orders(
    orders: list[POItem],
    min_annual_spend: float = 50000.0,
    min_frequency: int = 4,
    blanket_savings_pct: float = 0.08,
) -> list[BlanketOrderRecommendation]:
    """Recommend blanket/framework agreements for recurring purchases.

    Criteria: sufficient annual spend AND high enough order frequency.
    """
    # Aggregate by vendor + category
    vendor_cat: dict[tuple[str, str, str], list[POItem]] = defaultdict(list)
    for order in orders:
        key = (order.vendor_id, order.vendor_name, order.category)
        vendor_cat[key].append(order)

    recommendations = []
    for (vid, vname, cat), v_orders in vendor_cat.items():
        annual_spend = sum(o.total_amount for o in v_orders)
        frequency = len(v_orders)

        if annual_spend < min_annual_spend or frequency < min_frequency:
            continue

        savings = round(annual_spend * blanket_savings_pct, 2)
        blanket_value = round(annual_spend * 1.10, 2)  # 10% buffer

        recommendations.append(BlanketOrderRecommendation(
            vendor_id=vid,
            vendor_name=vname,
            category=cat,
            annual_spend=round(annual_spend, 2),
            order_frequency=frequency,
            recommended_blanket_value=blanket_value,
            estimated_savings=savings,
            rationale=(
                f"Set up blanket order for {cat} with {vname}: "
                f"{frequency} orders/year totaling ${annual_spend:,.0f}. "
                f"Estimated savings of ${savings:,.0f} ({blanket_savings_pct*100:.0f}%) "
                f"through volume commitment and reduced processing costs."
            ),
        ))

    recommendations.sort(key=lambda r: r.estimated_savings, reverse=True)
    return recommendations


def calculate_early_payment_apr(
    discount_pct: float,
    discount_days: int,
    full_term_days: int,
) -> float:
    """Calculate annualized rate of return for early payment discount.

    Formula: APR = (discount / (1 - discount)) * (365 / (full_term - discount_days))

    Example: 2/10 net 30 = (0.02/0.98) * (365/20) = 37.2% APR
    """
    if full_term_days <= discount_days or discount_pct <= 0:
        return 0.0

    discount_decimal = discount_pct / 100.0
    days_accelerated = full_term_days - discount_days

    apr = (discount_decimal / (1 - discount_decimal)) * (365.0 / days_accelerated)
    return round(apr * 100, 2)  # Return as percentage


def optimize_payment_terms(
    vendors: list[dict[str, Any]],
    cost_of_capital: float = 8.0,  # Company's cost of capital (%)
) -> list[PaymentTermOptimization]:
    """Analyze early payment discount opportunities across vendors.

    Take discount if APR > cost of capital (i.e., cheaper to pay early than borrow).
    """
    optimizations = []

    for vendor in vendors:
        discount_pct = vendor.get("discount_pct", 0.0)
        discount_days = vendor.get("discount_days", 10)
        full_term_days = vendor.get("full_term_days", 30)
        annual_spend = vendor.get("annual_spend", 0.0)
        vendor_name = vendor.get("vendor_name", "Unknown")

        if discount_pct <= 0:
            continue

        apr = calculate_early_payment_apr(discount_pct, discount_days, full_term_days)
        annual_discount = round(annual_spend * discount_pct / 100.0, 2)

        if apr > cost_of_capital:
            recommendation = (
                f"TAKE the discount. APR of {apr:.1f}% far exceeds cost of capital ({cost_of_capital:.1f}%). "
                f"Annual savings: ${annual_discount:,.0f}."
            )
        else:
            recommendation = (
                f"SKIP the discount. APR of {apr:.1f}% is below cost of capital ({cost_of_capital:.1f}%). "
                f"Better to invest cash elsewhere and pay at net {full_term_days}."
            )

        optimizations.append(PaymentTermOptimization(
            vendor_name=vendor_name,
            current_terms=f"net {full_term_days}",
            discount_terms=f"{discount_pct}/{discount_days} net {full_term_days}",
            discount_rate=discount_pct,
            discount_days=discount_days,
            full_term_days=full_term_days,
            annualized_rate=apr,
            annual_spend=annual_spend,
            annual_discount_value=annual_discount,
            recommendation=recommendation,
        ))

    optimizations.sort(key=lambda o: o.annualized_rate, reverse=True)
    return optimizations


def optimize_volume_discounts(
    current_quantity: float,
    current_unit_price: float,
    volume_breaks: list[VolumeBreak],
    carrying_cost_pct: float = 0.15,  # Annual inventory carrying cost as % of value
    annual_demand: float = 0.0,
) -> dict[str, Any]:
    """Analyze whether ordering more to hit next price break is worthwhile.

    Considers: savings from lower price vs. increased inventory carrying cost.
    """
    if not volume_breaks:
        return {"recommendation": "No volume breaks available", "details": {}}

    sorted_breaks = sorted(volume_breaks, key=lambda b: b.min_quantity)

    # Find current and next price break
    current_break_idx = -1
    for i, vb in enumerate(sorted_breaks):
        if current_quantity >= vb.min_quantity:
            current_break_idx = i

    next_break = None
    if current_break_idx + 1 < len(sorted_breaks):
        next_break = sorted_breaks[current_break_idx + 1]

    if next_break is None:
        return {
            "recommendation": "Already at highest volume tier",
            "current_price": current_unit_price,
            "current_quantity": current_quantity,
        }

    # Calculate savings vs carrying cost
    additional_quantity = next_break.min_quantity - current_quantity
    current_total = current_quantity * current_unit_price
    new_total = next_break.min_quantity * next_break.unit_price
    price_savings = current_total - (current_quantity * next_break.unit_price)

    # Carrying cost for additional inventory
    excess_value = additional_quantity * next_break.unit_price
    if annual_demand > 0:
        months_of_excess = (additional_quantity / annual_demand) * 12
        carrying_cost = excess_value * carrying_cost_pct * (months_of_excess / 12)
    else:
        carrying_cost = excess_value * carrying_cost_pct * 0.5  # Assume 6 months

    net_benefit = price_savings - carrying_cost

    recommendation = "INCREASE order quantity" if net_benefit > 0 else "STAY at current quantity"

    return {
        "recommendation": recommendation,
        "current_quantity": current_quantity,
        "current_unit_price": current_unit_price,
        "current_total": round(current_total, 2),
        "next_break_quantity": next_break.min_quantity,
        "next_break_price": next_break.unit_price,
        "next_break_total": round(new_total, 2),
        "additional_quantity": additional_quantity,
        "price_savings": round(price_savings, 2),
        "carrying_cost": round(carrying_cost, 2),
        "net_benefit": round(net_benefit, 2),
        "details": f"Ordering {additional_quantity:.0f} more units to reach next price break "
                   f"at ${next_break.unit_price:.2f}/unit. "
                   f"Price savings: ${price_savings:,.2f}, Carrying cost: ${carrying_cost:,.2f}, "
                   f"Net benefit: ${net_benefit:,.2f}.",
    }


def recommend_timing(
    orders: list[POItem],
    ftl_value: float = 25000.0,  # Full truckload value threshold
) -> list[dict[str, Any]]:
    """Recommend order timing to minimize freight costs.

    Groups orders by vendor and suggests timing coordination for FTL shipments.
    """
    by_vendor: dict[str, list[POItem]] = defaultdict(list)
    for order in orders:
        by_vendor[order.vendor_id].append(order)

    recommendations = []
    for vendor_id, vendor_orders in by_vendor.items():
        # Find orders below FTL threshold
        small_orders = [o for o in vendor_orders if o.total_amount < ftl_value]
        if len(small_orders) < 2:
            continue

        total_small = sum(o.total_amount for o in small_orders)
        combined_loads = math.ceil(total_small / ftl_value)
        individual_freight = len(small_orders) * total_small * 0.05  # ~5% freight on LTL
        combined_freight = combined_loads * ftl_value * 0.03  # ~3% freight on FTL
        savings = max(0, individual_freight - combined_freight)

        if savings > 0:
            recommendations.append({
                "vendor_id": vendor_id,
                "vendor_name": small_orders[0].vendor_name,
                "current_shipments": len(small_orders),
                "recommended_shipments": combined_loads,
                "total_value": round(total_small, 2),
                "estimated_freight_savings": round(savings, 2),
                "rationale": (
                    f"Coordinate {len(small_orders)} LTL shipments into {combined_loads} FTL. "
                    f"Estimated freight savings: ${savings:,.0f}."
                ),
            })

    recommendations.sort(key=lambda r: r["estimated_freight_savings"], reverse=True)
    return recommendations


def analyze_split_award(
    total_volume: float,
    vendors: list[dict[str, Any]],
    risk_tolerance: str = "medium",  # low, medium, high
) -> dict[str, Any]:
    """Analyze split award vs sole source for a category.

    Balances: consolidation savings vs concentration risk.
    Vendors: list of {name, unit_price, quality_score, risk_score, max_capacity}
    """
    if not vendors or total_volume <= 0:
        return {"recommendation": "Insufficient data for split analysis"}

    # Sort by unit price for sole-source baseline
    sorted_by_price = sorted(vendors, key=lambda v: v.get("unit_price", float("inf")))
    best_price_vendor = sorted_by_price[0]
    sole_source_cost = total_volume * best_price_vendor["unit_price"]

    # Split scenarios
    risk_splits = {
        "low": [0.70, 0.30],       # 70/30 split (risk averse)
        "medium": [0.60, 0.40],    # 60/40 split
        "high": [0.80, 0.20],      # 80/20 split (more consolidated)
    }

    split_ratios = risk_splits.get(risk_tolerance, risk_splits["medium"])

    # Calculate split cost (top 2 vendors by quality-adjusted price)
    scored_vendors = sorted(
        vendors,
        key=lambda v: v.get("unit_price", 0) * (1 - v.get("quality_score", 50) / 200),
    )

    if len(scored_vendors) < 2:
        return {
            "recommendation": "sole_source",
            "rationale": "Only one viable vendor available",
            "sole_source_cost": round(sole_source_cost, 2),
        }

    primary = scored_vendors[0]
    secondary = scored_vendors[1]

    primary_volume = total_volume * split_ratios[0]
    secondary_volume = total_volume * split_ratios[1]
    split_cost = (primary_volume * primary["unit_price"]) + (secondary_volume * secondary["unit_price"])
    cost_premium = split_cost - sole_source_cost
    cost_premium_pct = round(cost_premium / sole_source_cost * 100, 2) if sole_source_cost else 0

    return {
        "recommendation": "split_award" if cost_premium_pct < 5 else "sole_source",
        "sole_source": {
            "vendor": best_price_vendor["name"],
            "total_cost": round(sole_source_cost, 2),
            "risk_note": "Full concentration risk with single vendor",
        },
        "split_award": {
            "primary": {"vendor": primary["name"], "share_pct": split_ratios[0] * 100, "cost": round(primary_volume * primary["unit_price"], 2)},
            "secondary": {"vendor": secondary["name"], "share_pct": split_ratios[1] * 100, "cost": round(secondary_volume * secondary["unit_price"], 2)},
            "total_cost": round(split_cost, 2),
            "cost_premium": round(cost_premium, 2),
            "cost_premium_pct": cost_premium_pct,
        },
        "rationale": (
            f"Split award costs ${cost_premium:,.0f} more ({cost_premium_pct:.1f}%) "
            f"but reduces concentration risk. "
            f"{'Recommended for risk mitigation.' if cost_premium_pct < 5 else 'Premium too high; consider sole source.'}"
        ),
    }


def optimize_orders(orders: list[POItem], **kwargs: Any) -> OptimizationResult:
    """Run full PO optimization analysis."""
    result = OptimizationResult()

    result.consolidation_opportunities = identify_consolidation(orders)
    result.blanket_recommendations = recommend_blanket_orders(orders)
    result.timing_recommendations = recommend_timing(orders)

    # Calculate total estimated savings
    result.total_estimated_savings = (
        sum(o.estimated_savings for o in result.consolidation_opportunities)
        + sum(r.estimated_savings for r in result.blanket_recommendations)
        + sum(t.get("estimated_freight_savings", 0) for t in result.timing_recommendations)
    )
    result.total_estimated_savings = round(result.total_estimated_savings, 2)

    result.summary = (
        f"Identified {len(result.consolidation_opportunities)} consolidation opportunities, "
        f"{len(result.blanket_recommendations)} blanket order candidates, and "
        f"{len(result.timing_recommendations)} timing optimizations. "
        f"Total estimated savings: ${result.total_estimated_savings:,.0f}."
    )

    return result
