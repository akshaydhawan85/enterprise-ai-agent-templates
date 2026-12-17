"""Company information retrieval tool."""

from __future__ import annotations

import json

from crewai.tools import tool

_COMPANY_PROFILES = {
    "default": {
        "name": "Target Company Inc.",
        "ticker": "TGT",
        "founded": 2010,
        "headquarters": "San Francisco, CA",
        "ceo": "Jane Smith",
        "employees": 12_500,
        "employee_growth_yoy": 0.22,
        "description": "A leading enterprise software company specializing in AI-powered analytics and cloud infrastructure, serving Fortune 500 companies across multiple industries.",
        "products": [
            {"name": "AnalyticsCloud", "category": "Data Analytics", "revenue_share": 0.45},
            {"name": "IntelligencePlatform", "category": "AI/ML", "revenue_share": 0.30},
            {"name": "DataGuard", "category": "Data Governance", "revenue_share": 0.15},
            {"name": "Professional Services", "category": "Consulting", "revenue_share": 0.10},
        ],
        "customers": {
            "total": 45_000,
            "enterprise": 2_800,
            "mid_market": 12_200,
            "smb": 30_000,
            "notable_customers": ["JPMorgan Chase", "Pfizer", "Toyota", "Siemens", "Unilever"],
            "net_retention_rate": 1.25,
            "gross_retention_rate": 0.95,
        },
        "financials_summary": {
            "annual_revenue_usd": 12_500_000_000,
            "revenue_growth_yoy": 0.187,
            "gross_margin": 0.75,
            "operating_margin": 0.25,
            "rule_of_40_score": 43.7,
        },
        "technology": {
            "primary_stack": ["Python", "Rust", "Go", "React", "Kubernetes"],
            "cloud_providers": ["AWS", "Azure", "GCP"],
            "ai_capabilities": ["LLM integration", "Computer Vision", "NLP", "Predictive Analytics"],
            "patents_held": 145,
            "r_and_d_percent_of_revenue": 0.18,
        },
        "competitive_position": {
            "market_position": "Leader in enterprise analytics, challenger in AI/ML platforms",
            "strengths": [
                "Deep enterprise relationships with Fortune 500",
                "Strong product moat via data network effects",
                "High switching costs through deep integrations",
                "Industry-leading net retention rate (125%)",
            ],
            "weaknesses": [
                "Limited presence in mid-market and SMB",
                "Slower innovation cycle vs. pure-play AI startups",
                "Geographic concentration in North America (65% of revenue)",
                "Dependency on key enterprise accounts (top 10 = 18% of revenue)",
            ],
            "moat_rating": "Strong",
        },
        "leadership": [
            {"name": "Jane Smith", "title": "CEO", "tenure_years": 6, "background": "Former VP at Google Cloud"},
            {"name": "Michael Chen", "title": "CTO", "tenure_years": 4, "background": "Ex-Amazon Principal Engineer"},
            {"name": "Sarah Johnson", "title": "CFO", "tenure_years": 3, "background": "Former CFO at Datadog"},
            {"name": "Robert Williams", "title": "CRO", "tenure_years": 2, "background": "Ex-Salesforce SVP Sales"},
        ],
        "recent_events": [
            "Acquired AI startup DataMind for $450M (Q1 2024)",
            "Launched generative AI features in AnalyticsCloud (Q4 2023)",
            "Expanded to Japan and South Korea markets (Q3 2023)",
            "Named a Leader in Gartner Magic Quadrant for Analytics (Q2 2023)",
        ],
    },
}


@tool("Company Profile")
def company_profile_tool(query: str) -> str:
    """Retrieve detailed company profile information including overview, products, customers,
    financials summary, technology stack, competitive position, and leadership team.
    Provide a company name like 'Microsoft company profile' or 'Tesla overview'."""

    profile = _COMPANY_PROFILES["default"]

    q = query.lower()
    response: dict = {"query": query}

    if any(kw in q for kw in ["leadership", "management", "ceo", "executive", "team"]):
        response["data_type"] = "leadership"
        response["leadership"] = profile["leadership"]
        response["ceo"] = profile["ceo"]
        response["employees"] = profile["employees"]
    elif any(kw in q for kw in ["product", "offering", "portfolio", "service"]):
        response["data_type"] = "products"
        response["products"] = profile["products"]
        response["technology"] = profile["technology"]
    elif any(kw in q for kw in ["customer", "client", "retention", "churn"]):
        response["data_type"] = "customers"
        response["customers"] = profile["customers"]
    elif any(kw in q for kw in ["competitive", "swot", "strength", "weakness", "moat", "position"]):
        response["data_type"] = "competitive_position"
        response["competitive_position"] = profile["competitive_position"]
    elif any(kw in q for kw in ["technology", "tech stack", "patent", "r&d", "engineering"]):
        response["data_type"] = "technology"
        response["technology"] = profile["technology"]
    else:
        response["data_type"] = "full_profile"
        response["profile"] = profile

    return json.dumps(response, indent=2)
