"""
Tests for the SAP S/4HANA OData client — CSRF tokens, GET/POST/PATCH,
batch requests, and entity-specific methods.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import respx

from config import settings


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


BASE_URL = settings.sap_base_url.rstrip("/")


# ---------------------------------------------------------------------------
# CSRF Token Handling
# ---------------------------------------------------------------------------


class TestCSRFToken:
    @pytest.mark.asyncio
    @respx.mock
    async def test_fetch_csrf_token(self):
        from integrations.sap_client import SAPClient

        route = respx.get(f"{BASE_URL}/API_MATERIAL_STOCK_SRV/A_MatlStkInAcctMod").mock(
            return_value=httpx.Response(200, headers={"x-csrf-token": "test-token-123"})
        )
        client = SAPClient()
        async with httpx.AsyncClient() as hc:
            token = await client._fetch_csrf_token(hc)

        assert token == "test-token-123"
        assert client._csrf_token == "test-token-123"

    @pytest.mark.asyncio
    @respx.mock
    async def test_csrf_token_stored(self):
        from integrations.sap_client import SAPClient

        respx.get(f"{BASE_URL}/API_MATERIAL_STOCK_SRV/A_MatlStkInAcctMod").mock(
            return_value=httpx.Response(200, headers={"x-csrf-token": "stored-token"})
        )
        client = SAPClient()
        async with httpx.AsyncClient() as hc:
            await client._fetch_csrf_token(hc)

        headers = client._write_headers()
        assert headers["X-CSRF-Token"] == "stored-token"

    def test_write_headers_without_token(self):
        from integrations.sap_client import SAPClient

        client = SAPClient()
        headers = client._write_headers()
        assert headers["X-CSRF-Token"] == ""
        assert headers["Content-Type"] == "application/json"


# ---------------------------------------------------------------------------
# Query builder
# ---------------------------------------------------------------------------


class TestQueryBuilder:
    def test_build_params_filters(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(filters=["Material eq 'MAT-100'", "Plant eq '1000'"])
        assert params["$filter"] == "Material eq 'MAT-100' and Plant eq '1000'"

    def test_build_params_select(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(select=["Material", "Plant"])
        assert params["$select"] == "Material,Plant"

    def test_build_params_expand(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(expand=["to_Description"])
        assert params["$expand"] == "to_Description"

    def test_build_params_pagination(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(top=50, skip=100)
        assert params["$top"] == "50"
        assert params["$skip"] == "100"

    def test_build_params_orderby(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(orderby="Material asc")
        assert params["$orderby"] == "Material asc"

    def test_build_params_sap_client(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(sap_client="200")
        assert params["sap-client"] == "200"

    def test_build_params_empty(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params()
        assert params == {}

    def test_build_params_all(self):
        from integrations.sap_client import SAPClient

        params = SAPClient._build_params(
            filters=["f1"], select=["s1"], expand=["e1"],
            top=10, skip=5, orderby="o1", sap_client="100",
        )
        assert len(params) == 7


# ---------------------------------------------------------------------------
# GET requests
# ---------------------------------------------------------------------------


class TestGetRequests:
    @pytest.mark.asyncio
    @respx.mock
    async def test_get_material(self):
        from integrations.sap_client import SAPClient

        respx.get(url__regex=r".*/API_PRODUCT_SRV/A_Product.*").mock(
            return_value=httpx.Response(200, json={
                "d": {"Product": "MAT-100", "ProductType": "FERT", "BaseUnit": "EA"},
            })
        )
        client = SAPClient()
        result = await client.get_material("MAT-100")
        assert result["Product"] == "MAT-100"

    @pytest.mark.asyncio
    @respx.mock
    async def test_get_inventory_positions(self):
        from integrations.sap_client import SAPClient

        respx.get(url__regex=r".*/API_MATERIAL_STOCK_SRV.*").mock(
            return_value=httpx.Response(200, json={
                "d": {
                    "results": [
                        {
                            "Material": "MAT-100",
                            "Plant": "1000",
                            "StorageLocation": "0001",
                            "MatlWrhsStkQtyInMatlBaseUnit": "5000",
                            "MaterialBaseUnit": "EA",
                        }
                    ]
                }
            })
        )
        client = SAPClient()
        positions = await client.get_inventory_positions("MAT-100", "1000")
        assert len(positions) == 1
        assert positions[0]["unrestricted_stock"] == 5000.0

    @pytest.mark.asyncio
    @respx.mock
    async def test_search_materials(self):
        from integrations.sap_client import SAPClient

        respx.get(url__regex=r".*/API_PRODUCT_SRV/A_Product.*").mock(
            return_value=httpx.Response(200, json={
                "d": {"results": [{"Product": "MAT-100"}, {"Product": "MAT-200"}]}
            })
        )
        client = SAPClient()
        results = await client.search_materials(product_group="ELEC")
        assert len(results) == 2


# ---------------------------------------------------------------------------
# POST (create PO, CSRF retry)
# ---------------------------------------------------------------------------


class TestPostRequests:
    @pytest.mark.asyncio
    @respx.mock
    async def test_create_purchase_order(self):
        from integrations.sap_client import SAPClient

        # CSRF fetch
        respx.get(url__regex=r".*/API_MATERIAL_STOCK_SRV.*").mock(
            return_value=httpx.Response(200, headers={"x-csrf-token": "token-abc"})
        )
        # PO create
        respx.post(url__regex=r".*/API_PURCHASEORDER_PROCESS_SRV.*").mock(
            return_value=httpx.Response(201, json={"PurchaseOrder": "4500000999"})
        )
        client = SAPClient()
        result = await client.create_purchase_order({"CompanyCode": "1000", "Supplier": "S1"})
        assert result["PurchaseOrder"] == "4500000999"

    @pytest.mark.asyncio
    @respx.mock
    async def test_csrf_retry_on_403(self):
        from integrations.sap_client import SAPClient

        # CSRF fetch (will be called twice)
        respx.get(url__regex=r".*/API_MATERIAL_STOCK_SRV.*").mock(
            return_value=httpx.Response(200, headers={"x-csrf-token": "new-token"})
        )
        call_count = 0

        def post_handler(request):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return httpx.Response(403)
            return httpx.Response(201, json={"PurchaseOrder": "RETRY-PO"})

        respx.post(url__regex=r".*/API_PURCHASEORDER_PROCESS_SRV.*").mock(side_effect=post_handler)
        client = SAPClient()
        result = await client.create_purchase_order({"CompanyCode": "1000"})
        assert result["PurchaseOrder"] == "RETRY-PO"
        assert call_count == 2


# ---------------------------------------------------------------------------
# Batch requests
# ---------------------------------------------------------------------------


class TestBatchRequests:
    @pytest.mark.asyncio
    @respx.mock
    async def test_batch_request(self):
        from integrations.sap_client import SAPClient

        respx.get(url__regex=r".*/API_MATERIAL_STOCK_SRV.*").mock(
            return_value=httpx.Response(200, headers={"x-csrf-token": "batch-tok"})
        )
        respx.post(url__regex=r".*\$batch.*").mock(
            return_value=httpx.Response(202, text="batch response OK")
        )
        client = SAPClient()
        result = await client.batch([
            {"method": "POST", "url": "/test/entity", "body": {"key": "value"}},
            {"method": "POST", "url": "/test/entity2", "body": {"key2": "value2"}},
        ])
        assert result[0]["status"] == 202
