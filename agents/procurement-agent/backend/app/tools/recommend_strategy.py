"""Tool: Category strategy recommendation using Kraljic matrix and market analysis."""
from __future__ import annotations

from typing import Any

TOOL_DEFINITION = {
    "name": "recommend_strategy",
    "description": (
        "Recommend a procurement category strategy based on the Kraljic matrix "
        "(supply risk vs. profit impact). Provides sourcing strategy, supplier management "
        "approach, and negotiation tactics for the category."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "category_name": {"type": "string", "description": "Name of the procurement category"},
            "annual_spend": {"type": "number", "description": "Annual spend in this category"},
            "supply_risk": {"type": "number", "description": "Supply risk score 0-100 (complexity, few suppliers, etc.)"},
            "profit_impact": {"type": "number", "description": "Profit impact score 0-100 (spend value, margin impact)"},
            "current_vendor_count": {"type": "integer", "description": "Number of current vendors"},
            "market_vendor_count": {"type": "integer", "description": "Number of available vendors in market"},
            "contract_expiry_months": {"type": "integer", "description": "Months until current contract expires"},
            "quality_importance": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
            "switching_cost": {"type": "string", "enum": ["low", "medium", "high"]},
        },
        "required": ["category_name", "annual_spend", "supply_risk", "profit_impact"],
    },
}


def _classify_kraljic(supply_risk: float, profit_impact: float) -> str:
    """Classify category in Kraljic matrix quadrant."""
    if supply_risk >= 50 and profit_impact >= 50:
        return "strategic"      # High risk, high impact
    elif supply_risk >= 50 and profit_impact < 50:
        return "bottleneck"     # High risk, low impact
    elif supply_risk < 50 and profit_impact >= 50:
        return "leverage"       # Low risk, high impact
    else:
        return "non_critical"   # Low risk, low impact


STRATEGIES: dict[str, dict[str, Any]] = {
    "strategic": {
        "quadrant": "Strategic",
        "sourcing_approach": "Partnership / Strategic alliance",
        "supplier_management": "Close collaboration, joint development, long-term agreements",
        "negotiation_style": "Win-win negotiation, total value focus",
        "contract_type": "Multi-year strategic partnership agreement",
        "typical_actions": [
            "Develop strategic partnership with top 1-2 suppliers",
            "Invest in joint innovation and continuous improvement programs",
            "Implement VMI (Vendor Managed Inventory) or consignment",
            "Establish executive-level relationship management",
            "Create mutual dependency through shared investments",
            "Develop detailed BCP (Business Continuity Plan)",
            "Regular QBRs (Quarterly Business Reviews) with scorecards",
        ],
        "risk_mitigation": [
            "Maintain qualified backup supplier (even if dormant)",
            "Hold safety stock at 2-4 weeks of demand",
            "Invest in demand forecasting accuracy",
            "Contract with price adjustment mechanisms tied to indices",
        ],
    },
    "leverage": {
        "quadrant": "Leverage",
        "sourcing_approach": "Competitive bidding / Volume consolidation",
        "supplier_management": "Performance-based management, regular market testing",
        "negotiation_style": "Aggressive price negotiation, leverage volume",
        "contract_type": "1-2 year contracts with competitive renewal",
        "typical_actions": [
            "Consolidate spend with 2-3 preferred vendors for volume leverage",
            "Run competitive RFPs every 1-2 years to ensure market pricing",
            "Implement reverse auctions for commoditized items",
            "Standardize specifications to increase competition",
            "Negotiate volume rebates and early payment discounts",
            "Use should-cost modeling in negotiations",
            "Benchmark prices quarterly against market indices",
        ],
        "risk_mitigation": [
            "Maintain 2-3 qualified suppliers",
            "Use dual or multi-source strategy",
            "Include change-of-control clauses in contracts",
        ],
    },
    "bottleneck": {
        "quadrant": "Bottleneck",
        "sourcing_approach": "Supply security / Risk management",
        "supplier_management": "Close monitoring, alternative development",
        "negotiation_style": "Collaborative, focus on supply assurance",
        "contract_type": "Longer-term supply agreements with guaranteed capacity",
        "typical_actions": [
            "Secure long-term supply agreements with capacity reservations",
            "Actively develop and qualify alternative suppliers",
            "Invest in substitute material or technology R&D",
            "Increase safety stock levels",
            "Collaborate with supplier on capacity planning",
            "Monitor supplier financial health closely",
            "Consider vertical integration for critical items",
        ],
        "risk_mitigation": [
            "Build strategic buffer stock (4-8 weeks)",
            "Develop alternative materials or specifications",
            "Qualify regional alternative suppliers",
            "Implement supplier early warning system",
        ],
    },
    "non_critical": {
        "quadrant": "Non-Critical (Routine)",
        "sourcing_approach": "Simplify and automate",
        "supplier_management": "Minimal touch, catalog/P-card programs",
        "negotiation_style": "Standardized terms, minimal negotiation",
        "contract_type": "Blanket orders, catalogs, P-card programs",
        "typical_actions": [
            "Simplify purchasing process with catalogs and P-cards",
            "Consolidate tail spend with fewer preferred vendors",
            "Automate ordering through punch-out catalogs or e-procurement",
            "Standardize products to reduce SKU proliferation",
            "Implement blanket orders to reduce PO processing costs",
            "Consider marketplace or vendor consolidator solutions",
            "Reduce vendor base aggressively (target 80% reduction)",
        ],
        "risk_mitigation": [
            "Maintain at least 2 approved sources",
            "Standard vendor qualification is sufficient",
            "Monitor by exception only",
        ],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute category strategy recommendation tool."""
    supply_risk = params.get("supply_risk", 50.0)
    profit_impact = params.get("profit_impact", 50.0)
    category = params["category_name"]
    annual_spend = params["annual_spend"]

    quadrant = _classify_kraljic(supply_risk, profit_impact)
    strategy = STRATEGIES[quadrant]

    # Customize based on additional inputs
    recommendations = list(strategy["typical_actions"])
    risk_actions = list(strategy["risk_mitigation"])

    current_vendors = params.get("current_vendor_count", 0)
    market_vendors = params.get("market_vendor_count", 0)

    # Vendor count analysis
    if quadrant in ("leverage", "non_critical") and current_vendors > 10:
        recommendations.insert(0, f"Reduce vendor base from {current_vendors} to 3-5 preferred suppliers")
    elif quadrant == "strategic" and current_vendors > 3:
        recommendations.insert(0, f"Consolidate from {current_vendors} to 1-2 strategic partners")

    if market_vendors and market_vendors < 3 and quadrant != "bottleneck":
        risk_actions.insert(0, "Limited market alternatives. Treat supply risk as higher than scored")

    # Contract timing
    expiry = params.get("contract_expiry_months")
    timing_note = ""
    if expiry is not None:
        if expiry <= 3:
            timing_note = f"URGENT: Contract expires in {expiry} months. Begin RFP process immediately."
        elif expiry <= 6:
            timing_note = f"Contract expires in {expiry} months. Start sourcing process now."
        elif expiry <= 12:
            timing_note = f"Contract renewal in {expiry} months. Begin market analysis and strategy development."

    # Switching cost consideration
    switching = params.get("switching_cost", "medium")
    if switching == "high" and quadrant == "leverage":
        recommendations.append(
            "Despite leverage positioning, high switching costs limit competitive pressure. "
            "Focus on should-cost negotiation rather than switching threats."
        )

    return {
        "category": category,
        "annual_spend": annual_spend,
        "supply_risk_score": supply_risk,
        "profit_impact_score": profit_impact,
        "kraljic_quadrant": strategy["quadrant"],
        "sourcing_approach": strategy["sourcing_approach"],
        "supplier_management": strategy["supplier_management"],
        "negotiation_style": strategy["negotiation_style"],
        "contract_type": strategy["contract_type"],
        "recommended_actions": recommendations,
        "risk_mitigation": risk_actions,
        "timing_note": timing_note,
        "current_vendors": current_vendors,
        "market_vendors": market_vendors,
    }
