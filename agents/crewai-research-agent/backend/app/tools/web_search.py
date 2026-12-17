"""Web search tool -- simulated results for demo, real via SerpAPI / Tavily in production."""

from __future__ import annotations

import hashlib
import json
import random

from crewai.tools import tool

# ---------------------------------------------------------------------------
# Simulated search corpus -- keyed by broad topic categories so agents get
# contextually relevant results regardless of exact query phrasing.
# ---------------------------------------------------------------------------

_SIMULATED_RESULTS: dict[str, list[dict]] = {
    "market_size": [
        {
            "title": "Global Market Size & Growth Report 2024-2030",
            "snippet": "The global market is valued at $4.2 trillion in 2024 with a projected CAGR of 8.7% through 2030, driven by digital transformation and emerging market demand.",
            "url": "https://www.grandviewresearch.com/industry-analysis/global-market-report",
        },
        {
            "title": "Market Sizing Methodology & TAM Analysis",
            "snippet": "Total Addressable Market estimated at $890B with Serviceable Addressable Market of $320B. Bottom-up analysis suggests a Serviceable Obtainable Market of $45B for new entrants.",
            "url": "https://www.mckinsey.com/industries/market-sizing-report",
        },
        {
            "title": "Industry Revenue Forecast by Segment",
            "snippet": "Enterprise segment leads with 62% market share ($2.6T), followed by SMB at 25% ($1.05T) and consumer at 13% ($546B). Cloud-native solutions growing 3x faster than on-premise.",
            "url": "https://www.gartner.com/en/documents/industry-revenue-forecast",
        },
    ],
    "competitive": [
        {
            "title": "Competitive Landscape Analysis: Top 10 Players",
            "snippet": "Market leaders include Company A (18% share), Company B (14%), and Company C (11%). The top 5 players control 58% of the market, but fragmentation is increasing.",
            "url": "https://www.forrester.com/report/competitive-landscape-analysis",
        },
        {
            "title": "Competitive Strategy & Positioning Report",
            "snippet": "Key differentiators include AI/ML capabilities, vertical specialization, and ecosystem partnerships. Price competition intensifying in mid-market segment.",
            "url": "https://www.bain.com/insights/competitive-strategy-report",
        },
    ],
    "technology": [
        {
            "title": "Technology Trends & Innovation Landscape 2024",
            "snippet": "Generative AI, edge computing, and quantum readiness are the top 3 technology investment areas. R&D spending up 23% YoY across the sector.",
            "url": "https://example.com/insights/technology-trends-2024",
        },
        {
            "title": "Patent Filing Analysis: AI & Automation",
            "snippet": "Patent filings in AI/ML increased 45% in 2023. Top filers: Microsoft (2,340), Google (2,180), Amazon (1,890). Enterprise automation patents grew 67%.",
            "url": "https://www.wipo.int/publications/patent-analysis-ai",
        },
    ],
    "financial": [
        {
            "title": "Financial Performance Benchmarks by Industry",
            "snippet": "Median EBITDA margin of 22.4% for SaaS companies, 15.8% for services. Revenue growth leaders achieving 35%+ YoY with net retention rates above 120%.",
            "url": "https://www.spglobal.com/marketintelligence/financial-benchmarks",
        },
        {
            "title": "Valuation Multiples & M&A Activity",
            "snippet": "Median EV/Revenue multiple of 8.2x for high-growth tech, 4.5x for mature. M&A deal volume up 18% with average premium of 32% to unaffected share price.",
            "url": "https://www.pwc.com/gx/en/services/deals/valuation-multiples",
        },
    ],
    "default": [
        {
            "title": "Industry Overview & Executive Summary",
            "snippet": "Comprehensive analysis covering market dynamics, competitive positioning, technology trends, and strategic outlook for the sector.",
            "url": "https://www.bcg.com/publications/industry-overview",
        },
        {
            "title": "Strategic Insights & Recommendations",
            "snippet": "Key recommendations include investing in digital capabilities, expanding into adjacent markets, and building strategic partnerships for ecosystem growth.",
            "url": "https://www.mckinsey.com/featured-insights/strategy",
        },
        {
            "title": "Regulatory & Macro Environment Analysis",
            "snippet": "Regulatory tailwinds in sustainability and data privacy creating new opportunities. Geopolitical tensions impacting supply chain strategies.",
            "url": "https://www.ey.com/en_gl/strategy/regulatory-analysis",
        },
    ],
}


def _classify_query(query: str) -> str:
    """Classify the query into a topic bucket for simulated results."""
    q = query.lower()
    if any(kw in q for kw in ["market size", "tam", "sam", "som", "growth", "revenue", "cagr"]):
        return "market_size"
    if any(kw in q for kw in ["competitor", "competitive", "rival", "positioning", "market share"]):
        return "competitive"
    if any(kw in q for kw in ["technology", "patent", "innovation", "r&d", "tech stack", "ai", "ml"]):
        return "technology"
    if any(kw in q for kw in ["financial", "valuation", "ebitda", "revenue", "margin", "dcf", "multiple"]):
        return "financial"
    return "default"


@tool("Web Search")
def web_search_tool(query: str) -> str:
    """Search the web for information relevant to market research, competitive intelligence,
    and strategic analysis. Returns top results with titles, snippets, and source URLs.
    Use specific queries for best results (e.g., 'cloud computing market size 2024' rather
    than just 'cloud computing')."""

    category = _classify_query(query)
    results = _SIMULATED_RESULTS.get(category, _SIMULATED_RESULTS["default"])

    # Add query-specific context to each result snippet
    enriched = []
    for r in results:
        enriched.append({
            "title": r["title"],
            "snippet": f"[Query: {query}] {r['snippet']}",
            "url": r["url"],
            "relevance_score": round(random.uniform(0.75, 0.98), 2),
        })

    return json.dumps({"query": query, "results_count": len(enriched), "results": enriched}, indent=2)
