"""Thomson Reuters ONESOURCE API integration for tax determination and compliance."""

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
# Data models
# ---------------------------------------------------------------------------
@dataclass
class TaxDeterminationRequest:
    """Request to determine applicable tax on a transaction."""

    transaction_id: str
    transaction_type: str  # "sale", "purchase", "service", "intercompany"
    ship_from_jurisdiction: str
    ship_to_jurisdiction: str
    bill_to_jurisdiction: str
    transaction_date: date
    gross_amount: Decimal
    currency: str = "USD"
    product_code: str | None = None
    customer_tax_id: str | None = None
    exemption_certificate: str | None = None
    line_items: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class TaxLineResult:
    """Tax determination result for a single line item."""

    line_number: int
    taxable_amount: Decimal
    exempt_amount: Decimal
    tax_amount: Decimal
    effective_rate: Decimal
    jurisdiction_code: str
    tax_type: str
    authority_name: str
    tax_rule_applied: str


@dataclass
class TaxDeterminationResponse:
    """Response from tax determination engine."""

    transaction_id: str
    total_tax: Decimal
    total_taxable: Decimal
    total_exempt: Decimal
    effective_rate: Decimal
    currency: str
    line_results: list[TaxLineResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    determined_at: datetime | None = None


@dataclass
class ComplianceSubmission:
    """Data package for compliance filing."""

    submission_id: str
    jurisdiction_code: str
    tax_type: str
    filing_period_start: date
    filing_period_end: date
    entity_name: str
    entity_tax_id: str
    total_revenue: Decimal
    total_deductions: Decimal
    taxable_income: Decimal
    tax_liability: Decimal
    credits_applied: Decimal
    net_tax_due: Decimal
    payments_made: Decimal
    balance_due: Decimal
    currency: str = "USD"
    line_items: list[dict[str, Any]] = field(default_factory=list)
    attachments: list[str] = field(default_factory=list)


@dataclass
class RateLookupResult:
    """Tax rate lookup result."""

    jurisdiction_code: str
    tax_type: str
    rate: Decimal
    effective_date: date
    expiration_date: date | None
    product_category: str | None
    exemptions: list[str] = field(default_factory=list)
    special_rates: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# ONESOURCE Client
# ---------------------------------------------------------------------------
class TaxEngineClient:
    """
    Integration with Thomson Reuters ONESOURCE Tax Determination and Compliance.

    API patterns based on ONESOURCE Determination REST API v2 and
    ONESOURCE Tax Provision / Income Tax data submission APIs.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.onesource_base_url
        self._api_key = settings.onesource_api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Api-Version": "2.0",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ------------------------------------------------------------------
    # Tax Determination
    # ------------------------------------------------------------------
    async def determine_tax(
        self, request: TaxDeterminationRequest
    ) -> TaxDeterminationResponse:
        """
        Submit a transaction for tax determination.

        ONESOURCE endpoint: POST /tax/determination/v2/transactions
        """
        client = await self._get_client()
        payload = {
            "transactionId": request.transaction_id,
            "transactionType": request.transaction_type,
            "shipFrom": {"jurisdiction": request.ship_from_jurisdiction},
            "shipTo": {"jurisdiction": request.ship_to_jurisdiction},
            "billTo": {"jurisdiction": request.bill_to_jurisdiction},
            "transactionDate": request.transaction_date.isoformat(),
            "grossAmount": str(request.gross_amount),
            "currency": request.currency,
            "productCode": request.product_code,
            "customerTaxId": request.customer_tax_id,
            "exemptionCertificate": request.exemption_certificate,
            "lineItems": request.line_items or [
                {
                    "lineNumber": 1,
                    "amount": str(request.gross_amount),
                    "productCode": request.product_code or "DEFAULT",
                }
            ],
        }

        try:
            response = await client.post("/tax/determination/v2/transactions", json=payload)
            response.raise_for_status()
            data = response.json()

            line_results = [
                TaxLineResult(
                    line_number=lr["lineNumber"],
                    taxable_amount=Decimal(str(lr["taxableAmount"])),
                    exempt_amount=Decimal(str(lr.get("exemptAmount", 0))),
                    tax_amount=Decimal(str(lr["taxAmount"])),
                    effective_rate=Decimal(str(lr["effectiveRate"])),
                    jurisdiction_code=lr["jurisdictionCode"],
                    tax_type=lr["taxType"],
                    authority_name=lr["authorityName"],
                    tax_rule_applied=lr.get("taxRuleApplied", ""),
                )
                for lr in data.get("lineResults", [])
            ]

            return TaxDeterminationResponse(
                transaction_id=data["transactionId"],
                total_tax=Decimal(str(data["totalTax"])),
                total_taxable=Decimal(str(data["totalTaxable"])),
                total_exempt=Decimal(str(data.get("totalExempt", 0))),
                effective_rate=Decimal(str(data["effectiveRate"])),
                currency=data["currency"],
                line_results=line_results,
                warnings=data.get("warnings", []),
                determined_at=datetime.utcnow(),
            )
        except httpx.HTTPError as exc:
            logger.error("Tax determination failed: %s", exc)
            raise TaxEngineError(f"Tax determination failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Rate Lookup
    # ------------------------------------------------------------------
    async def lookup_rate(
        self,
        jurisdiction_code: str,
        tax_type: str,
        effective_date: date | None = None,
        product_code: str | None = None,
    ) -> RateLookupResult:
        """
        Look up the applicable tax rate for a jurisdiction and tax type.

        ONESOURCE endpoint: GET /tax/rates/v2/lookup
        """
        client = await self._get_client()
        params: dict[str, str] = {
            "jurisdictionCode": jurisdiction_code,
            "taxType": tax_type,
        }
        if effective_date:
            params["effectiveDate"] = effective_date.isoformat()
        if product_code:
            params["productCode"] = product_code

        try:
            response = await client.get("/tax/rates/v2/lookup", params=params)
            response.raise_for_status()
            data = response.json()

            return RateLookupResult(
                jurisdiction_code=data["jurisdictionCode"],
                tax_type=data["taxType"],
                rate=Decimal(str(data["rate"])),
                effective_date=date.fromisoformat(data["effectiveDate"]),
                expiration_date=(
                    date.fromisoformat(data["expirationDate"])
                    if data.get("expirationDate")
                    else None
                ),
                product_category=data.get("productCategory"),
                exemptions=data.get("exemptions", []),
                special_rates=data.get("specialRates", []),
            )
        except httpx.HTTPError as exc:
            logger.error("Rate lookup failed: %s", exc)
            raise TaxEngineError(f"Rate lookup failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Compliance Data Submission
    # ------------------------------------------------------------------
    async def submit_compliance_data(
        self, submission: ComplianceSubmission
    ) -> dict[str, Any]:
        """
        Submit compliance data for filing.

        ONESOURCE endpoint: POST /compliance/v2/submissions
        """
        client = await self._get_client()
        payload = {
            "submissionId": submission.submission_id,
            "jurisdictionCode": submission.jurisdiction_code,
            "taxType": submission.tax_type,
            "filingPeriod": {
                "start": submission.filing_period_start.isoformat(),
                "end": submission.filing_period_end.isoformat(),
            },
            "entity": {
                "name": submission.entity_name,
                "taxId": submission.entity_tax_id,
            },
            "financials": {
                "totalRevenue": str(submission.total_revenue),
                "totalDeductions": str(submission.total_deductions),
                "taxableIncome": str(submission.taxable_income),
                "taxLiability": str(submission.tax_liability),
                "creditsApplied": str(submission.credits_applied),
                "netTaxDue": str(submission.net_tax_due),
                "paymentsMade": str(submission.payments_made),
                "balanceDue": str(submission.balance_due),
            },
            "currency": submission.currency,
            "lineItems": submission.line_items,
            "attachments": submission.attachments,
        }

        try:
            response = await client.post("/compliance/v2/submissions", json=payload)
            response.raise_for_status()
            data = response.json()

            return {
                "submission_id": data.get("submissionId", submission.submission_id),
                "status": data.get("status", "submitted"),
                "confirmation_number": data.get("confirmationNumber"),
                "submitted_at": datetime.utcnow().isoformat(),
                "validation_errors": data.get("validationErrors", []),
                "warnings": data.get("warnings", []),
            }
        except httpx.HTTPError as exc:
            logger.error("Compliance submission failed: %s", exc)
            raise TaxEngineError(f"Compliance submission failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Compliance Status
    # ------------------------------------------------------------------
    async def get_submission_status(self, submission_id: str) -> dict[str, Any]:
        """Check the status of a previously submitted compliance package."""
        client = await self._get_client()
        try:
            response = await client.get(f"/compliance/v2/submissions/{submission_id}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            logger.error("Status check failed: %s", exc)
            raise TaxEngineError(f"Status check failed: {exc}") from exc


class TaxEngineError(Exception):
    """Raised when tax engine API calls fail."""
