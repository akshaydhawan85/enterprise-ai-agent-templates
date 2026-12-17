"""SAP/Oracle ERP integration client for extracting financial data."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import httpx

from config import get_settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data models for ERP extracts
# ---------------------------------------------------------------------------
@dataclass
class TrialBalanceEntry:
    account_code: str
    account_name: str
    debit: Decimal
    credit: Decimal
    net_balance: Decimal
    currency: str
    company_code: str
    cost_center: str | None = None


@dataclass
class TrialBalance:
    company_code: str
    period_start: date
    period_end: date
    currency: str
    entries: list[TrialBalanceEntry] = field(default_factory=list)
    total_debits: Decimal = Decimal("0")
    total_credits: Decimal = Decimal("0")
    extracted_at: datetime | None = None


@dataclass
class IntercompanyTransaction:
    transaction_id: str
    source_company: str
    target_company: str
    transaction_type: str  # "goods", "services", "royalty", "interest", "management_fee"
    amount: Decimal
    currency: str
    posting_date: date
    description: str
    invoice_ref: str | None = None
    arm_length_tested: bool = False


@dataclass
class FixedAsset:
    asset_id: str
    description: str
    asset_class: str
    acquisition_date: date
    acquisition_cost: Decimal
    accumulated_depreciation: Decimal
    net_book_value: Decimal
    depreciation_method: str
    useful_life_years: int
    currency: str
    company_code: str
    cost_center: str | None = None


@dataclass
class AgingBucket:
    bucket_label: str  # "Current", "1-30", "31-60", "61-90", "90+"
    amount: Decimal
    count: int


@dataclass
class AgingReport:
    report_type: str  # "ap" or "ar"
    company_code: str
    as_of_date: date
    currency: str
    buckets: list[AgingBucket] = field(default_factory=list)
    total_outstanding: Decimal = Decimal("0")
    extracted_at: datetime | None = None


# ---------------------------------------------------------------------------
# ERP Client
# ---------------------------------------------------------------------------
class ERPClient:
    """
    Client for SAP S/4HANA or Oracle ERP Cloud API integration.

    Implements the extraction patterns for tax-relevant financial data.
    In production, this would connect to:
    - SAP: OData V4 API (api.sap.com) or RFC/BAPI via PyRFC
    - Oracle: REST API (cloud.oracle.com/erp)
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.erp_base_url
        self._api_key = settings.erp_api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                timeout=60.0,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ------------------------------------------------------------------
    # Trial Balance
    # ------------------------------------------------------------------
    async def extract_trial_balance(
        self,
        company_code: str,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> TrialBalance:
        """
        Extract trial balance from ERP.

        SAP endpoint pattern: /sap/opu/odata4/sap/api_glactlineitem/srvd_a2x/sap/a_glactlineitem/0001/
        Oracle endpoint: /fscmRestApi/resources/latest/generalLedgerBalances
        """
        client = await self._get_client()
        try:
            response = await client.get(
                "/financial/trial-balance",
                params={
                    "companyCode": company_code,
                    "periodStart": period_start.isoformat(),
                    "periodEnd": period_end.isoformat(),
                    "currency": currency,
                },
            )
            response.raise_for_status()
            data = response.json()

            entries = [
                TrialBalanceEntry(
                    account_code=e["accountCode"],
                    account_name=e["accountName"],
                    debit=Decimal(str(e["debit"])),
                    credit=Decimal(str(e["credit"])),
                    net_balance=Decimal(str(e["netBalance"])),
                    currency=currency,
                    company_code=company_code,
                    cost_center=e.get("costCenter"),
                )
                for e in data.get("entries", [])
            ]

            return TrialBalance(
                company_code=company_code,
                period_start=period_start,
                period_end=period_end,
                currency=currency,
                entries=entries,
                total_debits=sum(e.debit for e in entries),
                total_credits=sum(e.credit for e in entries),
                extracted_at=datetime.utcnow(),
            )
        except httpx.HTTPError as exc:
            logger.error("Trial balance extraction failed: %s", exc)
            raise ERPExtractionError(f"Trial balance extraction failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Intercompany Transactions
    # ------------------------------------------------------------------
    async def extract_intercompany_transactions(
        self,
        company_code: str,
        period_start: date,
        period_end: date,
    ) -> list[IntercompanyTransaction]:
        """
        Extract intercompany transactions for transfer pricing analysis.

        SAP: /sap/opu/odata4/sap/api_journalentry/... with trading partner filter
        Oracle: /fscmRestApi/resources/latest/intercompanyTransactions
        """
        client = await self._get_client()
        try:
            response = await client.get(
                "/financial/intercompany-transactions",
                params={
                    "companyCode": company_code,
                    "periodStart": period_start.isoformat(),
                    "periodEnd": period_end.isoformat(),
                },
            )
            response.raise_for_status()
            data = response.json()

            return [
                IntercompanyTransaction(
                    transaction_id=t["transactionId"],
                    source_company=t["sourceCompany"],
                    target_company=t["targetCompany"],
                    transaction_type=t["transactionType"],
                    amount=Decimal(str(t["amount"])),
                    currency=t["currency"],
                    posting_date=date.fromisoformat(t["postingDate"]),
                    description=t["description"],
                    invoice_ref=t.get("invoiceRef"),
                    arm_length_tested=t.get("armLengthTested", False),
                )
                for t in data.get("transactions", [])
            ]
        except httpx.HTTPError as exc:
            logger.error("Intercompany extraction failed: %s", exc)
            raise ERPExtractionError(f"Intercompany extraction failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Fixed Asset Register
    # ------------------------------------------------------------------
    async def extract_fixed_assets(
        self,
        company_code: str,
        as_of_date: date | None = None,
    ) -> list[FixedAsset]:
        """
        Extract fixed asset register.

        SAP: /sap/opu/odata4/sap/api_fixedasset/
        Oracle: /fscmRestApi/resources/latest/fixedAssets
        """
        client = await self._get_client()
        params: dict[str, str] = {"companyCode": company_code}
        if as_of_date:
            params["asOfDate"] = as_of_date.isoformat()

        try:
            response = await client.get("/financial/fixed-assets", params=params)
            response.raise_for_status()
            data = response.json()

            return [
                FixedAsset(
                    asset_id=a["assetId"],
                    description=a["description"],
                    asset_class=a["assetClass"],
                    acquisition_date=date.fromisoformat(a["acquisitionDate"]),
                    acquisition_cost=Decimal(str(a["acquisitionCost"])),
                    accumulated_depreciation=Decimal(str(a["accumulatedDepreciation"])),
                    net_book_value=Decimal(str(a["netBookValue"])),
                    depreciation_method=a["depreciationMethod"],
                    useful_life_years=a["usefulLifeYears"],
                    currency=a["currency"],
                    company_code=company_code,
                    cost_center=a.get("costCenter"),
                )
                for a in data.get("assets", [])
            ]
        except httpx.HTTPError as exc:
            logger.error("Fixed asset extraction failed: %s", exc)
            raise ERPExtractionError(f"Fixed asset extraction failed: {exc}") from exc

    # ------------------------------------------------------------------
    # AP/AR Aging
    # ------------------------------------------------------------------
    async def extract_aging_report(
        self,
        company_code: str,
        report_type: str,  # "ap" or "ar"
        as_of_date: date | None = None,
    ) -> AgingReport:
        """
        Extract AP or AR aging report.

        SAP: /sap/opu/odata4/sap/api_supplier_aging / api_customer_aging
        Oracle: /fscmRestApi/resources/latest/payablesAging or receivablesAging
        """
        client = await self._get_client()
        endpoint = f"/financial/{report_type}-aging"
        params: dict[str, str] = {"companyCode": company_code}
        if as_of_date:
            params["asOfDate"] = as_of_date.isoformat()

        try:
            response = await client.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            buckets = [
                AgingBucket(
                    bucket_label=b["label"],
                    amount=Decimal(str(b["amount"])),
                    count=b["count"],
                )
                for b in data.get("buckets", [])
            ]

            return AgingReport(
                report_type=report_type,
                company_code=company_code,
                as_of_date=as_of_date or date.today(),
                currency=data.get("currency", "USD"),
                buckets=buckets,
                total_outstanding=sum(b.amount for b in buckets),
                extracted_at=datetime.utcnow(),
            )
        except httpx.HTTPError as exc:
            logger.error("Aging report extraction failed: %s", exc)
            raise ERPExtractionError(f"Aging report extraction failed: {exc}") from exc


class ERPExtractionError(Exception):
    """Raised when ERP data extraction fails."""
