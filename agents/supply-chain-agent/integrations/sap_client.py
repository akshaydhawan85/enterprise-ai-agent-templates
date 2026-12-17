"""
SAP S/4HANA OData v4 client with proper CSRF token handling, batch
requests, and query builder for common supply-chain entities.
"""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import quote

import httpx

from config import settings

logger = logging.getLogger(__name__)


class SAPClient:
    """Async HTTP client for SAP S/4HANA OData v4 APIs."""

    def __init__(self) -> None:
        self.base_url = settings.sap_base_url.rstrip("/")
        self.auth = (settings.sap_username, settings.sap_password)
        self.sap_client = settings.sap_client
        self._csrf_token: Optional[str] = None
        self._cookies: dict[str, str] = {}

    # ── CSRF handling ────────────────────────────────────────────────

    async def _fetch_csrf_token(self, client: httpx.AsyncClient) -> str:
        """
        SAP OData pattern: send a GET with `X-CSRF-Token: Fetch` header
        to obtain a valid token for subsequent write operations.
        """
        resp = await client.get(
            f"{self.base_url}/API_MATERIAL_STOCK_SRV/A_MatlStkInAcctMod",
            params={"$top": "1", "sap-client": self.sap_client},
            headers={"X-CSRF-Token": "Fetch", "Accept": "application/json"},
            auth=self.auth,
        )
        resp.raise_for_status()
        token = resp.headers.get("x-csrf-token", "")
        # Persist cookies (SAP requires the session cookie alongside the token)
        self._cookies = dict(resp.cookies)
        self._csrf_token = token
        logger.debug("Fetched CSRF token: %s...", token[:8] if token else "NONE")
        return token

    def _write_headers(self) -> dict[str, str]:
        return {
            "X-CSRF-Token": self._csrf_token or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    # ── Query builder ────────────────────────────────────────────────

    @staticmethod
    def _build_params(
        *,
        filters: list[str] | None = None,
        select: list[str] | None = None,
        expand: list[str] | None = None,
        top: int | None = None,
        skip: int | None = None,
        orderby: str | None = None,
        sap_client: str | None = None,
    ) -> dict[str, str]:
        params: dict[str, str] = {}
        if filters:
            params["$filter"] = " and ".join(filters)
        if select:
            params["$select"] = ",".join(select)
        if expand:
            params["$expand"] = ",".join(expand)
        if top is not None:
            params["$top"] = str(top)
        if skip is not None:
            params["$skip"] = str(skip)
        if orderby:
            params["$orderby"] = orderby
        if sap_client:
            params["sap-client"] = sap_client
        return params

    # ── Generic helpers ──────────────────────────────────────────────

    async def _get(self, path: str, **query_kwargs: Any) -> dict[str, Any]:
        params = self._build_params(sap_client=self.sap_client, **query_kwargs)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{self.base_url}/{path}",
                params=params,
                headers={"Accept": "application/json"},
                auth=self.auth,
            )
            resp.raise_for_status()
            return resp.json()

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0, cookies=self._cookies) as client:
            if not self._csrf_token:
                await self._fetch_csrf_token(client)

            resp = await client.post(
                f"{self.base_url}/{path}",
                json=payload,
                headers=self._write_headers(),
                params={"sap-client": self.sap_client},
                auth=self.auth,
            )

            # Token may have expired — retry once
            if resp.status_code == 403:
                logger.info("CSRF token expired, refetching...")
                await self._fetch_csrf_token(client)
                resp = await client.post(
                    f"{self.base_url}/{path}",
                    json=payload,
                    headers=self._write_headers(),
                    params={"sap-client": self.sap_client},
                    auth=self.auth,
                )

            resp.raise_for_status()
            return resp.json() if resp.content else {}

    async def _patch(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0, cookies=self._cookies) as client:
            if not self._csrf_token:
                await self._fetch_csrf_token(client)

            resp = await client.patch(
                f"{self.base_url}/{path}",
                json=payload,
                headers=self._write_headers(),
                params={"sap-client": self.sap_client},
                auth=self.auth,
            )

            if resp.status_code == 403:
                await self._fetch_csrf_token(client)
                resp = await client.patch(
                    f"{self.base_url}/{path}",
                    json=payload,
                    headers=self._write_headers(),
                    params={"sap-client": self.sap_client},
                    auth=self.auth,
                )

            resp.raise_for_status()
            return resp.json() if resp.content else {}

    # ── Batch request ────────────────────────────────────────────────

    async def batch(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        OData v4 $batch with changeset boundaries.

        Each item in `requests` is:
            {"method": "POST", "url": "...", "body": {...}}
        """
        boundary = "batch_supply_chain"
        changeset_boundary = "changeset_001"

        body_parts: list[str] = []
        body_parts.append(f"--{boundary}")
        body_parts.append(
            f"Content-Type: multipart/mixed; boundary={changeset_boundary}\n"
        )

        for idx, req in enumerate(requests):
            body_parts.append(f"--{changeset_boundary}")
            body_parts.append("Content-Type: application/http")
            body_parts.append(f"Content-Transfer-Encoding: binary\n")
            body_parts.append(f"{req['method']} {req['url']} HTTP/1.1")
            body_parts.append("Content-Type: application/json")
            body_parts.append(f"Accept: application/json\n")
            if req.get("body"):
                import json as _json
                body_parts.append(_json.dumps(req["body"]))
            body_parts.append("")

        body_parts.append(f"--{changeset_boundary}--")
        body_parts.append(f"--{boundary}--")

        payload = "\r\n".join(body_parts)

        async with httpx.AsyncClient(timeout=60.0, cookies=self._cookies) as client:
            if not self._csrf_token:
                await self._fetch_csrf_token(client)

            headers = self._write_headers()
            headers["Content-Type"] = f"multipart/mixed; boundary={boundary}"

            resp = await client.post(
                f"{self.base_url}/$batch",
                content=payload,
                headers=headers,
                params={"sap-client": self.sap_client},
                auth=self.auth,
            )
            resp.raise_for_status()
            # Simplified: return raw text; full implementation would parse multipart
            return [{"status": resp.status_code, "body": resp.text}]

    # ── Material Master ──────────────────────────────────────────────

    async def get_material(self, material_number: str) -> dict[str, Any]:
        data = await self._get(
            f"API_PRODUCT_SRV/A_Product('{quote(material_number)}')",
            select=["Product", "ProductType", "BaseUnit", "ProductGroup"],
            expand=["to_Description"],
        )
        return data.get("d", data)

    async def search_materials(
        self,
        product_group: str | None = None,
        search_term: str | None = None,
        top: int = 50,
    ) -> list[dict[str, Any]]:
        filters = []
        if product_group:
            filters.append(f"ProductGroup eq '{product_group}'")
        if search_term:
            filters.append(f"contains(Product,'{search_term}')")

        data = await self._get(
            "API_PRODUCT_SRV/A_Product",
            filters=filters or None,
            select=["Product", "ProductType", "BaseUnit", "ProductGroup"],
            top=top,
        )
        return data.get("d", {}).get("results", data.get("value", []))

    # ── Inventory ────────────────────────────────────────────────────

    async def get_inventory_positions(
        self,
        material_number: str,
        plant: str | None = None,
    ) -> list[dict[str, Any]]:
        filters = [f"Material eq '{material_number}'"]
        if plant:
            filters.append(f"Plant eq '{plant}'")

        data = await self._get(
            "API_MATERIAL_STOCK_SRV/A_MatlStkInAcctMod",
            filters=filters,
            select=[
                "Material", "Plant", "StorageLocation",
                "MatlWrhsStkQtyInMatlBaseUnit",
                "MaterialBaseUnit",
            ],
        )
        raw = data.get("d", {}).get("results", data.get("value", []))
        return [
            {
                "material_number": r.get("Material", material_number),
                "plant": r.get("Plant", plant or ""),
                "storage_location": r.get("StorageLocation", ""),
                "unrestricted_stock": float(r.get("MatlWrhsStkQtyInMatlBaseUnit", 0)),
                "unit": r.get("MaterialBaseUnit", "EA"),
            }
            for r in raw
        ]

    # ── Purchase Orders ──────────────────────────────────────────────

    async def create_purchase_order(self, po_data: dict[str, Any]) -> dict[str, Any]:
        """Create a PO via API_PURCHASEORDER_PROCESS_SRV."""
        return await self._post(
            "API_PURCHASEORDER_PROCESS_SRV/A_PurchaseOrder",
            po_data,
        )

    async def get_purchase_order(self, po_number: str) -> dict[str, Any]:
        data = await self._get(
            f"API_PURCHASEORDER_PROCESS_SRV/A_PurchaseOrder('{po_number}')",
            expand=["to_PurchaseOrderItem"],
        )
        return data.get("d", data)

    # ── Available-to-Promise ─────────────────────────────────────────

    async def check_atp(
        self,
        material_number: str,
        plant: str,
        requested_quantity: float,
        requested_date: str,
    ) -> dict[str, Any]:
        """
        ATP check — calls the ATP function import. Simplified wrapper;
        real implementation uses /API_ATP_SRV with appropriate parameters.
        """
        payload = {
            "Material": material_number,
            "Plant": plant,
            "RequestedQuantity": str(requested_quantity),
            "RequestedDate": requested_date,
        }
        return await self._post("API_ATP_SRV/CheckATP", payload)
