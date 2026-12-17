"""MCP tool handlers: dispatch calls to the Customer 360 backend API."""

from __future__ import annotations

import os
from typing import Any

import httpx

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
API_TOKEN = os.getenv("API_TOKEN", "")

_client: httpx.AsyncClient | None = None


async def _get_client() -> httpx.AsyncClient:
    """Lazy-init shared HTTP client."""
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=BACKEND_URL,
            timeout=60.0,
            headers={"Authorization": f"Bearer {API_TOKEN}"} if API_TOKEN else {},
        )
    return _client


# ---------------------------------------------------------------------------
# Route map: MCP tool name -> (method, path, body_fields)
# ---------------------------------------------------------------------------
TOOL_ROUTES: dict[str, dict[str, Any]] = {
    "customer360_segment_customers": {
        "method": "POST",
        "path": "/api/segments/run",
        "body_map": {
            "segment_type": "segment_type",
            "lookback_days": "lookback_days",
            "num_quantiles": "num_quantiles",
        },
    },
    "customer360_predict_clv": {
        "method": "POST",
        "path": "/api/predictions/clv",
        "body_map": {
            "customer_ids": "customer_ids",
            "horizon_days": "horizon_days",
        },
    },
    "customer360_predict_churn": {
        "method": "POST",
        "path": "/api/predictions/churn",
        "body_map": {
            "customer_ids": "customer_ids",
            "horizon_days": "horizon_days",
        },
    },
    "customer360_recommend_action": {
        "method": "GET",
        "path_template": "/api/predictions/recommendations/{customer_id}",
        "query_params": ["include_products", "include_channel", "include_timing"],
    },
    "customer360_profile_customer": {
        "method": "GET",
        "path_template": "/api/customers/{customer_id}/profile",
    },
    "customer360_analyze_sentiment": {
        "method": "GET",
        "path_template": "/api/predictions/sentiment/{customer_id}",
        "fallback_path": "/api/predictions/sentiment",
        "query_params": ["lookback_days", "include_trend"],
    },
    "customer360_campaign_roi": {
        "method": "GET",
        "path_template": "/api/campaigns/{campaign_id}/roi",
        "query_params": ["attribution_model"],
    },
    "customer360_chat": {
        "method": "POST",
        "path": "/api/agent/chat",
        "body_map": {
            "message": "message",
            "conversation_id": "conversation_id",
        },
    },
}


async def dispatch_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch an MCP tool call to the corresponding backend API endpoint."""
    route = TOOL_ROUTES.get(name)
    if not route:
        return {"error": f"Unknown tool: {name}"}

    client = await _get_client()
    method = route["method"]

    # Build URL
    if "path_template" in route:
        path = route["path_template"]
        # Substitute path parameters from arguments
        for key in list(arguments.keys()):
            placeholder = "{" + key + "}"
            if placeholder in path:
                path = path.replace(placeholder, str(arguments.pop(key)))

        # If we still have a placeholder and there's a fallback path
        if "{" in path and "fallback_path" in route:
            path = route["fallback_path"]
    else:
        path = route["path"]

    if method == "GET":
        query_keys = route.get("query_params", [])
        params = {k: v for k, v in arguments.items() if k in query_keys and v is not None}
        resp = await client.get(path, params=params)
    elif method == "POST":
        body_map = route.get("body_map", {})
        body = {}
        for arg_key, body_key in body_map.items():
            if arg_key in arguments and arguments[arg_key] is not None:
                body[body_key] = arguments[arg_key]
        resp = await client.post(path, json=body)
    else:
        return {"error": f"Unsupported HTTP method: {method}"}

    if resp.status_code >= 400:
        return {
            "error": f"Backend returned {resp.status_code}",
            "detail": resp.text[:500],
        }

    return resp.json()
