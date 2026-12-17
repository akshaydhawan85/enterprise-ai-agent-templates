"""Market size, share, and growth data retrieval tool."""

from __future__ import annotations

import json
import random

from crewai.tools import tool

_MARKET_DATA = {
    "overview": {
        "market_name": "Enterprise Software & Services",
        "base_year": 2024,
        "market_size_usd_billions": 685.0,
        "forecast_year": 2030,
        "forecast_size_usd_billions": 1_247.0,
        "cagr_percent": 10.5,
        "growth_drivers": [
            "AI and machine learning adoption across industries",
            "Digital transformation of legacy enterprises",
            "Cloud migration acceleration post-pandemic",
            "Regulatory compliance automation demand",
            "Remote and hybrid work infrastructure investment",
        ],
        "growth_inhibitors": [
            "Economic uncertainty and IT budget scrutiny",
            "Cybersecurity concerns slowing cloud adoption",
            "Talent shortage in specialized technical roles",
            "Vendor consolidation reducing competition",
        ],
    },
    "segments": [
        {
            "segment": "Cloud Infrastructure & Platform",
            "size_2024_usd_billions": 245.0,
            "share_percent": 35.8,
            "cagr_percent": 14.2,
            "key_players": ["AWS", "Microsoft Azure", "Google Cloud"],
        },
        {
            "segment": "Enterprise Applications (CRM, ERP, HCM)",
            "size_2024_usd_billions": 178.0,
            "share_percent": 26.0,
            "cagr_percent": 8.3,
            "key_players": ["Salesforce", "SAP", "Oracle", "Workday"],
        },
        {
            "segment": "Data Analytics & AI Platforms",
            "size_2024_usd_billions": 112.0,
            "share_percent": 16.4,
            "cagr_percent": 18.7,
            "key_players": ["Databricks", "Snowflake", "Palantir", "Datadog"],
        },
        {
            "segment": "Cybersecurity",
            "size_2024_usd_billions": 92.0,
            "share_percent": 13.4,
            "cagr_percent": 12.1,
            "key_players": ["CrowdStrike", "Palo Alto Networks", "Fortinet"],
        },
        {
            "segment": "IT Services & Consulting",
            "size_2024_usd_billions": 58.0,
            "share_percent": 8.5,
            "cagr_percent": 5.8,
            "key_players": ["Firm A", "Firm B", "Firm C", "Firm D"],
        },
    ],
    "regional_breakdown": [
        {"region": "North America", "share_percent": 42.5, "size_usd_billions": 291.1, "growth_rate": 9.8},
        {"region": "Europe", "share_percent": 27.3, "size_usd_billions": 187.0, "growth_rate": 8.5},
        {"region": "Asia Pacific", "share_percent": 22.1, "size_usd_billions": 151.4, "growth_rate": 14.2},
        {"region": "Rest of World", "share_percent": 8.1, "size_usd_billions": 55.5, "growth_rate": 11.0},
    ],
    "market_share_leaders": [
        {"company": "Microsoft", "revenue_usd_billions": 62.8, "market_share_percent": 9.2},
        {"company": "Amazon (AWS)", "revenue_usd_billions": 55.2, "market_share_percent": 8.1},
        {"company": "Salesforce", "revenue_usd_billions": 34.9, "market_share_percent": 5.1},
        {"company": "Google Cloud", "revenue_usd_billions": 33.1, "market_share_percent": 4.8},
        {"company": "SAP", "revenue_usd_billions": 31.2, "market_share_percent": 4.6},
        {"company": "Oracle", "revenue_usd_billions": 28.7, "market_share_percent": 4.2},
        {"company": "IBM", "revenue_usd_billions": 19.4, "market_share_percent": 2.8},
        {"company": "ServiceNow", "revenue_usd_billions": 10.5, "market_share_percent": 1.5},
        {"company": "Others (fragmented)", "revenue_usd_billions": 409.2, "market_share_percent": 59.7},
    ],
    "tam_sam_som": {
        "total_addressable_market_usd_billions": 685.0,
        "serviceable_addressable_market_usd_billions": 245.0,
        "serviceable_obtainable_market_usd_billions": 18.5,
        "methodology": "TAM = total enterprise software spending. SAM = addressable segments (cloud + analytics). SOM = realistic capture based on competitive positioning, go-to-market reach, and product readiness over 3-year horizon.",
    },
}


@tool("Market Data")
def market_data_tool(query: str) -> str:
    """Retrieve market size, growth rates, segmentation data, market share, and TAM/SAM/SOM
    analysis. Use queries like 'cloud computing market size 2024', 'enterprise software
    segment breakdown', or 'TAM SAM SOM analysis' for specific data."""

    q = query.lower()
    response: dict = {"query": query}

    if any(kw in q for kw in ["tam", "sam", "som", "addressable"]):
        response["data_type"] = "tam_sam_som"
        response["tam_sam_som"] = _MARKET_DATA["tam_sam_som"]
        response["note"] = "TAM/SAM/SOM analysis based on current market data and competitive positioning."
    elif any(kw in q for kw in ["segment", "breakdown", "category"]):
        response["data_type"] = "segmentation"
        response["segments"] = _MARKET_DATA["segments"]
    elif any(kw in q for kw in ["region", "geography", "country", "global"]):
        response["data_type"] = "regional"
        response["regional_breakdown"] = _MARKET_DATA["regional_breakdown"]
    elif any(kw in q for kw in ["share", "leader", "top player", "competitor"]):
        response["data_type"] = "market_share"
        response["market_share_leaders"] = _MARKET_DATA["market_share_leaders"]
    elif any(kw in q for kw in ["driver", "inhibitor", "trend", "growth factor"]):
        response["data_type"] = "growth_factors"
        response["growth_drivers"] = _MARKET_DATA["overview"]["growth_drivers"]
        response["growth_inhibitors"] = _MARKET_DATA["overview"]["growth_inhibitors"]
    else:
        response["data_type"] = "full_overview"
        response["overview"] = _MARKET_DATA["overview"]
        response["segments"] = _MARKET_DATA["segments"]
        response["regional_breakdown"] = _MARKET_DATA["regional_breakdown"]
        response["market_share_leaders"] = _MARKET_DATA["market_share_leaders"]
        response["tam_sam_som"] = _MARKET_DATA["tam_sam_som"]

    return json.dumps(response, indent=2)
