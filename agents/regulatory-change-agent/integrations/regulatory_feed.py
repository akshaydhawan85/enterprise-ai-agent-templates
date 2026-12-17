"""Clients for external regulatory data feeds.

Supported sources:
- SEC EDGAR EFTS full-text search (efts.sec.gov)
- FCA register pattern (placeholder for real FCA API once approved)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# SEC EDGAR EFTS
# ---------------------------------------------------------------------------

SEC_EFTS_BASE = "https://efts.sec.gov/LATEST/search-index"


@dataclass(frozen=True)
class EdgarSearchResult:
    """A single hit returned by the EDGAR full-text search API."""
    filing_id: str
    entity_name: str
    file_number: str
    filing_date: str
    form_type: str
    description: str
    file_url: str
    highlights: list[str] = field(default_factory=list)


async def search_sec_edgar(
    query: str,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    form_types: list[str] | None = None,
    start: int = 0,
    limit: int = 20,
) -> list[EdgarSearchResult]:
    """Search the SEC EDGAR EFTS full-text search index.

    Endpoint documentation: https://efts.sec.gov/LATEST/search-index
    All requests must include a descriptive User-Agent header per SEC policy.
    """
    params: dict[str, Any] = {
        "q": query,
        "from": start,
        "size": limit,
    }
    if date_from:
        params["dateRange"] = "custom"
        params["startdt"] = date_from.isoformat()
    if date_to:
        if "dateRange" not in params:
            params["dateRange"] = "custom"
        params["enddt"] = date_to.isoformat()
    if form_types:
        params["forms"] = ",".join(form_types)

    headers = {"User-Agent": settings.SEC_EDGAR_USER_AGENT}

    results: list[EdgarSearchResult] = []
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(SEC_EFTS_BASE, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

            hits = data.get("hits", {}).get("hits", [])
            for hit in hits:
                source = hit.get("_source", {})
                highlight = hit.get("highlight", {})
                results.append(
                    EdgarSearchResult(
                        filing_id=hit.get("_id", ""),
                        entity_name=source.get("entity_name", ""),
                        file_number=source.get("file_num", ""),
                        filing_date=source.get("file_date", ""),
                        form_type=source.get("form_type", ""),
                        description=source.get("display_names", [""])[0] if source.get("display_names") else "",
                        file_url=f"https://www.sec.gov/Archives/edgar/data/{source.get('entity_id', '')}/{source.get('file_name', '')}",
                        highlights=highlight.get("content", []),
                    )
                )
    except httpx.HTTPStatusError as exc:
        logger.error("SEC EDGAR search failed: HTTP %s — %s", exc.response.status_code, exc.response.text[:500])
    except httpx.RequestError as exc:
        logger.error("SEC EDGAR search connection error: %s", exc)

    return results


# ---------------------------------------------------------------------------
# FCA Register (UK)
# ---------------------------------------------------------------------------

FCA_REGISTER_BASE = "https://register.fca.org.uk/services/V0.1"


@dataclass(frozen=True)
class FcaFirmResult:
    """A single firm record from the FCA register."""
    firm_reference_number: str
    firm_name: str
    status: str
    effective_date: str
    details_url: str


async def search_fca_register(
    firm_name: str | None = None,
    firm_ref: str | None = None,
    *,
    limit: int = 20,
) -> list[FcaFirmResult]:
    """Query the FCA register API for firm information.

    The FCA Financial Services Register provides data on authorised firms.
    Endpoint pattern: GET /services/V0.1/Firm/{FRN} or search.
    """
    results: list[FcaFirmResult] = []

    if not firm_name and not firm_ref:
        logger.warning("FCA register search called with no parameters")
        return results

    params: dict[str, Any] = {}
    endpoint = FCA_REGISTER_BASE

    if firm_ref:
        endpoint = f"{FCA_REGISTER_BASE}/Firm/{firm_ref}"
    else:
        endpoint = f"{FCA_REGISTER_BASE}/Firm"
        params["q"] = firm_name or ""
        params["limit"] = limit

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(endpoint, params=params if not firm_ref else None)
            response.raise_for_status()
            data = response.json()

            # Single-firm lookup
            if firm_ref:
                firm = data.get("Data", [{}])[0] if data.get("Data") else {}
                if firm:
                    results.append(
                        FcaFirmResult(
                            firm_reference_number=firm.get("FRN", ""),
                            firm_name=firm.get("Organisation Name", ""),
                            status=firm.get("Status", ""),
                            effective_date=firm.get("Status Effective Date", ""),
                            details_url=f"https://register.fca.org.uk/s/firm?id={firm.get('FRN', '')}",
                        )
                    )
            else:
                # Search results
                for firm in data.get("Data", []):
                    results.append(
                        FcaFirmResult(
                            firm_reference_number=firm.get("FRN", ""),
                            firm_name=firm.get("Organisation Name", ""),
                            status=firm.get("Status", ""),
                            effective_date=firm.get("Status Effective Date", ""),
                            details_url=f"https://register.fca.org.uk/s/firm?id={firm.get('FRN', '')}",
                        )
                    )
    except httpx.HTTPStatusError as exc:
        logger.error("FCA register request failed: HTTP %s — %s", exc.response.status_code, exc.response.text[:500])
    except httpx.RequestError as exc:
        logger.error("FCA register connection error: %s", exc)

    return results


# ---------------------------------------------------------------------------
# Unified search dispatcher
# ---------------------------------------------------------------------------

async def search_regulatory_sources(
    query: str,
    *,
    authority: str | None = None,
    jurisdiction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[dict[str, Any]]:
    """Dispatch to the appropriate regulatory data source based on authority/jurisdiction.

    Returns a normalised list of dicts suitable for agent tool responses.
    """
    unified: list[dict[str, Any]] = []

    # Route to SEC
    if authority in (None, "SEC") or jurisdiction in (None, "US"):
        edgar_hits = await search_sec_edgar(query, date_from=date_from, date_to=date_to)
        for hit in edgar_hits:
            unified.append(
                {
                    "source": "SEC_EDGAR",
                    "title": hit.description or hit.entity_name,
                    "authority": "SEC",
                    "jurisdiction": "US",
                    "filing_date": hit.filing_date,
                    "form_type": hit.form_type,
                    "url": hit.file_url,
                    "highlights": hit.highlights,
                }
            )

    # Route to FCA
    if authority in (None, "FCA") or jurisdiction in (None, "UK"):
        fca_hits = await search_fca_register(firm_name=query)
        for hit in fca_hits:
            unified.append(
                {
                    "source": "FCA_REGISTER",
                    "title": hit.firm_name,
                    "authority": "FCA",
                    "jurisdiction": "UK",
                    "filing_date": hit.effective_date,
                    "form_type": "FirmRegistration",
                    "url": hit.details_url,
                    "highlights": [],
                }
            )

    return unified
