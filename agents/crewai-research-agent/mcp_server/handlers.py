"""MCP tool handlers -- bridge between MCP protocol and backend API / CrewAI crews."""

from __future__ import annotations

import json
import uuid
from typing import Any

import httpx

BACKEND_URL = "http://localhost:8000"

# ---------------------------------------------------------------------------
# Crew type metadata (returned by list_crew_types)
# ---------------------------------------------------------------------------

_CREW_TYPES = [
    {
        "id": "market_research",
        "name": "Market Research",
        "description": "Comprehensive market analysis including TAM/SAM/SOM sizing, growth projections, Porter's Five Forces, and trend identification.",
        "agents": [
            {"role": "Senior Market Data Analyst", "purpose": "Collect and validate market data from multiple sources"},
            {"role": "Chief Market Analyst", "purpose": "Size the market, calculate TAM/SAM/SOM, analyse growth"},
            {"role": "Executive Report Writer", "purpose": "Synthesise findings into a polished executive report"},
        ],
        "tasks": 4,
        "process": "sequential",
    },
    {
        "id": "competitive_intel",
        "name": "Competitive Intelligence",
        "description": "Competitor profiling, SWOT analysis, technology assessment, and battle card generation.",
        "agents": [
            {"role": "Senior Market Data Analyst", "purpose": "Gather competitive data from public sources and news"},
            {"role": "Senior Competitive Intelligence Analyst", "purpose": "Profile competitors, build SWOT analyses"},
            {"role": "Chief Technology Scout", "purpose": "Assess competitor technology stacks and patents"},
            {"role": "Executive Report Writer", "purpose": "Create competitive battle cards"},
        ],
        "tasks": 4,
        "process": "sequential",
    },
    {
        "id": "strategy",
        "name": "Strategic Advisory",
        "description": "Strategic option development using Ansoff/BCG/Value Chain frameworks, financial modelling, and risk assessment.",
        "agents": [
            {"role": "Chief Strategy Advisor", "purpose": "Develop strategic options and manage the crew (hierarchical manager)"},
            {"role": "Senior Financial Analyst", "purpose": "Build DCF models, scenario analysis, financial evaluation"},
            {"role": "Chief Risk Analyst", "purpose": "Identify and score strategic risks, develop mitigations"},
        ],
        "tasks": 3,
        "process": "hierarchical",
    },
    {
        "id": "due_diligence",
        "name": "M&A Due Diligence",
        "description": "Full acquisition due diligence covering financial, market, technology, and risk workstreams.",
        "agents": [
            {"role": "Senior Financial Analyst", "purpose": "Revenue quality, normalised EBITDA, working capital, debt analysis"},
            {"role": "Senior Industry Researcher", "purpose": "Market position, competitive moat, industry dynamics"},
            {"role": "Chief Technology Scout", "purpose": "Tech stack, technical debt, IP evaluation, scalability"},
            {"role": "Chief Risk Analyst", "purpose": "Legal, regulatory, customer concentration, key person risks"},
            {"role": "Executive Report Writer", "purpose": "Synthesis report with buy/pass recommendation"},
        ],
        "tasks": 5,
        "process": "sequential",
    },
]


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

async def handle_list_crew_types(_args: dict[str, Any]) -> dict:
    """Return metadata about all available crew types."""
    return {"crew_types": _CREW_TYPES, "total": len(_CREW_TYPES)}


async def _call_backend(method: str, path: str, token: str | None = None, **kwargs) -> dict:
    """Call the backend REST API."""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=300) as client:
        resp = await getattr(client, method)(path, headers=headers, **kwargs)
        resp.raise_for_status()
        return resp.json()


async def _get_demo_token() -> str:
    """Obtain a JWT token using the demo analyst account."""
    data = await _call_backend("post", "/auth/login", json={"email": "analyst@example.com", "password": "analyst1234"})
    return data["access_token"]


async def _ensure_project(token: str, industry: str, market: str, target_company: str | None = None) -> str:
    """Find or create a research project for the given parameters."""
    projects = await _call_backend("get", "/api/projects", token=token)
    for p in projects.get("items", []):
        if p["industry"] == industry and p["market"] == market:
            return p["id"]

    project = await _call_backend(
        "post",
        "/api/projects",
        token=token,
        json={
            "name": f"{market} in {industry} Research",
            "description": f"Research project for {market} market in {industry}",
            "industry": industry,
            "market": market,
            "target_company": target_company,
        },
    )
    return project["id"]


async def handle_market_research(args: dict[str, Any]) -> dict:
    """Launch a market research crew via the backend API."""
    industry = args["industry"]
    market = args["market"]

    token = await _get_demo_token()
    project_id = await _ensure_project(token, industry, market)

    execution = await _call_backend(
        "post",
        f"/api/projects/{project_id}/crews",
        token=token,
        json={"crew_type": "market_research", "process_type": "sequential"},
    )

    return {
        "status": "launched",
        "execution_id": execution["id"],
        "project_id": project_id,
        "crew_type": "market_research",
        "message": f"Market research crew launched for {market} in {industry}. Use get_execution_status to check progress.",
    }


async def handle_competitive_intel(args: dict[str, Any]) -> dict:
    """Launch a competitive intelligence crew."""
    industry = args["industry"]
    market = args["market"]
    competitors = args.get("competitors")

    token = await _get_demo_token()
    project_id = await _ensure_project(token, industry, market)

    params = {}
    if competitors:
        params["competitors"] = competitors

    execution = await _call_backend(
        "post",
        f"/api/projects/{project_id}/crews",
        token=token,
        json={
            "crew_type": "competitive_intel",
            "process_type": "sequential",
            "parameters": params,
        },
    )

    return {
        "status": "launched",
        "execution_id": execution["id"],
        "project_id": project_id,
        "crew_type": "competitive_intel",
        "message": f"Competitive intelligence crew launched for {market} in {industry}.",
    }


async def handle_strategy_advisory(args: dict[str, Any]) -> dict:
    """Launch a strategy advisory crew."""
    industry = args["industry"]
    market = args["market"]
    context = args.get("strategic_context")

    token = await _get_demo_token()
    project_id = await _ensure_project(token, industry, market)

    params = {}
    if context:
        params["strategic_context"] = context

    execution = await _call_backend(
        "post",
        f"/api/projects/{project_id}/crews",
        token=token,
        json={
            "crew_type": "strategy",
            "process_type": "hierarchical",
            "parameters": params,
        },
    )

    return {
        "status": "launched",
        "execution_id": execution["id"],
        "project_id": project_id,
        "crew_type": "strategy",
        "message": f"Strategy advisory crew launched with hierarchical process for {market} in {industry}.",
    }


async def handle_due_diligence(args: dict[str, Any]) -> dict:
    """Launch a due diligence crew."""
    industry = args["industry"]
    market = args["market"]
    target = args["target_company"]

    token = await _get_demo_token()
    project_id = await _ensure_project(token, industry, market, target_company=target)

    execution = await _call_backend(
        "post",
        f"/api/projects/{project_id}/crews",
        token=token,
        json={"crew_type": "due_diligence", "process_type": "sequential"},
    )

    return {
        "status": "launched",
        "execution_id": execution["id"],
        "project_id": project_id,
        "crew_type": "due_diligence",
        "target_company": target,
        "message": f"Due diligence crew launched for acquisition of {target} in {market}.",
    }


async def handle_get_execution_status(args: dict[str, Any]) -> dict:
    """Check execution status by querying the backend."""
    execution_id = args["execution_id"]

    token = await _get_demo_token()

    # We need the project_id -- list projects and find the execution
    projects = await _call_backend("get", "/api/projects", token=token)
    for project in projects.get("items", []):
        try:
            status_resp = await _call_backend(
                "get",
                f"/api/projects/{project['id']}/crews/{execution_id}",
                token=token,
            )
            return status_resp
        except httpx.HTTPStatusError:
            continue

    return {"error": "Execution not found", "execution_id": execution_id}
