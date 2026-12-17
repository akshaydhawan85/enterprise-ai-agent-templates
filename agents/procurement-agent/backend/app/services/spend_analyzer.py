"""Spend analytics service: spend cube, maverick spend detection, tail spend,
savings opportunity identification, and spend-under-management tracking.

Key concepts:
  - Spend cube: 3D analysis by category x vendor x business unit (or time, geo)
  - UNSPSC: United Nations Standard Products and Services Code classification
  - Maverick spend: purchases outside contracted terms or preferred vendors
  - Tail spend: many small transactions, fragmented vendor base (80% of vendors = 20% of spend)
  - Spend under management: % of total spend actively managed by procurement
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class SpendItem:
    """A single spend transaction."""
    vendor_id: str
    vendor_name: str
    amount: float
    category: str
    subcategory: str = ""
    unspsc_code: str = ""
    business_unit: str = ""
    cost_center: str = ""
    geography: str = ""
    is_contracted: bool = False
    is_preferred_vendor: bool = False
    transaction_date: Optional[datetime] = None
    fiscal_year: int = 0
    fiscal_quarter: int = 0
    budget_amount: float = 0.0
    po_number: str = ""


@dataclass
class SpendCubeResult:
    """Result of a spend cube analysis."""
    total_spend: float = 0.0
    by_category: dict[str, float] = field(default_factory=dict)
    by_vendor: dict[str, float] = field(default_factory=dict)
    by_business_unit: dict[str, float] = field(default_factory=dict)
    by_geography: dict[str, float] = field(default_factory=dict)
    by_quarter: dict[str, float] = field(default_factory=dict)
    cube: dict[str, dict[str, float]] = field(default_factory=dict)
    top_vendors: list[dict[str, Any]] = field(default_factory=list)
    top_categories: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class MaverickSpendResult:
    """Result of maverick spend analysis."""
    total_maverick: float = 0.0
    maverick_pct: float = 0.0
    by_category: dict[str, float] = field(default_factory=dict)
    by_vendor: dict[str, float] = field(default_factory=dict)
    transactions: list[dict[str, Any]] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class TailSpendResult:
    """Result of tail spend analysis."""
    total_tail_spend: float = 0.0
    tail_spend_pct: float = 0.0
    tail_vendor_count: int = 0
    total_vendor_count: int = 0
    tail_vendor_pct: float = 0.0
    tail_transactions: int = 0
    avg_tail_transaction: float = 0.0
    consolidation_opportunities: list[dict[str, Any]] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class SavingsOpportunity:
    """An identified savings opportunity."""
    opportunity_type: str  # consolidation, renegotiation, demand_management, spec_change, process
    description: str
    category: str
    estimated_savings: float
    confidence: str  # high, medium, low
    effort: str  # low, medium, high
    timeline_months: int = 0
    affected_vendors: list[str] = field(default_factory=list)


def build_spend_cube(items: list[SpendItem]) -> SpendCubeResult:
    """Build a multidimensional spend cube from transaction data.

    Aggregates spend by category, vendor, business unit, geography, and quarter.
    Also builds cross-dimensional view (category x vendor).
    """
    result = SpendCubeResult()

    by_cat: dict[str, float] = defaultdict(float)
    by_vendor: dict[str, float] = defaultdict(float)
    by_bu: dict[str, float] = defaultdict(float)
    by_geo: dict[str, float] = defaultdict(float)
    by_quarter: dict[str, float] = defaultdict(float)
    cube: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for item in items:
        result.total_spend += item.amount
        by_cat[item.category] += item.amount
        by_vendor[item.vendor_name] += item.amount
        if item.business_unit:
            by_bu[item.business_unit] += item.amount
        if item.geography:
            by_geo[item.geography] += item.amount
        qk = f"{item.fiscal_year}-Q{item.fiscal_quarter}" if item.fiscal_quarter else str(item.fiscal_year)
        by_quarter[qk] += item.amount
        cube[item.category][item.vendor_name] += item.amount

    result.by_category = dict(sorted(by_cat.items(), key=lambda x: x[1], reverse=True))
    result.by_vendor = dict(sorted(by_vendor.items(), key=lambda x: x[1], reverse=True))
    result.by_business_unit = dict(sorted(by_bu.items(), key=lambda x: x[1], reverse=True))
    result.by_geography = dict(sorted(by_geo.items(), key=lambda x: x[1], reverse=True))
    result.by_quarter = dict(sorted(by_quarter.items()))
    result.cube = {k: dict(v) for k, v in cube.items()}

    # Top 10 vendors with share
    result.top_vendors = [
        {"vendor": v, "spend": s, "share_pct": round(s / result.total_spend * 100, 2) if result.total_spend else 0}
        for v, s in list(result.by_vendor.items())[:10]
    ]

    # Top categories
    result.top_categories = [
        {"category": c, "spend": s, "share_pct": round(s / result.total_spend * 100, 2) if result.total_spend else 0}
        for c, s in list(result.by_category.items())[:10]
    ]

    return result


def detect_maverick_spend(
    items: list[SpendItem],
    total_spend: Optional[float] = None,
) -> MaverickSpendResult:
    """Detect maverick (non-compliant) spend.

    Maverick spend = purchases not on contract AND not with preferred vendors.
    """
    result = MaverickSpendResult()
    if total_spend is None:
        total_spend = sum(i.amount for i in items)

    mav_by_cat: dict[str, float] = defaultdict(float)
    mav_by_vendor: dict[str, float] = defaultdict(float)

    for item in items:
        is_maverick = not item.is_contracted and not item.is_preferred_vendor
        if is_maverick:
            result.total_maverick += item.amount
            mav_by_cat[item.category] += item.amount
            mav_by_vendor[item.vendor_name] += item.amount
            result.transactions.append({
                "vendor": item.vendor_name,
                "amount": item.amount,
                "category": item.category,
                "business_unit": item.business_unit,
            })

    result.maverick_pct = round(result.total_maverick / total_spend * 100, 2) if total_spend else 0.0
    result.by_category = dict(sorted(mav_by_cat.items(), key=lambda x: x[1], reverse=True))
    result.by_vendor = dict(sorted(mav_by_vendor.items(), key=lambda x: x[1], reverse=True))

    # Recommendations
    if result.maverick_pct > 20:
        result.recommendations.append(
            "Maverick spend exceeds 20%. Consider mandatory purchase order policies and "
            "procurement training for business units."
        )
    if mav_by_cat:
        top_cat = list(mav_by_cat.keys())[0]
        result.recommendations.append(
            f"Category '{top_cat}' has the highest maverick spend. Establish framework "
            "agreements with preferred vendors in this category."
        )
    for vendor, amount in list(mav_by_vendor.items())[:3]:
        result.recommendations.append(
            f"Vendor '{vendor}' has ${amount:,.0f} in non-contracted spend. "
            "Evaluate for preferred vendor status or contract negotiation."
        )

    return result


def analyze_tail_spend(
    items: list[SpendItem],
    tail_threshold_pct: float = 20.0,
    small_transaction_threshold: float = 5000.0,
) -> TailSpendResult:
    """Analyze tail spend: small, fragmented purchases.

    Tail spend = the bottom X% of spend that involves the most vendors.
    Pareto principle: 80% of vendors typically account for only 20% of spend.
    """
    result = TailSpendResult()
    total_spend = sum(i.amount for i in items)
    if total_spend == 0:
        return result

    # Aggregate by vendor
    vendor_spend: dict[str, float] = defaultdict(float)
    vendor_transactions: dict[str, int] = defaultdict(int)
    for item in items:
        vendor_spend[item.vendor_name] += item.amount
        vendor_transactions[item.vendor_name] += 1

    # Sort vendors by spend descending
    sorted_vendors = sorted(vendor_spend.items(), key=lambda x: x[1], reverse=True)
    result.total_vendor_count = len(sorted_vendors)

    # Find the cutoff where top vendors cover (100 - tail_threshold_pct)% of spend
    cumulative = 0.0
    strategic_cutoff = total_spend * (1.0 - tail_threshold_pct / 100.0)
    tail_vendors = []

    for vendor, spend in sorted_vendors:
        cumulative += spend
        if cumulative > strategic_cutoff:
            tail_vendors.append((vendor, spend))
            result.total_tail_spend += spend
            result.tail_transactions += vendor_transactions[vendor]

    result.tail_vendor_count = len(tail_vendors)
    result.tail_spend_pct = round(result.total_tail_spend / total_spend * 100, 2)
    result.tail_vendor_pct = round(
        result.tail_vendor_count / result.total_vendor_count * 100, 2
    ) if result.total_vendor_count else 0.0
    result.avg_tail_transaction = (
        round(result.total_tail_spend / result.tail_transactions, 2)
        if result.tail_transactions else 0.0
    )

    # Group tail vendors by category for consolidation opportunities
    category_tail: dict[str, list[str]] = defaultdict(list)
    for item in items:
        if item.vendor_name in {v[0] for v in tail_vendors}:
            category_tail[item.category].append(item.vendor_name)

    for cat, vendors in category_tail.items():
        unique_vendors = list(set(vendors))
        if len(unique_vendors) >= 3:
            cat_spend = sum(
                vendor_spend[v] for v in unique_vendors if v in vendor_spend
            )
            result.consolidation_opportunities.append({
                "category": cat,
                "vendor_count": len(unique_vendors),
                "total_spend": round(cat_spend, 2),
                "estimated_savings_pct": 15.0,  # Typical consolidation savings
                "estimated_savings": round(cat_spend * 0.15, 2),
            })

    # Recommendations
    if result.tail_vendor_pct > 60:
        result.recommendations.append(
            f"{result.tail_vendor_count} vendors ({result.tail_vendor_pct:.0f}% of total) "
            f"account for only {result.tail_spend_pct:.0f}% of spend. "
            "Aggressive vendor rationalization recommended."
        )
    if result.avg_tail_transaction < small_transaction_threshold:
        result.recommendations.append(
            f"Average tail transaction is ${result.avg_tail_transaction:,.0f}. "
            "Consider P-card programs or catalogs for small purchases."
        )
    if result.consolidation_opportunities:
        total_savings = sum(o["estimated_savings"] for o in result.consolidation_opportunities)
        result.recommendations.append(
            f"Consolidation across {len(result.consolidation_opportunities)} categories "
            f"could save an estimated ${total_savings:,.0f}."
        )

    return result


def identify_savings_opportunities(
    items: list[SpendItem],
    cube: SpendCubeResult,
    maverick: MaverickSpendResult,
    tail: TailSpendResult,
) -> list[SavingsOpportunity]:
    """Identify savings opportunities across all spend dimensions."""
    opportunities: list[SavingsOpportunity] = []

    # 1. Vendor consolidation (from tail spend)
    for opp in tail.consolidation_opportunities:
        opportunities.append(SavingsOpportunity(
            opportunity_type="consolidation",
            description=f"Consolidate {opp['vendor_count']} vendors in {opp['category']}",
            category=opp["category"],
            estimated_savings=opp["estimated_savings"],
            confidence="medium",
            effort="medium",
            timeline_months=6,
        ))

    # 2. Maverick spend capture
    if maverick.total_maverick > 0:
        for cat, amount in list(maverick.by_category.items())[:5]:
            savings = amount * 0.10  # 10% savings by bringing under contract
            opportunities.append(SavingsOpportunity(
                opportunity_type="renegotiation",
                description=f"Bring maverick spend in {cat} under contract",
                category=cat,
                estimated_savings=round(savings, 2),
                confidence="high",
                effort="low",
                timeline_months=3,
            ))

    # 3. Volume leverage: identify categories with enough spend for better pricing
    for cat, spend in cube.by_category.items():
        if spend > 500000:  # $500K+ categories worth renegotiating
            # Count vendors in category
            vendors_in_cat = set()
            for item in items:
                if item.category == cat:
                    vendors_in_cat.add(item.vendor_name)
            if len(vendors_in_cat) >= 2:
                savings = spend * 0.05  # Conservative 5% through competitive bidding
                opportunities.append(SavingsOpportunity(
                    opportunity_type="renegotiation",
                    description=f"Competitive rebid for {cat} (${spend:,.0f} spend, {len(vendors_in_cat)} vendors)",
                    category=cat,
                    estimated_savings=round(savings, 2),
                    confidence="medium",
                    effort="high",
                    timeline_months=6,
                    affected_vendors=list(vendors_in_cat)[:5],
                ))

    # 4. Demand management for high-spend categories
    for cat, spend in list(cube.by_category.items())[:3]:
        opportunities.append(SavingsOpportunity(
            opportunity_type="demand_management",
            description=f"Review specifications and demand patterns in {cat}",
            category=cat,
            estimated_savings=round(spend * 0.03, 2),  # 3% through demand optimization
            confidence="low",
            effort="medium",
            timeline_months=9,
        ))

    # Sort by estimated savings descending
    opportunities.sort(key=lambda o: o.estimated_savings, reverse=True)
    return opportunities


def calculate_spend_under_management(items: list[SpendItem]) -> dict[str, float]:
    """Calculate the percentage of spend under active procurement management.

    Spend under management = contracted spend + preferred vendor spend.
    """
    total = sum(i.amount for i in items)
    managed = sum(i.amount for i in items if i.is_contracted or i.is_preferred_vendor)

    return {
        "total_spend": round(total, 2),
        "managed_spend": round(managed, 2),
        "unmanaged_spend": round(total - managed, 2),
        "managed_pct": round(managed / total * 100, 2) if total else 0.0,
    }


def year_over_year_comparison(
    current_items: list[SpendItem],
    prior_items: list[SpendItem],
) -> dict[str, Any]:
    """Compare current year spend vs prior year by category and vendor."""
    current_by_cat: dict[str, float] = defaultdict(float)
    prior_by_cat: dict[str, float] = defaultdict(float)

    for item in current_items:
        current_by_cat[item.category] += item.amount
    for item in prior_items:
        prior_by_cat[item.category] += item.amount

    current_total = sum(current_by_cat.values())
    prior_total = sum(prior_by_cat.values())

    category_comparison = []
    all_cats = set(current_by_cat.keys()) | set(prior_by_cat.keys())
    for cat in sorted(all_cats):
        curr = current_by_cat.get(cat, 0.0)
        prev = prior_by_cat.get(cat, 0.0)
        change = curr - prev
        change_pct = round(change / prev * 100, 2) if prev else (100.0 if curr > 0 else 0.0)
        category_comparison.append({
            "category": cat,
            "current_spend": round(curr, 2),
            "prior_spend": round(prev, 2),
            "change": round(change, 2),
            "change_pct": change_pct,
        })

    total_change = current_total - prior_total
    total_change_pct = round(total_change / prior_total * 100, 2) if prior_total else 0.0

    return {
        "current_total": round(current_total, 2),
        "prior_total": round(prior_total, 2),
        "total_change": round(total_change, 2),
        "total_change_pct": total_change_pct,
        "category_comparison": category_comparison,
    }


def budget_variance_analysis(items: list[SpendItem]) -> dict[str, Any]:
    """Compare actual spend vs budget by category."""
    actual_by_cat: dict[str, float] = defaultdict(float)
    budget_by_cat: dict[str, float] = defaultdict(float)

    for item in items:
        actual_by_cat[item.category] += item.amount
        if item.budget_amount:
            budget_by_cat[item.category] += item.budget_amount

    variances = []
    for cat in sorted(set(actual_by_cat.keys()) | set(budget_by_cat.keys())):
        actual = actual_by_cat.get(cat, 0.0)
        budget = budget_by_cat.get(cat, 0.0)
        variance = actual - budget
        variance_pct = round(variance / budget * 100, 2) if budget else 0.0
        status = "under_budget" if variance < 0 else ("on_budget" if variance == 0 else "over_budget")
        variances.append({
            "category": cat,
            "actual": round(actual, 2),
            "budget": round(budget, 2),
            "variance": round(variance, 2),
            "variance_pct": variance_pct,
            "status": status,
        })

    return {"variances": variances}
