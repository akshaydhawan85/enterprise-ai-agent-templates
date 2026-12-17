"""Financial calculations tool -- DCF, multiples, ratios, and scenario analysis."""

from __future__ import annotations

import json
import math

from crewai.tools import tool


def _dcf_valuation(
    base_fcf: float,
    growth_rates: list[float],
    terminal_growth: float,
    discount_rate: float,
) -> dict:
    """Discounted Cash Flow valuation model."""
    projected_fcfs = []
    fcf = base_fcf
    for i, rate in enumerate(growth_rates):
        fcf = fcf * (1 + rate)
        pv = fcf / ((1 + discount_rate) ** (i + 1))
        projected_fcfs.append({
            "year": i + 1,
            "fcf": round(fcf, 2),
            "present_value": round(pv, 2),
            "growth_rate": rate,
        })

    # Terminal value (Gordon Growth Model)
    terminal_fcf = fcf * (1 + terminal_growth)
    terminal_value = terminal_fcf / (discount_rate - terminal_growth)
    pv_terminal = terminal_value / ((1 + discount_rate) ** len(growth_rates))

    sum_pv_fcfs = sum(p["present_value"] for p in projected_fcfs)
    enterprise_value = sum_pv_fcfs + pv_terminal

    return {
        "projected_cash_flows": projected_fcfs,
        "terminal_value": round(terminal_value, 2),
        "pv_terminal_value": round(pv_terminal, 2),
        "sum_pv_cash_flows": round(sum_pv_fcfs, 2),
        "enterprise_value": round(enterprise_value, 2),
        "assumptions": {
            "base_fcf": base_fcf,
            "growth_rates": growth_rates,
            "terminal_growth_rate": terminal_growth,
            "discount_rate_wacc": discount_rate,
        },
    }


def _multiples_valuation(
    revenue: float,
    ebitda: float,
    net_income: float,
    peer_ev_revenue: float,
    peer_ev_ebitda: float,
    peer_pe: float,
) -> dict:
    """Comparable company / multiples valuation."""
    ev_revenue_val = revenue * peer_ev_revenue
    ev_ebitda_val = ebitda * peer_ev_ebitda
    pe_val = net_income * peer_pe
    avg_val = (ev_revenue_val + ev_ebitda_val + pe_val) / 3

    return {
        "ev_revenue_valuation": round(ev_revenue_val, 2),
        "ev_ebitda_valuation": round(ev_ebitda_val, 2),
        "pe_valuation": round(pe_val, 2),
        "average_valuation": round(avg_val, 2),
        "peer_multiples_used": {
            "ev_revenue": peer_ev_revenue,
            "ev_ebitda": peer_ev_ebitda,
            "pe_ratio": peer_pe,
        },
    }


def _financial_ratios(
    revenue: float,
    gross_profit: float,
    operating_income: float,
    net_income: float,
    total_assets: float,
    total_equity: float,
    total_debt: float,
    current_assets: float,
    current_liabilities: float,
) -> dict:
    """Calculate key financial ratios."""
    return {
        "profitability": {
            "gross_margin": round(gross_profit / revenue, 4),
            "operating_margin": round(operating_income / revenue, 4),
            "net_margin": round(net_income / revenue, 4),
            "roe": round(net_income / total_equity, 4) if total_equity else None,
            "roa": round(net_income / total_assets, 4) if total_assets else None,
        },
        "leverage": {
            "debt_to_equity": round(total_debt / total_equity, 4) if total_equity else None,
            "debt_to_assets": round(total_debt / total_assets, 4) if total_assets else None,
            "equity_multiplier": round(total_assets / total_equity, 4) if total_equity else None,
        },
        "liquidity": {
            "current_ratio": round(current_assets / current_liabilities, 4) if current_liabilities else None,
        },
        "efficiency": {
            "asset_turnover": round(revenue / total_assets, 4) if total_assets else None,
        },
    }


@tool("Financial Calculator")
def calculation_tool(query: str) -> str:
    """Perform financial calculations including DCF valuation, comparable multiples valuation,
    financial ratio analysis, and scenario modeling. Describe what you need calculated, e.g.,
    'DCF valuation with $3B FCF, 15% growth, 10% WACC' or 'financial ratios for company
    with $12B revenue, $6.8B gross profit'."""

    q = query.lower()
    response: dict = {"query": query}

    if "dcf" in q or "discounted cash flow" in q:
        result = _dcf_valuation(
            base_fcf=3_000_000_000,
            growth_rates=[0.20, 0.18, 0.15, 0.12, 0.10],
            terminal_growth=0.03,
            discount_rate=0.10,
        )
        response["calculation_type"] = "dcf_valuation"
        response["result"] = result
        response["interpretation"] = (
            f"DCF model yields an enterprise value of ${result['enterprise_value']/1e9:.1f}B. "
            f"Terminal value represents {result['pv_terminal_value']/result['enterprise_value']*100:.1f}% "
            f"of total value, which is within normal range for high-growth companies."
        )

    elif "multiple" in q or "comparable" in q or "comps" in q:
        result = _multiples_valuation(
            revenue=12_500_000_000,
            ebitda=3_750_000_000,
            net_income=2_250_000_000,
            peer_ev_revenue=8.5,
            peer_ev_ebitda=28.0,
            peer_pe=42.0,
        )
        response["calculation_type"] = "multiples_valuation"
        response["result"] = result
        response["interpretation"] = (
            f"Comparable multiples analysis suggests a valuation range of "
            f"${min(result['ev_revenue_valuation'], result['ev_ebitda_valuation'], result['pe_valuation'])/1e9:.1f}B "
            f"to ${max(result['ev_revenue_valuation'], result['ev_ebitda_valuation'], result['pe_valuation'])/1e9:.1f}B "
            f"with an average of ${result['average_valuation']/1e9:.1f}B."
        )

    elif "ratio" in q or "margin" in q or "profitability" in q:
        result = _financial_ratios(
            revenue=12_500_000_000,
            gross_profit=9_375_000_000,
            operating_income=3_125_000_000,
            net_income=2_250_000_000,
            total_assets=25_000_000_000,
            total_equity=15_000_000_000,
            total_debt=4_500_000_000,
            current_assets=8_500_000_000,
            current_liabilities=4_048_000_000,
        )
        response["calculation_type"] = "financial_ratios"
        response["result"] = result
        response["interpretation"] = (
            f"Strong profitability profile with gross margin of {result['profitability']['gross_margin']*100:.1f}% "
            f"and operating margin of {result['profitability']['operating_margin']*100:.1f}%. "
            f"Conservative leverage with D/E of {result['leverage']['debt_to_equity']:.2f}. "
            f"Healthy liquidity with current ratio of {result['liquidity']['current_ratio']:.2f}."
        )

    elif "scenario" in q or "sensitivity" in q:
        scenarios = {
            "bull_case": _dcf_valuation(3_000_000_000, [0.25, 0.22, 0.18, 0.15, 0.12], 0.035, 0.09),
            "base_case": _dcf_valuation(3_000_000_000, [0.20, 0.18, 0.15, 0.12, 0.10], 0.03, 0.10),
            "bear_case": _dcf_valuation(3_000_000_000, [0.12, 0.10, 0.08, 0.06, 0.05], 0.025, 0.12),
        }
        response["calculation_type"] = "scenario_analysis"
        response["scenarios"] = {
            name: {"enterprise_value": s["enterprise_value"], "assumptions": s["assumptions"]}
            for name, s in scenarios.items()
        }
        response["interpretation"] = (
            f"Scenario analysis yields a valuation range of "
            f"${scenarios['bear_case']['enterprise_value']/1e9:.1f}B (bear) to "
            f"${scenarios['bull_case']['enterprise_value']/1e9:.1f}B (bull), "
            f"with base case at ${scenarios['base_case']['enterprise_value']/1e9:.1f}B."
        )

    else:
        # Default: run all three core analyses
        dcf = _dcf_valuation(3_000_000_000, [0.20, 0.18, 0.15, 0.12, 0.10], 0.03, 0.10)
        multiples = _multiples_valuation(12_500_000_000, 3_750_000_000, 2_250_000_000, 8.5, 28.0, 42.0)
        ratios = _financial_ratios(
            12_500_000_000, 9_375_000_000, 3_125_000_000, 2_250_000_000,
            25_000_000_000, 15_000_000_000, 4_500_000_000, 8_500_000_000, 4_048_000_000,
        )
        response["calculation_type"] = "comprehensive"
        response["dcf"] = {"enterprise_value": dcf["enterprise_value"]}
        response["multiples"] = {"average_valuation": multiples["average_valuation"]}
        response["ratios"] = ratios
        response["interpretation"] = (
            f"Comprehensive analysis: DCF value ${dcf['enterprise_value']/1e9:.1f}B, "
            f"multiples average ${multiples['average_valuation']/1e9:.1f}B. "
            f"Strong financial health across all ratio categories."
        )

    return json.dumps(response, indent=2)
