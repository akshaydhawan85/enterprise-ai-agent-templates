"""Patent database search tool for technology landscape analysis."""

from __future__ import annotations

import json
import random

from crewai.tools import tool

_PATENT_DATABASE = [
    {
        "patent_id": "US11,823,456B2",
        "title": "System and Method for AI-Driven Market Analysis Using Multi-Agent Architecture",
        "assignee": "TechCorp Inc.",
        "filing_date": "2022-06-15",
        "grant_date": "2023-11-21",
        "status": "granted",
        "abstract": "A distributed system employing multiple specialized AI agents that collaborate to perform comprehensive market analysis, including data collection, trend identification, and predictive modeling.",
        "claims_count": 24,
        "citations_received": 12,
        "technology_area": "Artificial Intelligence",
        "classification": "G06N 20/00",
    },
    {
        "patent_id": "US11,756,789B2",
        "title": "Automated Competitive Intelligence Platform with Natural Language Processing",
        "assignee": "DataVision Corp.",
        "filing_date": "2021-09-22",
        "grant_date": "2023-09-12",
        "status": "granted",
        "abstract": "A platform that automatically monitors, collects, and analyzes competitive intelligence from multiple data sources using advanced NLP and entity extraction techniques.",
        "claims_count": 18,
        "citations_received": 8,
        "technology_area": "Natural Language Processing",
        "classification": "G06F 40/30",
    },
    {
        "patent_id": "US2024/0045123A1",
        "title": "Real-Time Financial Data Aggregation and Anomaly Detection System",
        "assignee": "FinTech Analytics LLC",
        "filing_date": "2023-08-10",
        "grant_date": None,
        "status": "pending",
        "abstract": "A system for aggregating financial data from multiple sources in real-time, employing machine learning models to detect anomalies, identify trends, and generate automated alerts.",
        "claims_count": 32,
        "citations_received": 3,
        "technology_area": "Financial Technology",
        "classification": "G06Q 40/04",
    },
    {
        "patent_id": "US11,901,234B2",
        "title": "Enterprise Knowledge Graph Construction from Unstructured Documents",
        "assignee": "KnowledgeAI Inc.",
        "filing_date": "2022-03-18",
        "grant_date": "2024-02-13",
        "status": "granted",
        "abstract": "Methods and systems for automatically constructing enterprise knowledge graphs from unstructured documents, enabling semantic search, relationship discovery, and insight generation.",
        "claims_count": 28,
        "citations_received": 15,
        "technology_area": "Knowledge Graphs",
        "classification": "G06F 16/36",
    },
    {
        "patent_id": "US2024/0078456A1",
        "title": "Privacy-Preserving Multi-Party Data Analysis for Market Research",
        "assignee": "SecureData Corp.",
        "filing_date": "2023-11-05",
        "grant_date": None,
        "status": "pending",
        "abstract": "A privacy-preserving framework enabling multiple organizations to jointly analyze market data without revealing individual datasets, using homomorphic encryption and secure multi-party computation.",
        "claims_count": 20,
        "citations_received": 1,
        "technology_area": "Privacy & Security",
        "classification": "H04L 9/008",
    },
    {
        "patent_id": "US11,845,678B2",
        "title": "Predictive Supply Chain Optimization Using Reinforcement Learning",
        "assignee": "LogiTech Solutions",
        "filing_date": "2022-01-20",
        "grant_date": "2023-12-19",
        "status": "granted",
        "abstract": "Application of reinforcement learning agents to optimize supply chain decisions including inventory levels, routing, and supplier selection under uncertainty.",
        "claims_count": 22,
        "citations_received": 9,
        "technology_area": "Supply Chain / ML",
        "classification": "G06Q 10/04",
    },
]

_PATENT_LANDSCAPE = {
    "total_patents_analyzed": 4_250,
    "period": "2020-2024",
    "top_assignees": [
        {"company": "Microsoft", "patents": 342, "growth_yoy": 0.28},
        {"company": "Google", "patents": 298, "growth_yoy": 0.31},
        {"company": "Amazon", "patents": 267, "growth_yoy": 0.35},
        {"company": "IBM", "patents": 234, "growth_yoy": 0.12},
        {"company": "Salesforce", "patents": 189, "growth_yoy": 0.42},
    ],
    "technology_categories": [
        {"category": "AI/ML", "count": 1_420, "share": 0.334},
        {"category": "Cloud Computing", "count": 890, "share": 0.209},
        {"category": "Data Analytics", "count": 720, "share": 0.169},
        {"category": "NLP", "count": 580, "share": 0.136},
        {"category": "Security", "count": 640, "share": 0.151},
    ],
    "trend": "Patent filings accelerating in AI/ML and NLP categories, with a shift from traditional analytics to generative AI applications. Startup patent activity up 65% YoY.",
}


@tool("Patent Search")
def patent_search_tool(query: str) -> str:
    """Search patent databases for relevant patents and analyze the patent landscape
    for a technology area or company. Use queries like 'AI market analysis patents'
    or 'Company X patent portfolio' to find relevant intellectual property."""

    q = query.lower()

    # Filter patents by relevance to query
    relevant_patents = []
    for patent in _PATENT_DATABASE:
        title_lower = patent["title"].lower()
        abstract_lower = patent["abstract"].lower()
        if any(word in title_lower or word in abstract_lower for word in q.split()):
            relevant_patents.append(patent)

    # If no specific matches, return all as a landscape view
    if not relevant_patents:
        relevant_patents = _PATENT_DATABASE[:4]

    response = {
        "query": query,
        "patents_found": len(relevant_patents),
        "patents": relevant_patents,
        "landscape_summary": _PATENT_LANDSCAPE,
        "analysis": f"Found {len(relevant_patents)} patents relevant to '{query}'. The broader landscape shows {_PATENT_LANDSCAPE['total_patents_analyzed']} patents filed in the 2020-2024 period with AI/ML being the dominant category at {_PATENT_LANDSCAPE['technology_categories'][0]['share']*100:.1f}% share.",
    }

    return json.dumps(response, indent=2)
