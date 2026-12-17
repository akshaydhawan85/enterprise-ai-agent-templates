"""MCP tool execution handlers that call the backend API."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
API_TOKEN = os.environ.get("MCP_API_TOKEN", "")


class StoreOperationsHandlers:
    """Dispatches MCP tool calls to the backend REST API."""

    def __init__(self):
        self.base_url = BACKEND_URL.rstrip("/")
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_TOKEN}" if API_TOKEN else "",
        }

    async def dispatch(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Route a tool call to the appropriate backend endpoint."""
        router = {
            "generate_schedule": self._generate_schedule,
            "audit_inventory": self._audit_inventory,
            "analyze_shrinkage": self._analyze_shrinkage,
            "score_store": self._score_store,
            "assign_tasks": self._assign_tasks,
            "forecast_traffic": self._forecast_traffic,
            "optimize_labor": self._optimize_labor,
            "benchmark_stores": self._benchmark_stores,
        }

        handler = router.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        return await handler(arguments)

    async def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Make a POST request to the backend API."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}{path}",
                json=payload,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _get(self, path: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """Make a GET request to the backend API."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.base_url}{path}",
                params=params,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _generate_schedule(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {
            "store_id": store_id,
            "week_start": args["week_start"],
        }
        if "labor_budget_pct_override" in args:
            payload["labor_budget_override"] = args["labor_budget_pct_override"]
        return await self._post(f"/api/scheduling/{store_id}/generate", payload)

    async def _audit_inventory(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {"store_id": store_id}
        if "department" in args:
            payload["department"] = args["department"]
        if "date_from" in args:
            payload["date_from"] = args["date_from"]
        if "date_to" in args:
            payload["date_to"] = args["date_to"]
        return await self._post(f"/api/inventory/{store_id}/audit", payload)

    async def _analyze_shrinkage(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {"store_id": store_id}
        if "date_from" in args:
            payload["date_from"] = args["date_from"]
        if "date_to" in args:
            payload["date_to"] = args["date_to"]
        return await self._post(f"/api/inventory/{store_id}/shrinkage/analysis", payload)

    async def _score_store(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {"store_id": store_id}
        if "date_from" in args:
            payload["date_from"] = args["date_from"]
        if "date_to" in args:
            payload["date_to"] = args["date_to"]
        if "include_peer_comparison" in args:
            payload["include_peer_comparison"] = args["include_peer_comparison"]
        return await self._post(f"/api/performance/{store_id}/scorecard", payload)

    async def _assign_tasks(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        params = {}
        if "target_date" in args:
            params["target_date"] = args["target_date"]
        return await self._post(f"/api/tasks/{store_id}/generate", params)

    async def _forecast_traffic(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {
            "store_id": store_id,
            "forecast_date": args["forecast_date"],
        }
        if "include_staffing_overlay" in args:
            payload["include_staffing_overlay"] = args["include_staffing_overlay"]
        return await self._post(f"/api/traffic/{store_id}/forecast", payload)

    async def _optimize_labor(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Labor optimization is handled by the agent tool directly.
        For MCP, we use the agent chat endpoint with a structured prompt.
        """
        store_id = args["store_id"]
        week_start = args["week_start"]
        payload = {
            "message": f"Optimize labor allocation for store {store_id} for the week starting {week_start}. "
                       f"Analyze current schedule distribution vs sales contribution by department.",
            "store_id": store_id,
        }
        return await self._post("/api/agent/chat", payload)

    async def _benchmark_stores(self, args: Dict[str, Any]) -> Dict[str, Any]:
        store_id = args["store_id"]
        payload = {
            "store_id": store_id,
            "comparison_group": args.get("comparison_group", "district"),
        }
        if "date_from" in args:
            payload["date_from"] = args["date_from"]
        if "date_to" in args:
            payload["date_to"] = args["date_to"]
        return await self._post(f"/api/performance/{store_id}/benchmark", payload)
