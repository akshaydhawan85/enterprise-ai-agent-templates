"""Filing management: XBRL generation, submission tracking, amendments.

Handles the lifecycle of regulatory filings from draft through
acceptance, including XBRL instance document generation, taxonomy
mapping, and amendment processing.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from xml.etree.ElementTree import Element, SubElement, tostring

# Filing status transitions
VALID_TRANSITIONS: dict[str, list[str]] = {
    "draft": ["under_review"],
    "under_review": ["approved", "draft"],
    "approved": ["filed", "draft"],
    "filed": ["accepted", "rejected"],
    "accepted": ["amended"],
    "rejected": ["draft"],
    "amended": ["under_review"],
}

# XBRL taxonomy namespaces
TAXONOMY_NAMESPACES = {
    "us-gaap": "http://fasb.org/us-gaap/2024",
    "dei": "http://xbrl.sec.gov/dei/2024",
    "srt": "http://fasb.org/srt/2024",
    "ffiec": "http://www.ffiec.gov/xbrl/taxonomy/2024",
    "country": "http://xbrl.sec.gov/country/2024",
}

# FFIEC Call Report concept mappings
CALL_REPORT_CONCEPTS = {
    "total_assets": "ffiec:TotalAssets",
    "total_liabilities": "ffiec:TotalLiabilities",
    "total_equity": "ffiec:TotalEquityCapital",
    "cash_and_due": "ffiec:CashAndDueFromDepositoryInstitutions",
    "securities": "ffiec:TotalSecurities",
    "loans_and_leases": "ffiec:TotalLoansAndLeasesNet",
    "total_deposits": "ffiec:TotalDeposits",
    "net_income": "ffiec:NetIncome",
    "interest_income": "ffiec:TotalInterestIncome",
    "interest_expense": "ffiec:TotalInterestExpense",
    "cet1_capital": "ffiec:CommonEquityTier1Capital",
    "tier1_capital": "ffiec:Tier1Capital",
    "total_regulatory_capital": "ffiec:TotalRegulatoryCapital",
    "total_rwa": "ffiec:TotalRiskWeightedAssets",
}


class FilingManager:
    """Manage the lifecycle of regulatory filings."""

    def __init__(self) -> None:
        self._filings: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Status management
    # ------------------------------------------------------------------

    def validate_transition(self, current_status: str, new_status: str) -> bool:
        """Check if a status transition is valid."""
        allowed = VALID_TRANSITIONS.get(current_status, [])
        return new_status in allowed

    def transition_status(
        self,
        filing_id: str,
        new_status: str,
        reason: Optional[str] = None,
    ) -> dict[str, Any]:
        """Transition a filing to a new status.

        Returns updated filing metadata.

        Raises:
            ValueError: If the transition is not valid.
        """
        filing = self._filings.get(filing_id)
        if filing is None:
            raise ValueError(f"Filing {filing_id} not found")

        current = filing["status"]
        if not self.validate_transition(current, new_status):
            raise ValueError(
                f"Cannot transition from '{current}' to '{new_status}'. "
                f"Valid transitions: {VALID_TRANSITIONS.get(current, [])}"
            )

        filing["status"] = new_status
        filing["updated_at"] = datetime.now(timezone.utc).isoformat()

        if new_status == "filed":
            filing["submitted_at"] = datetime.now(timezone.utc).isoformat()
            filing["submission_id"] = self._generate_submission_id(filing)
        elif new_status == "accepted":
            filing["accepted_at"] = datetime.now(timezone.utc).isoformat()
        elif new_status == "rejected":
            filing["rejected_reason"] = reason or "Unspecified rejection reason"
        elif new_status == "amended":
            # The superseded filing keeps its own number; create_amendment numbers the new one
            filing["amendment_reason"] = reason

        filing["status_history"] = filing.get("status_history", [])
        filing["status_history"].append({
            "from": current,
            "to": new_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
        })

        return filing

    def create_filing(
        self,
        report_id: str,
        institution_id: str,
        filing_type: str,
        report_data: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create a new filing record in draft status."""
        filing_id = str(uuid.uuid4())
        filing = {
            "id": filing_id,
            "report_id": report_id,
            "institution_id": institution_id,
            "filing_type": filing_type,
            "status": "draft",
            "xbrl_instance": None,
            "submission_id": None,
            "amendment_number": 0,
            "report_data": report_data,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "status_history": [{"from": None, "to": "draft",
                                 "timestamp": datetime.now(timezone.utc).isoformat()}],
        }
        self._filings[filing_id] = filing
        return filing

    def get_filing(self, filing_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a filing by ID."""
        return self._filings.get(filing_id)

    # ------------------------------------------------------------------
    # XBRL generation
    # ------------------------------------------------------------------

    def generate_xbrl_instance(
        self,
        entity_id: str,
        period_end: str,
        report_data: dict[str, Any],
        taxonomy: str = "ffiec",
    ) -> str:
        """Generate an XBRL instance document from report data.

        Args:
            entity_id: RSSD ID or LEI of the reporting entity.
            period_end: Reporting period end date (YYYY-MM-DD).
            report_data: Flat dict of field→value mappings.
            taxonomy: Taxonomy to use (ffiec, us-gaap).

        Returns:
            XML string of the XBRL instance.
        """
        root = Element("xbrl")
        root.set("xmlns", "http://www.xbrl.org/2003/instance")
        root.set("xmlns:link", "http://www.xbrl.org/2003/linkbase")
        root.set("xmlns:xlink", "http://www.w3.org/1999/xlink")

        for prefix, uri in TAXONOMY_NAMESPACES.items():
            root.set(f"xmlns:{prefix}", uri)

        # Schema reference
        schema_ref = SubElement(root, "link:schemaRef")
        schema_ref.set("xlink:type", "simple")
        schema_ref.set("xlink:href", f"{TAXONOMY_NAMESPACES.get(taxonomy, TAXONOMY_NAMESPACES['ffiec'])}/entry.xsd")

        # Context
        context = SubElement(root, "context")
        context.set("id", "current_period")

        entity_elem = SubElement(context, "entity")
        identifier = SubElement(entity_elem, "identifier")
        identifier.set("scheme", "http://www.ffiec.gov/rssd")
        identifier.text = entity_id

        period = SubElement(context, "period")
        instant = SubElement(period, "instant")
        instant.text = period_end

        # Unit for monetary values
        unit = SubElement(root, "unit")
        unit.set("id", "USD")
        measure = SubElement(unit, "measure")
        measure.text = "iso4217:USD"

        # Unit for ratios
        unit_pure = SubElement(root, "unit")
        unit_pure.set("id", "pure")
        measure_pure = SubElement(unit_pure, "measure")
        measure_pure.text = "xbrli:pure"

        # Facts
        concept_map = CALL_REPORT_CONCEPTS if taxonomy == "ffiec" else {}
        for field_name, value in report_data.items():
            concept = concept_map.get(field_name, f"{taxonomy}:{field_name}")
            fact = SubElement(root, concept)
            fact.set("contextRef", "current_period")
            if isinstance(value, float) and ("ratio" in field_name or "pct" in field_name):
                fact.set("unitRef", "pure")
                fact.set("decimals", "6")
            else:
                fact.set("unitRef", "USD")
                fact.set("decimals", "0")
            fact.text = str(round(value, 6) if isinstance(value, float) else value)

        xml_str = tostring(root, encoding="unicode", xml_declaration=True)
        return xml_str

    def attach_xbrl(self, filing_id: str, xbrl_xml: str) -> dict[str, Any]:
        """Attach an XBRL instance to a filing."""
        filing = self._filings.get(filing_id)
        if filing is None:
            raise ValueError(f"Filing {filing_id} not found")
        filing["xbrl_instance"] = xbrl_xml
        filing["xbrl_hash"] = hashlib.sha256(xbrl_xml.encode()).hexdigest()
        filing["updated_at"] = datetime.now(timezone.utc).isoformat()
        return filing

    # ------------------------------------------------------------------
    # Submission
    # ------------------------------------------------------------------

    def submit_filing(self, filing_id: str) -> dict[str, Any]:
        """Submit a filing (transition from approved to filed).

        In production this would call the FFIEC CDR or Federal Reserve API.
        """
        filing = self._filings.get(filing_id)
        if filing is None:
            raise ValueError(f"Filing {filing_id} not found")
        if filing["status"] != "approved":
            raise ValueError("Only approved filings can be submitted")
        if not filing.get("xbrl_instance"):
            raise ValueError("XBRL instance must be attached before submission")

        return self.transition_status(filing_id, "filed")

    def acknowledge_receipt(
        self, filing_id: str, accepted: bool, reason: Optional[str] = None,
    ) -> dict[str, Any]:
        """Process a filing receipt/acknowledgment from the regulator."""
        if accepted:
            return self.transition_status(filing_id, "accepted")
        else:
            return self.transition_status(filing_id, "rejected", reason=reason)

    # ------------------------------------------------------------------
    # Amendments
    # ------------------------------------------------------------------

    def create_amendment(
        self,
        filing_id: str,
        reason: str,
        updated_data: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Create an amendment for an accepted filing.

        Returns a new filing dict in draft status with incremented amendment number.
        """
        original = self._filings.get(filing_id)
        if original is None:
            raise ValueError(f"Filing {filing_id} not found")
        if original["status"] != "accepted":
            raise ValueError("Only accepted filings can be amended")

        # Mark original as amended
        self.transition_status(filing_id, "amended", reason=reason)

        # Create new amendment filing
        amendment = self.create_filing(
            report_id=original["report_id"],
            institution_id=original["institution_id"],
            filing_type=original["filing_type"],
            report_data=updated_data or original.get("report_data"),
        )
        amendment["amendment_number"] = original.get("amendment_number", 0) + 1
        amendment["amendment_reason"] = reason
        amendment["original_filing_id"] = filing_id
        amendment["original_submission_id"] = original.get("submission_id")
        self._filings[amendment["id"]] = amendment

        return amendment

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def list_filings(
        self,
        institution_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """List filings with optional filters."""
        results = list(self._filings.values())
        if institution_id:
            results = [f for f in results if f["institution_id"] == institution_id]
        if status:
            results = [f for f in results if f["status"] == status]
        return sorted(results, key=lambda f: f["created_at"], reverse=True)

    def get_filing_status_summary(self, institution_id: str) -> dict[str, int]:
        """Get count of filings by status for an institution."""
        counts: dict[str, int] = {}
        for filing in self._filings.values():
            if filing["institution_id"] == institution_id:
                st = filing["status"]
                counts[st] = counts.get(st, 0) + 1
        return counts

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _generate_submission_id(self, filing: dict[str, Any]) -> str:
        """Generate a unique submission ID."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        inst = filing.get("institution_id", "unknown")[:8]
        return f"SUB-{inst}-{ts}-{uuid.uuid4().hex[:8].upper()}"

    def validate_xbrl_instance(self, xbrl_xml: str) -> dict[str, Any]:
        """Basic validation of an XBRL XML string.

        Returns dict with is_valid, errors, warnings.
        """
        errors: list[str] = []
        warnings: list[str] = []

        if not xbrl_xml or len(xbrl_xml) < 50:
            errors.append("XBRL instance is empty or too short")

        if "<xbrl" not in xbrl_xml:
            errors.append("Missing root <xbrl> element")

        if "<context" not in xbrl_xml:
            errors.append("Missing <context> element")

        if "<unit" not in xbrl_xml:
            errors.append("Missing <unit> element")

        if "schemaRef" not in xbrl_xml:
            warnings.append("Missing schemaRef linkbase reference")

        if "entity" not in xbrl_xml.lower():
            errors.append("Missing entity identifier")

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "character_count": len(xbrl_xml),
        }
