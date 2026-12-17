"""Tests for SEC EDGAR and FCA API clients (integrations/regulatory_feed.py).

All HTTP requests are mocked using respx — tests run fully offline.

Covers:
- SEC EDGAR search: success, empty results, HTTP errors, connection errors
- FCA register: search by name, lookup by FRN, empty params, HTTP errors
- Unified search dispatcher: routing by authority/jurisdiction
"""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx

from integrations.regulatory_feed import (
    FCA_REGISTER_BASE,
    SEC_EFTS_BASE,
    EdgarSearchResult,
    FcaFirmResult,
    search_fca_register,
    search_regulatory_sources,
    search_sec_edgar,
)


# ---------------------------------------------------------------------------
# SEC EDGAR — search_sec_edgar
# ---------------------------------------------------------------------------

class TestSearchSecEdgar:
    @respx.mock
    async def test_successful_search_returns_results(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(
                200,
                json={
                    "hits": {
                        "hits": [
                            {
                                "_id": "filing-001",
                                "_source": {
                                    "entity_name": "TestCorp Inc.",
                                    "file_num": "001-12345",
                                    "file_date": "2025-01-15",
                                    "form_type": "10-K",
                                    "display_names": ["Annual Report"],
                                    "entity_id": "12345",
                                    "file_name": "0001234567-25-000001.txt",
                                },
                                "highlight": {
                                    "content": ["climate <b>risk</b> disclosure"],
                                },
                            }
                        ]
                    }
                },
            )
        )

        results = await search_sec_edgar("climate risk")
        assert len(results) == 1
        assert results[0].filing_id == "filing-001"
        assert results[0].entity_name == "TestCorp Inc."
        assert results[0].form_type == "10-K"
        assert "climate" in results[0].highlights[0]

    @respx.mock
    async def test_empty_results(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(200, json={"hits": {"hits": []}})
        )
        results = await search_sec_edgar("nonexistent query xyz")
        assert results == []

    @respx.mock
    async def test_with_date_range(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(200, json={"hits": {"hits": []}})
        )
        results = await search_sec_edgar(
            "test",
            date_from=date(2025, 1, 1),
            date_to=date(2025, 6, 30),
        )
        assert results == []
        # Verify the date params were sent
        request = respx.calls[0].request
        assert "startdt" in str(request.url)
        assert "enddt" in str(request.url)

    @respx.mock
    async def test_with_form_types(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(200, json={"hits": {"hits": []}})
        )
        await search_sec_edgar("test", form_types=["10-K", "10-Q"])
        request = respx.calls[0].request
        assert "forms" in str(request.url)

    @respx.mock
    async def test_http_status_error_returns_empty(self):
        respx.get(SEC_EFTS_BASE).mock(return_value=httpx.Response(500, text="Server error"))
        results = await search_sec_edgar("test")
        assert results == []

    @respx.mock
    async def test_connection_error_returns_empty(self):
        respx.get(SEC_EFTS_BASE).mock(side_effect=httpx.ConnectError("Connection refused"))
        results = await search_sec_edgar("test")
        assert results == []

    @respx.mock
    async def test_timeout_returns_empty(self):
        respx.get(SEC_EFTS_BASE).mock(side_effect=httpx.ReadTimeout("Read timed out"))
        results = await search_sec_edgar("test")
        assert results == []

    @respx.mock
    async def test_user_agent_header_sent(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(200, json={"hits": {"hits": []}})
        )
        await search_sec_edgar("test")
        request = respx.calls[0].request
        assert "User-Agent" in request.headers  # httpx headers match case-insensitively; dict() lowercases them

    @respx.mock
    async def test_pagination_params(self):
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(200, json={"hits": {"hits": []}})
        )
        await search_sec_edgar("test", start=20, limit=10)
        request = respx.calls[0].request
        url_str = str(request.url)
        assert "from=20" in url_str
        assert "size=10" in url_str

    @respx.mock
    async def test_missing_display_names_handled(self):
        """If display_names is missing in source, description defaults to empty."""
        respx.get(SEC_EFTS_BASE).mock(
            return_value=httpx.Response(
                200,
                json={
                    "hits": {
                        "hits": [
                            {
                                "_id": "filing-002",
                                "_source": {
                                    "entity_name": "NoCorp",
                                    "file_num": "002",
                                    "file_date": "2025-03-01",
                                    "form_type": "8-K",
                                    "entity_id": "9999",
                                    "file_name": "filing.txt",
                                },
                                "highlight": {},
                            }
                        ]
                    }
                },
            )
        )
        results = await search_sec_edgar("test")
        assert results[0].description == ""
        assert results[0].highlights == []


# ---------------------------------------------------------------------------
# FCA Register — search_fca_register
# ---------------------------------------------------------------------------

class TestSearchFcaRegister:
    @respx.mock
    async def test_search_by_firm_name(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm").mock(
            return_value=httpx.Response(
                200,
                json={
                    "Data": [
                        {
                            "FRN": "123456",
                            "Organisation Name": "Barclays",
                            "Status": "Authorised",
                            "Status Effective Date": "2020-01-01",
                        }
                    ]
                },
            )
        )
        results = await search_fca_register(firm_name="Barclays")
        assert len(results) == 1
        assert results[0].firm_name == "Barclays"
        assert results[0].firm_reference_number == "123456"

    @respx.mock
    async def test_lookup_by_frn(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm/123456").mock(
            return_value=httpx.Response(
                200,
                json={
                    "Data": [
                        {
                            "FRN": "123456",
                            "Organisation Name": "HSBC",
                            "Status": "Authorised",
                            "Status Effective Date": "2019-06-15",
                        }
                    ]
                },
            )
        )
        results = await search_fca_register(firm_ref="123456")
        assert len(results) == 1
        assert results[0].firm_name == "HSBC"

    async def test_no_params_returns_empty(self):
        """Calling with no firm_name and no firm_ref should return empty."""
        results = await search_fca_register()
        assert results == []

    @respx.mock
    async def test_frn_lookup_empty_data(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm/999999").mock(
            return_value=httpx.Response(200, json={"Data": []})
        )
        results = await search_fca_register(firm_ref="999999")
        assert results == []

    @respx.mock
    async def test_http_error_returns_empty(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm").mock(
            return_value=httpx.Response(503, text="Service Unavailable")
        )
        results = await search_fca_register(firm_name="Test")
        assert results == []

    @respx.mock
    async def test_connection_error_returns_empty(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm").mock(
            side_effect=httpx.ConnectError("DNS resolution failed")
        )
        results = await search_fca_register(firm_name="Test")
        assert results == []

    @respx.mock
    async def test_details_url_contains_frn(self):
        respx.get(f"{FCA_REGISTER_BASE}/Firm").mock(
            return_value=httpx.Response(
                200,
                json={
                    "Data": [
                        {
                            "FRN": "555555",
                            "Organisation Name": "TestFirm",
                            "Status": "Authorised",
                            "Status Effective Date": "2023-01-01",
                        }
                    ]
                },
            )
        )
        results = await search_fca_register(firm_name="TestFirm")
        assert "555555" in results[0].details_url


# ---------------------------------------------------------------------------
# search_regulatory_sources (unified dispatcher)
# ---------------------------------------------------------------------------

class TestSearchRegulatorySources:
    async def test_routes_to_sec_for_us_jurisdiction(self):
        with patch(
            "integrations.regulatory_feed.search_sec_edgar",
            new_callable=AsyncMock,
            return_value=[
                EdgarSearchResult(
                    filing_id="f1",
                    entity_name="Test",
                    file_number="001",
                    filing_date="2025-01-01",
                    form_type="10-K",
                    description="Test Filing",
                    file_url="https://sec.gov/test",
                )
            ],
        ) as mock_edgar, patch(
            "integrations.regulatory_feed.search_fca_register",
            new_callable=AsyncMock,
            return_value=[],
        ):
            results = await search_regulatory_sources(
                "test", authority="SEC", jurisdiction="US"
            )
            mock_edgar.assert_called_once()
            assert len(results) >= 1
            assert results[0]["source"] == "SEC_EDGAR"

    async def test_routes_to_fca_for_uk_jurisdiction(self):
        with patch(
            "integrations.regulatory_feed.search_sec_edgar",
            new_callable=AsyncMock,
            return_value=[],
        ), patch(
            "integrations.regulatory_feed.search_fca_register",
            new_callable=AsyncMock,
            return_value=[
                FcaFirmResult(
                    firm_reference_number="123",
                    firm_name="TestBank",
                    status="Authorised",
                    effective_date="2020-01-01",
                    details_url="https://fca.org.uk/firm/123",
                )
            ],
        ) as mock_fca:
            results = await search_regulatory_sources(
                "test", authority="FCA", jurisdiction="UK"
            )
            mock_fca.assert_called_once()
            fca_results = [r for r in results if r["source"] == "FCA_REGISTER"]
            assert len(fca_results) >= 1

    async def test_no_authority_searches_all_sources(self):
        """When authority is None, both SEC and FCA are queried."""
        with patch(
            "integrations.regulatory_feed.search_sec_edgar",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_edgar, patch(
            "integrations.regulatory_feed.search_fca_register",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_fca:
            await search_regulatory_sources("test")
            mock_edgar.assert_called_once()
            mock_fca.assert_called_once()

    async def test_date_filters_passed_to_sec_edgar(self):
        with patch(
            "integrations.regulatory_feed.search_sec_edgar",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_edgar, patch(
            "integrations.regulatory_feed.search_fca_register",
            new_callable=AsyncMock,
            return_value=[],
        ):
            df = date(2025, 1, 1)
            dt = date(2025, 12, 31)
            await search_regulatory_sources("test", date_from=df, date_to=dt)
            call_kwargs = mock_edgar.call_args
            assert call_kwargs.kwargs["date_from"] == df
            assert call_kwargs.kwargs["date_to"] == dt

    async def test_unified_result_format(self):
        with patch(
            "integrations.regulatory_feed.search_sec_edgar",
            new_callable=AsyncMock,
            return_value=[
                EdgarSearchResult(
                    filing_id="f1",
                    entity_name="Corp",
                    file_number="001",
                    filing_date="2025-01-01",
                    form_type="10-K",
                    description="Filing",
                    file_url="https://sec.gov/test",
                    highlights=["<b>match</b>"],
                )
            ],
        ), patch(
            "integrations.regulatory_feed.search_fca_register",
            new_callable=AsyncMock,
            return_value=[],
        ):
            results = await search_regulatory_sources("test", authority="SEC")
            r = results[0]
            assert "source" in r
            assert "title" in r
            assert "authority" in r
            assert "jurisdiction" in r
            assert "filing_date" in r
            assert "url" in r
