"""
Oracle SCM Cloud REST API client — supply plans, purchase orders, inventory.
Uses OAuth2 client-credentials flow for authentication.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)


class OracleToken:
    """Cached OAuth2 bearer token with expiry tracking."""

    def __init__(self) -> None:
        self.access_token: str = ""
        self.expires_at: float = 0.0

    @property
    def is_valid(self) -> bool:
        return bool(self.access_token) and time.time() < self.expires_at - 30

    def update(self, access_token: str, expires_in: int) -> None:
        self.access_token = access_token
        self.expires_at = time.time() + expires_in


class OracleSCMClient:
    """Async client for Oracle Fusion SCM Cloud REST APIs."""

    def __init__(self) -> None:
        self.base_url = settings.oracle_base_url.rstrip("/")
        self.token_url = settings.oracle_token_url
        self.client_id = settings.oracle_client_id
        self.client_secret = settings.oracle_client_secret
        self._token = OracleToken()

    # ── Auth ─────────────────────────────────────────────────────────

    async def _ensure_token(self, client: httpx.AsyncClient) -> str:
        """Obtain or refresh an OAuth2 client-credentials token."""
        if self._token.is_valid:
            return self._token.access_token

        logger.debug("Requesting new Oracle OAuth2 token")
        resp = await client.post(
            self.token_url,
            data={
                "grant_type": "client_credentials",
                "scope": "urn:opc:resource:consumer::all",
            },
            auth=(self.client_id, self.client_secret),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        body = resp.json()
        self._token.update(body["access_token"], int(body.get("expires_in", 3600)))
        return self._token.access_token

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    # ── Generic helpers ──────────────────────────────────────────────

    async def _get(
        self,
        path: str,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await self._ensure_token(client)
            resp = await client.get(
                f"{self.base_url}/{path}",
                params=params or {},
                headers=self._auth_headers(),
            )
            resp.raise_for_status()
            return resp.json()

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await self._ensure_token(client)
            resp = await client.post(
                f"{self.base_url}/{path}",
                json=payload,
                headers=self._auth_headers(),
            )
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    async def _patch(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await self._ensure_token(client)
            resp = await client.patch(
                f"{self.base_url}/{path}",
                json=payload,
                headers=self._auth_headers(),
            )
            resp.raise_for_status()
            return resp.json() if resp.content else {}

    # ── Supply Plans ─────────────────────────────────────────────────

    async def get_supply_plans(
        self,
        plan_name: Optional[str] = None,
        limit: int = 25,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """
        GET /supplyChainPlanning/supplyPlans
        """
        params: dict[str, str] = {
            "limit": str(limit),
            "offset": str(offset),
        }
        if plan_name:
            params["q"] = f"PlanName={plan_name}"

        data = await self._get("supplyChainPlanning/supplyPlans", params)
        return data.get("items", [])

    async def get_supply_plan_detail(self, plan_id: int) -> dict[str, Any]:
        return await self._get(f"supplyChainPlanning/supplyPlans/{plan_id}")

    async def get_planned_orders(
        self,
        plan_id: int,
        item: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {"limit": str(limit)}
        if item:
            params["q"] = f"ItemNumber={item}"
        data = await self._get(
            f"supplyChainPlanning/supplyPlans/{plan_id}/child/PlannedOrders",
            params,
        )
        return data.get("items", [])

    # ── Purchase Orders ──────────────────────────────────────────────

    async def get_purchase_orders(
        self,
        status: Optional[str] = None,
        supplier: Optional[str] = None,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        """
        GET /procurement/purchaseOrders
        """
        params: dict[str, str] = {"limit": str(limit)}
        q_parts: list[str] = []
        if status:
            q_parts.append(f"Status={status}")
        if supplier:
            q_parts.append(f"Supplier={supplier}")
        if q_parts:
            params["q"] = ";".join(q_parts)

        data = await self._get("procurement/purchaseOrders", params)
        return data.get("items", [])

    async def create_purchase_order(self, po_data: dict[str, Any]) -> dict[str, Any]:
        """
        POST /procurement/purchaseOrders
        """
        return await self._post("procurement/purchaseOrders", po_data)

    async def update_purchase_order(
        self, po_id: int, updates: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._patch(f"procurement/purchaseOrders/{po_id}", updates)

    # ── Inventory ────────────────────────────────────────────────────

    async def get_inventory_balances(
        self,
        item_number: Optional[str] = None,
        organization: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """
        GET /inventoryManagement/inventoryBalances
        """
        params: dict[str, str] = {"limit": str(limit)}
        q_parts: list[str] = []
        if item_number:
            q_parts.append(f"ItemNumber={item_number}")
        if organization:
            q_parts.append(f"OrganizationCode={organization}")
        if q_parts:
            params["q"] = ";".join(q_parts)

        data = await self._get("inventoryManagement/inventoryBalances", params)
        return data.get("items", [])

    async def get_onhand_quantities(
        self,
        item_number: str,
        organization: str,
    ) -> dict[str, Any]:
        """
        GET /inventoryManagement/onhandQuantities with query filters.
        """
        params = {
            "q": f"ItemNumber={item_number};OrganizationCode={organization}",
            "limit": "10",
        }
        data = await self._get("inventoryManagement/onhandQuantities", params)
        items = data.get("items", [])
        total = sum(float(i.get("OnhandQuantity", 0)) for i in items)
        return {
            "item_number": item_number,
            "organization": organization,
            "total_onhand": total,
            "details": items,
        }

    # ── Shipments / ASN ──────────────────────────────────────────────

    async def get_shipment_lines(
        self,
        shipment_number: Optional[str] = None,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {"limit": str(limit)}
        if shipment_number:
            params["q"] = f"ShipmentNumber={shipment_number}"
        data = await self._get(
            "receivingShipments/shipmentLines", params,
        )
        return data.get("items", [])
