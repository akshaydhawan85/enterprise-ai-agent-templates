"""Tool: generate_sop_summary — generate an S&OP executive summary."""

from __future__ import annotations

from datetime import datetime


async def generate_sop_summary(
    products: list[dict],
    period_label: str = "Q1 2025",
) -> dict:
    """Generate an S&OP executive summary from product forecast data.

    Parameters
    ----------
    products : list of product dicts with keys:
        name, forecast_demand, forecast_revenue, accuracy_mape,
        inventory_health (str), risks (list[str]), opportunities (list[str])
    period_label : human-readable period name
    """
    if not products:
        return {"error": "No product data provided"}

    total_demand = sum(p.get("forecast_demand", 0) for p in products)
    total_revenue = sum(p.get("forecast_revenue", 0) for p in products)
    avg_accuracy = (
        sum(p.get("accuracy_mape", 0) for p in products) / len(products)
        if products else 0
    )

    # Collect risks and opportunities
    all_risks = []
    all_opportunities = []
    inventory_summary = {"healthy": 0, "overstock": 0, "understock": 0, "critical": 0}

    for p in products:
        for r in p.get("risks", []):
            all_risks.append({"product": p.get("name", "Unknown"), "risk": r})
        for o in p.get("opportunities", []):
            all_opportunities.append({"product": p.get("name", "Unknown"), "opportunity": o})

        health = p.get("inventory_health", "healthy").lower()
        if health in inventory_summary:
            inventory_summary[health] += 1
        else:
            inventory_summary["healthy"] += 1

    # Rank risks by severity heuristic
    top_risks = sorted(all_risks, key=lambda x: len(x["risk"]), reverse=True)[:5]
    top_opps = sorted(all_opportunities, key=lambda x: len(x["opportunity"]), reverse=True)[:5]

    # Generate recommendations
    recommendations = []
    if avg_accuracy > 25:
        recommendations.append(
            f"Forecast accuracy (avg MAPE {avg_accuracy:.1f}%) needs improvement. "
            "Consider reviewing model selection and incorporating demand sensing."
        )
    if inventory_summary["critical"] > 0:
        recommendations.append(
            f"{inventory_summary['critical']} products have critical inventory levels. "
            "Expedite replenishment orders immediately."
        )
    if inventory_summary["overstock"] > 0:
        recommendations.append(
            f"{inventory_summary['overstock']} products are overstocked. "
            "Consider promotional activities or order quantity reductions."
        )
    if total_demand > 0 and total_revenue / total_demand < 5:
        recommendations.append(
            "Revenue per unit is below target. Review pricing strategy and product mix."
        )
    if not recommendations:
        recommendations.append(
            "Operations are within target parameters. Continue monitoring key indicators."
        )

    # Executive narrative
    narrative_parts = [
        f"**S&OP Summary for {period_label}**\n",
        f"Total forecasted demand: {total_demand:,.0f} units across {len(products)} products.",
        f"Expected revenue: ${total_revenue:,.0f}.",
        f"Average forecast accuracy: {100 - avg_accuracy:.1f}% (MAPE: {avg_accuracy:.1f}%).",
    ]

    if top_risks:
        narrative_parts.append(f"\n**Top Risks:** {len(all_risks)} identified across portfolio.")
    if top_opps:
        narrative_parts.append(f"**Top Opportunities:** {len(all_opportunities)} identified.")

    inv_healthy_pct = inventory_summary["healthy"] / len(products) * 100 if products else 0
    narrative_parts.append(
        f"\n**Inventory Health:** {inv_healthy_pct:.0f}% of products at target levels. "
        f"{inventory_summary['overstock']} overstocked, {inventory_summary['understock']} understocked, "
        f"{inventory_summary['critical']} critical."
    )

    narrative_parts.append("\n**Recommendations:**")
    for i, rec in enumerate(recommendations, 1):
        narrative_parts.append(f"{i}. {rec}")

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "period_label": period_label,
        "total_demand_forecast": round(total_demand, 0),
        "total_revenue_forecast": round(total_revenue, 0),
        "forecast_accuracy_avg": round(avg_accuracy, 2),
        "top_risks": top_risks,
        "top_opportunities": top_opps,
        "inventory_health": inventory_summary,
        "recommendations": recommendations,
        "executive_narrative": "\n".join(narrative_parts),
        "product_count": len(products),
    }


TOOL_DEF = {
    "name": "generate_sop_summary",
    "description": "Generate an S&OP (Sales & Operations Planning) executive summary report with demand forecasts, accuracy metrics, inventory health, risks, opportunities, and recommendations.",
    "parameters": {
        "type": "object",
        "properties": {
            "products": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "forecast_demand": {"type": "number"},
                        "forecast_revenue": {"type": "number"},
                        "accuracy_mape": {"type": "number"},
                        "inventory_health": {"type": "string"},
                        "risks": {"type": "array", "items": {"type": "string"}},
                        "opportunities": {"type": "array", "items": {"type": "string"}},
                    },
                },
                "description": "Product forecast data for the S&OP period",
            },
            "period_label": {"type": "string", "default": "Q1 2025"},
        },
        "required": ["products"],
    },
}
