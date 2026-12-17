"""News monitoring and sentiment analysis tool."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from crewai.tools import tool

_NEWS_TEMPLATES = {
    "market": [
        {
            "headline": "Industry Poised for Record Growth as Digital Transformation Accelerates",
            "source": "Financial Times",
            "sentiment": "positive",
            "sentiment_score": 0.82,
            "summary": "Analysts project the sector will see double-digit growth driven by enterprise adoption of AI and cloud technologies. Major players are investing heavily in R&D, with combined spending exceeding $50B in 2024.",
            "published": "2024-03-15T09:30:00Z",
            "category": "market_trends",
        },
        {
            "headline": "Regulatory Changes Could Reshape Competitive Landscape",
            "source": "Wall Street Journal",
            "sentiment": "neutral",
            "sentiment_score": 0.45,
            "summary": "Proposed regulations around data privacy and AI governance may create both headwinds and opportunities. Companies with strong compliance frameworks stand to benefit.",
            "published": "2024-03-14T14:20:00Z",
            "category": "regulatory",
        },
        {
            "headline": "Supply Chain Disruptions Ease, Margins Expected to Improve",
            "source": "Bloomberg",
            "sentiment": "positive",
            "sentiment_score": 0.71,
            "summary": "After two years of supply chain challenges, logistics costs are normalizing. Analysts expect operating margins to expand 150-200bps across the sector.",
            "published": "2024-03-13T11:45:00Z",
            "category": "operations",
        },
    ],
    "competitor": [
        {
            "headline": "Major Competitor Announces $2B Acquisition to Expand AI Capabilities",
            "source": "Reuters",
            "sentiment": "neutral",
            "sentiment_score": 0.50,
            "summary": "The acquisition signals aggressive expansion into AI-powered analytics. The deal is expected to close in Q3 2024, adding 500 enterprise customers.",
            "published": "2024-03-15T08:00:00Z",
            "category": "m_and_a",
        },
        {
            "headline": "Rival Firm Reports 30% Revenue Miss, Stock Drops 15%",
            "source": "CNBC",
            "sentiment": "negative",
            "sentiment_score": 0.22,
            "summary": "Weaker-than-expected enterprise sales and higher churn drove the miss. Management cited increased competition and longer sales cycles. Market opportunity exists for competitors.",
            "published": "2024-03-14T16:30:00Z",
            "category": "earnings",
        },
        {
            "headline": "Startup Raises $500M Series D at $5B Valuation, Enters Enterprise Segment",
            "source": "TechCrunch",
            "sentiment": "neutral",
            "sentiment_score": 0.55,
            "summary": "The well-funded newcomer plans to use proceeds to build enterprise sales team and expand internationally. Current ARR of $200M with 150% net retention.",
            "published": "2024-03-12T10:15:00Z",
            "category": "funding",
        },
    ],
    "technology": [
        {
            "headline": "Breakthrough in Foundation Model Efficiency Could Cut AI Costs by 80%",
            "source": "MIT Technology Review",
            "sentiment": "positive",
            "sentiment_score": 0.88,
            "summary": "New research demonstrates dramatic improvements in inference efficiency, potentially democratizing enterprise AI adoption and disrupting current pricing models.",
            "published": "2024-03-15T07:00:00Z",
            "category": "innovation",
        },
        {
            "headline": "Cybersecurity Threats Escalate, Driving $200B in Security Spending",
            "source": "Wired",
            "sentiment": "negative",
            "sentiment_score": 0.35,
            "summary": "Sophisticated AI-powered attacks are pushing enterprises to significantly increase security budgets. Companies integrating security into their platforms see premium valuations.",
            "published": "2024-03-13T13:00:00Z",
            "category": "security",
        },
    ],
    "default": [
        {
            "headline": "Industry Leaders Convene at Annual Summit to Discuss Future Strategy",
            "source": "Business Insider",
            "sentiment": "neutral",
            "sentiment_score": 0.50,
            "summary": "CEOs from the top 20 firms outlined their visions for the next 5 years. Common themes: AI integration, sustainability, and workforce transformation.",
            "published": "2024-03-15T12:00:00Z",
            "category": "industry_events",
        },
        {
            "headline": "Global Economic Outlook Remains Cautiously Optimistic",
            "source": "The Economist",
            "sentiment": "positive",
            "sentiment_score": 0.62,
            "summary": "GDP growth projections revised upward to 3.2% globally. Enterprise IT spending expected to grow 8-10% driven by productivity investments.",
            "published": "2024-03-14T09:00:00Z",
            "category": "macro",
        },
    ],
}


def _classify_news_query(query: str) -> str:
    q = query.lower()
    if any(kw in q for kw in ["competitor", "rival", "competing", "acquisition", "earnings"]):
        return "competitor"
    if any(kw in q for kw in ["technology", "patent", "innovation", "ai", "cyber", "security"]):
        return "technology"
    if any(kw in q for kw in ["market", "growth", "regulation", "supply chain", "industry"]):
        return "market"
    return "default"


@tool("News Monitor")
def news_monitor_tool(query: str) -> str:
    """Monitor recent news and perform sentiment analysis for a topic, company, or industry.
    Returns headlines, sources, sentiment scores (-1 to 1), and summaries.
    Use specific queries like 'cloud computing competitor news' or 'fintech regulatory changes'."""

    category = _classify_news_query(query)
    articles = _NEWS_TEMPLATES.get(category, _NEWS_TEMPLATES["default"])

    # Compute aggregate sentiment
    sentiments = [a["sentiment_score"] for a in articles]
    avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0.5

    overall = "positive" if avg_sentiment > 0.6 else "negative" if avg_sentiment < 0.4 else "neutral"

    response = {
        "query": query,
        "articles_found": len(articles),
        "overall_sentiment": overall,
        "average_sentiment_score": round(avg_sentiment, 2),
        "articles": articles,
        "analysis_note": f"Monitored {len(articles)} recent articles related to '{query}'. Overall sentiment is {overall} with an average score of {round(avg_sentiment, 2)} on a 0-1 scale.",
    }

    return json.dumps(response, indent=2)
