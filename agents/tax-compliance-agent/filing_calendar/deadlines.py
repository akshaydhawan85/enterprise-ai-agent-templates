"""Filing deadline tracker with real deadlines and alert thresholds."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Alert thresholds (days before due date)
# ---------------------------------------------------------------------------
ALERT_THRESHOLDS = [
    (30, "warning"),     # 30 days out
    (14, "attention"),   # 14 days out
    (7,  "urgent"),      # 7 days out
    (1,  "critical"),    # 1 day out
    (0,  "overdue"),     # past due
]

# ---------------------------------------------------------------------------
# Statutory filing deadlines (calendar-year taxpayer basis)
# ---------------------------------------------------------------------------
FILING_DEADLINES: dict[str, list[dict[str, Any]]] = {
    "US-FED": [
        {
            "tax_type": "corporate_income",
            "form": "Form 1120",
            "description": "US Federal Corporate Income Tax Return",
            "month": 4, "day": 15,
            "extension_months": 6,
            "extension_form": "Form 7004",
            "notes": "Calendar-year C corps. Fiscal year: 15th day of 4th month after year end.",
        },
        {
            "tax_type": "corporate_income",
            "form": "Form 1065",
            "description": "US Federal Partnership Return of Income",
            "month": 3, "day": 15,
            "extension_months": 6,
            "extension_form": "Form 7004",
            "notes": "Calendar-year partnerships.",
        },
        {
            "tax_type": "corporate_income",
            "form": "Form 1120-S",
            "description": "US Federal S Corporation Return",
            "month": 3, "day": 15,
            "extension_months": 6,
            "extension_form": "Form 7004",
            "notes": "Calendar-year S corps.",
        },
        {
            "tax_type": "corporate_income",
            "form": "Estimated Tax (Q1)",
            "description": "Quarterly estimated tax payment",
            "month": 4, "day": 15,
            "extension_months": 0,
            "notes": "No extension for estimated payments. IRC Sec. 6655.",
        },
        {
            "tax_type": "corporate_income",
            "form": "Estimated Tax (Q2)",
            "description": "Quarterly estimated tax payment",
            "month": 6, "day": 15,
            "extension_months": 0,
        },
        {
            "tax_type": "corporate_income",
            "form": "Estimated Tax (Q3)",
            "description": "Quarterly estimated tax payment",
            "month": 9, "day": 15,
            "extension_months": 0,
        },
        {
            "tax_type": "corporate_income",
            "form": "Estimated Tax (Q4)",
            "description": "Quarterly estimated tax payment",
            "month": 12, "day": 15,
            "extension_months": 0,
        },
    ],
    "US-CA": [
        {
            "tax_type": "corporate_income",
            "form": "Form 100",
            "description": "California Corporation Franchise or Income Tax Return",
            "month": 4, "day": 15,
            "extension_months": 7,
            "notes": "Auto extension to Nov 15 with full payment by original due date.",
        },
    ],
    "US-NY": [
        {
            "tax_type": "corporate_income",
            "form": "CT-3/CT-4",
            "description": "New York General Business Corporation Franchise Tax Return",
            "month": 3, "day": 15,
            "extension_months": 6,
        },
    ],
    "US-TX": [
        {
            "tax_type": "corporate_income",
            "form": "TX Franchise Tax Report",
            "description": "Texas Franchise Tax Report",
            "month": 5, "day": 15,
            "extension_months": 6,
            "notes": "Automatic extension to Nov 15 with payment by May 15.",
        },
    ],
    "US-DE": [
        {
            "tax_type": "corporate_income",
            "form": "Form 1100",
            "description": "Delaware Corporation Income Tax Return",
            "month": 4, "day": 15,
            "extension_months": 6,
        },
        {
            "tax_type": "corporate_income",
            "form": "Annual Report",
            "description": "Delaware Annual Report and Franchise Tax",
            "month": 3, "day": 1,
            "extension_months": 0,
            "notes": "Annual report due Mar 1. $200 penalty for late filing.",
        },
    ],
    "US-IL": [
        {
            "tax_type": "corporate_income",
            "form": "IL-1120",
            "description": "Illinois Corporation Income and Replacement Tax Return",
            "month": 4, "day": 15,
            "extension_months": 7,
        },
    ],
    "UK": [
        {
            "tax_type": "corporate_income",
            "form": "CT600",
            "description": "UK Corporation Tax Return",
            "relative_months_after_period_end": 12,
            "payment_months_after_period_end": 9,
            "payment_days_extra": 1,
            "notes": (
                "Due 12 months after accounting period end. "
                "Payment due 9 months and 1 day after period end. "
                "Large companies (profits > GBP 1.5M): quarterly instalment payments."
            ),
        },
        {
            "tax_type": "vat_gst",
            "form": "VAT Return",
            "description": "UK VAT Return (quarterly)",
            "quarterly": True,
            "due_day_of_following_month": 7,
            "notes": "Due 1 month and 7 days after end of VAT quarter. MTD applies.",
        },
    ],
    "DE": [
        {
            "tax_type": "corporate_income",
            "form": "KSt 1",
            "description": "German Corporate Tax Return (Korperschaftsteuererklarung)",
            "month": 7, "day": 31,
            "extension_months": 7,
            "notes": (
                "Due July 31 of following year. With tax advisor, extended to "
                "last day of February of the second following year (e.g., Feb 28, 2028 "
                "for FY 2026). Advance payments due March 10, June 10, Sep 10, Dec 10."
            ),
        },
        {
            "tax_type": "corporate_income",
            "form": "GewSt 1 A",
            "description": "German Trade Tax Return (Gewerbesteuererklarung)",
            "month": 7, "day": 31,
            "extension_months": 7,
            "notes": "Same deadlines as corporate tax return.",
        },
        {
            "tax_type": "vat_gst",
            "form": "USt-Voranmeldung",
            "description": "German VAT Advance Return (monthly/quarterly)",
            "monthly": True,
            "due_day_of_following_month": 10,
            "notes": "Monthly if prior year VAT > EUR 7,500. Quarterly if EUR 1,000-7,500.",
        },
    ],
    "SG": [
        {
            "tax_type": "corporate_income",
            "form": "Form C / C-S",
            "description": "Singapore Corporate Income Tax Return",
            "month": 11, "day": 30,
            "e_filing_month": 12, "e_filing_day": 15,
            "notes": (
                "Paper filing: Nov 30. E-filing: Dec 15. "
                "Estimated Chargeable Income (ECI) due within 3 months of FY end."
            ),
        },
        {
            "tax_type": "vat_gst",
            "form": "GST F5",
            "description": "Singapore GST Return (quarterly)",
            "quarterly": True,
            "due_day_of_following_month": 30,
            "notes": "Due within 1 month after end of prescribed accounting period.",
        },
    ],
}


class DeadlineTracker:
    """
    Filing deadline tracker with alert thresholds and extension support.

    Uses statutory deadline data and computes upcoming deadlines relative
    to the current date.
    """

    def get_upcoming(
        self,
        jurisdiction_code: str | None = None,
        days_ahead: int = 90,
        tax_year: int | None = None,
    ) -> dict[str, Any]:
        """
        Get upcoming filing deadlines.

        Args:
            jurisdiction_code: Filter by jurisdiction (optional).
            days_ahead: Number of days to look ahead (default 90).
            tax_year: Tax year (default: current year - 1 for returns).
        """
        today = date.today()
        cutoff = today + timedelta(days=days_ahead)

        if tax_year is None:
            tax_year = today.year - 1  # Returns are usually for prior year

        jurisdictions = (
            {jurisdiction_code: FILING_DEADLINES.get(jurisdiction_code, [])}
            if jurisdiction_code
            else FILING_DEADLINES
        )

        upcoming: list[dict[str, Any]] = []

        for jur_code, deadlines in jurisdictions.items():
            for dl in deadlines:
                computed = self._compute_deadline_date(dl, tax_year)
                if computed is None:
                    continue

                due_date = computed["due_date"]
                extended_date = computed.get("extended_due_date")

                # Check if within the look-ahead window
                effective_date = extended_date if extended_date else due_date
                if effective_date < today - timedelta(days=30):
                    continue  # Skip old deadlines (more than 30 days past)
                if due_date > cutoff and (extended_date is None or extended_date > cutoff):
                    continue

                days_until = (due_date - today).days
                alert = self._get_alert_level(days_until)

                upcoming.append({
                    "jurisdiction_code": jur_code,
                    "tax_type": dl["tax_type"],
                    "form": dl.get("form", ""),
                    "description": dl.get("description", ""),
                    "tax_year": tax_year,
                    "original_due_date": due_date.isoformat(),
                    "extended_due_date": extended_date.isoformat() if extended_date else None,
                    "extension_months": dl.get("extension_months", 0),
                    "extension_form": dl.get("extension_form", ""),
                    "days_until_due": days_until,
                    "alert_level": alert,
                    "notes": dl.get("notes", ""),
                })

        # Sort by due date
        upcoming.sort(key=lambda x: x["original_due_date"])

        return {
            "as_of": today.isoformat(),
            "days_ahead": days_ahead,
            "tax_year": tax_year,
            "jurisdiction_filter": jurisdiction_code,
            "total_deadlines": len(upcoming),
            "deadlines": upcoming,
        }

    def get_extension_info(
        self, jurisdiction_code: str, form: str, tax_year: int
    ) -> dict[str, Any]:
        """Get extension filing information for a specific return."""
        deadlines = FILING_DEADLINES.get(jurisdiction_code, [])
        for dl in deadlines:
            if dl.get("form") == form:
                computed = self._compute_deadline_date(dl, tax_year)
                if computed is None:
                    continue
                return {
                    "jurisdiction_code": jurisdiction_code,
                    "form": form,
                    "tax_year": tax_year,
                    "original_due_date": computed["due_date"].isoformat(),
                    "extended_due_date": computed.get("extended_due_date", computed["due_date"]).isoformat(),
                    "extension_months": dl.get("extension_months", 0),
                    "extension_form": dl.get("extension_form", "N/A"),
                    "extension_notes": dl.get("notes", ""),
                    "can_extend": dl.get("extension_months", 0) > 0,
                }
        return {"error": f"No deadline found for {jurisdiction_code}/{form}"}

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_deadline_date(
        dl: dict[str, Any], tax_year: int
    ) -> dict[str, Any] | None:
        """Compute actual deadline dates from statutory rules."""
        filing_year = tax_year + 1  # Returns filed in the year after the tax year

        if "month" in dl and "day" in dl:
            try:
                due_date = date(filing_year, dl["month"], dl["day"])
            except ValueError:
                # Handle Feb 28/29 edge cases
                due_date = date(filing_year, dl["month"], min(dl["day"], 28))

            result: dict[str, Any] = {"due_date": due_date}
            ext_months = dl.get("extension_months", 0)
            if ext_months > 0:
                ext_month = due_date.month + ext_months
                ext_year = due_date.year + (ext_month - 1) // 12
                ext_month = ((ext_month - 1) % 12) + 1
                ext_day = min(due_date.day, 28)  # safe day
                result["extended_due_date"] = date(ext_year, ext_month, ext_day)
            return result

        if "relative_months_after_period_end" in dl:
            # UK-style: relative to period end (assume Dec 31 year-end)
            period_end = date(tax_year, 12, 31)
            months = dl["relative_months_after_period_end"]
            due_month = period_end.month + months
            due_year = period_end.year + (due_month - 1) // 12
            due_month = ((due_month - 1) % 12) + 1
            due_date = date(due_year, due_month, min(period_end.day, 28))
            result = {"due_date": due_date}

            if "payment_months_after_period_end" in dl:
                pay_months = dl["payment_months_after_period_end"]
                pay_days = dl.get("payment_days_extra", 0)
                pay_month = period_end.month + pay_months
                pay_year = period_end.year + (pay_month - 1) // 12
                pay_month = ((pay_month - 1) % 12) + 1
                payment_date = date(pay_year, pay_month, 1) + timedelta(days=pay_days)
                result["payment_due_date"] = payment_date.isoformat()

            return result

        # Quarterly/monthly returns — generate next occurrence
        if dl.get("quarterly") or dl.get("monthly"):
            today = date.today()
            due_day = dl.get("due_day_of_following_month", 15)
            # Find the next quarter/month end and add the due day offset
            if dl.get("quarterly"):
                quarter_ends = [
                    date(today.year, 3, 31), date(today.year, 6, 30),
                    date(today.year, 9, 30), date(today.year, 12, 31),
                ]
                for qe in quarter_ends:
                    due = date(qe.year if qe.month < 12 else qe.year + 1,
                              (qe.month % 12) + 1, min(due_day, 28))
                    if due >= today:
                        return {"due_date": due}
            return None

        return None

    @staticmethod
    def _get_alert_level(days_until: int) -> str:
        """Determine alert level based on days until due date."""
        # Tightest threshold first; in list order every deadline within 30 days was "warning"
        for threshold, level in sorted(ALERT_THRESHOLDS):
            if days_until <= threshold:
                return level
        return "normal"
