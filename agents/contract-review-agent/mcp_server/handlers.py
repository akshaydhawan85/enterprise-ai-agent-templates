"""MCP tool handlers that delegate to the backend API."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

BACKEND_URL = "http://localhost:8000/api/v1"


class ContractReviewHandlers:
    """Handles MCP tool calls by delegating to the FastAPI backend."""

    def __init__(self, backend_url: str = BACKEND_URL, api_token: str | None = None):
        self.backend_url = backend_url
        self.headers = {}
        if api_token:
            self.headers["Authorization"] = f"Bearer {api_token}"

    async def handle(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a tool call to the appropriate handler method."""
        dispatch = {
            "upload_contract": self._upload_contract,
            "analyze_contract": self._analyze_contract,
            "get_risk_summary": self._get_risk_summary,
            "get_obligations": self._get_obligations,
            "get_redlines": self._get_redlines,
            "get_executive_summary": self._get_executive_summary,
            "check_playbook": self._check_playbook,
            "compare_market": self._compare_market,
        }

        handler = dispatch.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        return await handler(arguments)

    async def _upload_contract(self, args: dict[str, Any]) -> dict[str, Any]:
        """Upload a contract file to the backend."""
        file_path = args["file_path"]
        async with httpx.AsyncClient() as client:
            with open(file_path, "rb") as f:
                files = {"file": (file_path.split("/")[-1], f)}
                data = {
                    "contract_type": args.get("contract_type", "other"),
                    "company_position": args.get("company_position", "buyer"),
                }
                if args.get("counterparty"):
                    data["counterparty"] = args["counterparty"]

                response = await client.post(
                    f"{self.backend_url}/contracts",
                    files=files,
                    data=data,
                    headers=self.headers,
                )
                response.raise_for_status()
                return response.json()

    async def _analyze_contract(self, args: dict[str, Any]) -> dict[str, Any]:
        """Trigger full contract analysis."""
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                f"{self.backend_url}/analysis/trigger",
                json={"contract_id": args["contract_id"]},
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _get_risk_summary(self, args: dict[str, Any]) -> dict[str, Any]:
        """Get risk summary for a contract."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.backend_url}/analysis/risk-summary/{args['contract_id']}",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _get_obligations(self, args: dict[str, Any]) -> dict[str, Any]:
        """Get obligations calendar for a contract."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.backend_url}/analysis/obligations/{args['contract_id']}",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _get_redlines(self, args: dict[str, Any]) -> dict[str, Any]:
        """Get redline suggestions for a contract."""
        params = {}
        if args.get("option_level"):
            params["option_level"] = args["option_level"]

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.backend_url}/redlines/{args['contract_id']}",
                params=params,
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _get_executive_summary(self, args: dict[str, Any]) -> dict[str, Any]:
        """Get executive summary for a contract."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.backend_url}/analysis/summary/{args['contract_id']}",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _check_playbook(self, args: dict[str, Any]) -> dict[str, Any]:
        """Check contract against playbook."""
        async with httpx.AsyncClient() as client:
            # Use the analysis trigger with playbook check
            response = await client.post(
                f"{self.backend_url}/analysis/trigger",
                json={
                    "contract_id": args["contract_id"],
                    "run_clause_extraction": False,
                    "run_risk_analysis": False,
                    "run_obligation_tracking": False,
                    "run_playbook_check": True,
                    "run_market_comparison": False,
                    "run_missing_clause_detection": False,
                    "run_redline_generation": False,
                },
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()

    async def _compare_market(self, args: dict[str, Any]) -> dict[str, Any]:
        """Get market comparison for a contract."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.backend_url}/analysis/comparison/{args['contract_id']}",
                headers=self.headers,
            )
            response.raise_for_status()
            return response.json()
