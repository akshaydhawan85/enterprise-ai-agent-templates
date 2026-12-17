"""Financial data retrieval tool -- SEC filings, market data, financial statements."""

from __future__ import annotations

import json
import random

from crewai.tools import tool

# ---------------------------------------------------------------------------
# Simulated financial datasets
# ---------------------------------------------------------------------------

_COMPANY_FINANCIALS = {
    "default": {
        "company": "Target Company",
        "ticker": "TGT",
        "fiscal_year": 2024,
        "income_statement": {
            "revenue": 12_500_000_000,
            "revenue_growth_yoy": 0.187,
            "cost_of_revenue": 5_625_000_000,
            "gross_profit": 6_875_000_000,
            "gross_margin": 0.55,
            "operating_expenses": 3_750_000_000,
            "operating_income": 3_125_000_000,
            "operating_margin": 0.25,
            "ebitda": 3_750_000_000,
            "ebitda_margin": 0.30,
            "net_income": 2_250_000_000,
            "net_margin": 0.18,
            "eps": 8.45,
        },
        "balance_sheet": {
            "total_assets": 25_000_000_000,
            "total_liabilities": 10_000_000_000,
            "shareholders_equity": 15_000_000_000,
            "cash_and_equivalents": 3_200_000_000,
            "total_debt": 4_500_000_000,
            "net_debt": 1_300_000_000,
            "current_ratio": 2.1,
            "debt_to_equity": 0.30,
        },
        "cash_flow": {
            "operating_cash_flow": 3_800_000_000,
            "capital_expenditure": -800_000_000,
            "free_cash_flow": 3_000_000_000,
            "fcf_margin": 0.24,
            "dividends_paid": -500_000_000,
            "share_buybacks": -1_200_000_000,
        },
        "valuation": {
            "market_cap": 85_000_000_000,
            "enterprise_value": 86_300_000_000,
            "pe_ratio": 37.8,
            "ev_revenue": 6.9,
            "ev_ebitda": 23.0,
            "price_to_book": 5.7,
            "price_to_fcf": 28.3,
        },
        "historical_revenue": [
            {"year": 2020, "revenue": 6_800_000_000, "growth": 0.22},
            {"year": 2021, "revenue": 8_200_000_000, "growth": 0.206},
            {"year": 2022, "revenue": 9_700_000_000, "growth": 0.183},
            {"year": 2023, "revenue": 10_530_000_000, "growth": 0.086},
            {"year": 2024, "revenue": 12_500_000_000, "growth": 0.187},
        ],
    },
}

_SEC_FILINGS = [
    {
        "form_type": "10-K",
        "filed_date": "2024-02-28",
        "period": "FY 2023",
        "description": "Annual report with audited financial statements, MD&A, and risk factors",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=10-K",
        "key_highlights": [
            "Revenue grew 18.7% driven by cloud segment (+42% YoY)",
            "Operating margin expanded 200bps through operational leverage",
            "R&D spending increased to 18% of revenue (from 16%)",
            "Customer count reached 45,000+ enterprises globally",
            "Net retention rate of 125% indicates strong expansion revenue",
        ],
    },
    {
        "form_type": "10-Q",
        "filed_date": "2024-05-15",
        "period": "Q1 2024",
        "description": "Quarterly report showing continued momentum in enterprise segment",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=10-Q",
        "key_highlights": [
            "Q1 revenue of $3.4B, up 21% YoY (accelerating growth)",
            "Cloud ARR reached $8.2B, representing 65% of total revenue",
            "Remaining performance obligations (RPO) of $28B, up 25%",
        ],
    },
    {
        "form_type": "DEF 14A",
        "filed_date": "2024-04-10",
        "period": "FY 2023",
        "description": "Proxy statement with executive compensation and governance details",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&type=DEF14A",
        "key_highlights": [
            "CEO total compensation: $28.5M (65% equity-based)",
            "Board diversity: 45% women, 30% underrepresented minorities",
            "Say-on-pay approval: 94% in favor",
        ],
    },
]


@tool("Financial Data Retrieval")
def financial_data_tool(query: str) -> str:
    """Retrieve financial data for companies including income statements, balance sheets,
    cash flow statements, valuation multiples, and SEC filings. Provide a company name
    or ticker symbol along with the type of data needed (e.g., 'AAPL income statement'
    or 'Microsoft valuation multiples')."""

    q = query.lower()

    response: dict = {"query": query}

    if any(kw in q for kw in ["sec", "filing", "10-k", "10-q", "proxy", "annual report"]):
        response["data_type"] = "sec_filings"
        response["filings"] = _SEC_FILINGS
    elif any(kw in q for kw in ["valuation", "multiple", "pe ratio", "ev/revenue", "ev/ebitda"]):
        financials = _COMPANY_FINANCIALS["default"]
        response["data_type"] = "valuation"
        response["valuation"] = financials["valuation"]
        response["company"] = financials["company"]
    elif any(kw in q for kw in ["cash flow", "fcf", "capex", "operating cash"]):
        financials = _COMPANY_FINANCIALS["default"]
        response["data_type"] = "cash_flow"
        response["cash_flow"] = financials["cash_flow"]
        response["company"] = financials["company"]
    elif any(kw in q for kw in ["balance sheet", "assets", "debt", "equity", "liabilities"]):
        financials = _COMPANY_FINANCIALS["default"]
        response["data_type"] = "balance_sheet"
        response["balance_sheet"] = financials["balance_sheet"]
        response["company"] = financials["company"]
    elif any(kw in q for kw in ["historical", "trend", "growth", "revenue history"]):
        financials = _COMPANY_FINANCIALS["default"]
        response["data_type"] = "historical_revenue"
        response["historical_revenue"] = financials["historical_revenue"]
        response["company"] = financials["company"]
    else:
        # Full financial profile
        financials = _COMPANY_FINANCIALS["default"]
        response["data_type"] = "full_profile"
        response["income_statement"] = financials["income_statement"]
        response["balance_sheet"] = financials["balance_sheet"]
        response["cash_flow"] = financials["cash_flow"]
        response["valuation"] = financials["valuation"]
        response["company"] = financials["company"]

    return json.dumps(response, indent=2)
