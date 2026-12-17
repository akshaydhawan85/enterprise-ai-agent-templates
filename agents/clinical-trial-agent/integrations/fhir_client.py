"""
FHIR R4 client for querying Electronic Health Record data.

Supports the following FHIR R4 resource types:
- Patient
- Condition
- MedicationStatement
- Observation
- Procedure
- AllergyIntolerance

Uses standard FHIR search parameters including _include, _revinclude,
_count, _sort, and resource-specific search parameters.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlencode

import httpx

from config import get_settings
from models.schemas import (
    AllergyIntolerance,
    Condition,
    Medication,
    Observation,
    Patient,
    Procedure,
)

logger = logging.getLogger(__name__)


class FHIRClientError(Exception):
    """Raised when a FHIR server request fails."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"FHIR error {status_code}: {detail}")


class FHIRClient:
    """
    Async FHIR R4 client that communicates with a FHIR server
    (e.g., HAPI FHIR, AWS HealthLake, Azure FHIR).
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.FHIR_SERVER_URL.rstrip("/")
        self._timeout = settings.FHIR_TIMEOUT_SECONDS
        self._page_size = settings.FHIR_DEFAULT_PAGE_SIZE
        self._auth_token = settings.FHIR_AUTH_TOKEN
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers: dict[str, str] = {
                "Accept": "application/fhir+json",
                "Content-Type": "application/fhir+json",
            }
            if self._auth_token:
                headers["Authorization"] = f"Bearer {self._auth_token}"
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                headers=headers,
                timeout=httpx.Timeout(self._timeout),
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ── Generic FHIR operations ─────────────────────────────────────────

    async def search(
        self,
        resource_type: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute a FHIR search and return the Bundle response.

        Args:
            resource_type: FHIR resource type (e.g. "Patient", "Condition").
            params: FHIR search parameters.

        Returns:
            Parsed FHIR Bundle as a dictionary.
        """
        client = await self._get_client()
        search_params = params or {}
        if "_count" not in search_params:
            search_params["_count"] = self._page_size

        url = f"/{resource_type}"
        logger.debug("FHIR search: %s?%s", url, urlencode(search_params, doseq=True))

        response = await client.get(url, params=search_params)

        if response.status_code != 200:
            raise FHIRClientError(
                response.status_code,
                response.text[:500],
            )

        return response.json()

    async def read(self, resource_type: str, resource_id: str) -> dict[str, Any]:
        """Read a single FHIR resource by ID."""
        client = await self._get_client()
        response = await client.get(f"/{resource_type}/{resource_id}")
        if response.status_code != 200:
            raise FHIRClientError(response.status_code, response.text[:500])
        return response.json()

    # ── Bundle parsing ──────────────────────────────────────────────────

    @staticmethod
    def extract_entries(bundle: dict[str, Any]) -> list[dict[str, Any]]:
        """Extract resource entries from a FHIR Bundle."""
        entries = bundle.get("entry", [])
        return [e.get("resource", {}) for e in entries if "resource" in e]

    @staticmethod
    def get_total(bundle: dict[str, Any]) -> int | None:
        """Extract total count from a FHIR Bundle."""
        return bundle.get("total")

    @staticmethod
    def get_next_link(bundle: dict[str, Any]) -> str | None:
        """Extract the 'next' pagination link from a Bundle."""
        links = bundle.get("link", [])
        for link in links:
            if link.get("relation") == "next":
                return link.get("url")
        return None

    # ── Patient search ──────────────────────────────────────────────────

    async def search_patient(
        self,
        patient_id: str | None = None,
        identifier: str | None = None,
        name: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search for Patient resources.

        Args:
            patient_id: Logical FHIR resource ID.
            identifier: Patient identifier (e.g. MRN system|value).
            name: Patient name (partial match supported).
        """
        params: dict[str, Any] = {}
        if patient_id:
            params["_id"] = patient_id
        if identifier:
            params["identifier"] = identifier
        if name:
            params["name"] = name
        params["_revinclude"] = [
            "Condition:patient",
            "MedicationStatement:patient",
            "Observation:patient",
            "Procedure:patient",
            "AllergyIntolerance:patient",
        ]
        bundle = await self.search("Patient", params)
        return self.extract_entries(bundle)

    # ── Condition search ────────────────────────────────────────────────

    async def search_conditions(
        self,
        patient_id: str,
        clinical_status: str | None = "active",
        code: str | None = None,
        category: str | None = None,
    ) -> list[Condition]:
        """
        Search Condition resources for a patient.

        FHIR search params:
        - patient: Reference to Patient
        - clinical-status: active | recurrence | relapse | inactive | remission | resolved
        - code: SNOMED CT or ICD-10 code (system|code)
        - category: encounter-diagnosis | problem-list-item
        """
        params: dict[str, Any] = {"patient": patient_id}
        if clinical_status:
            params["clinical-status"] = clinical_status
        if code:
            params["code"] = code
        if category:
            params["category"] = category
        params["_sort"] = "-onset-date"

        bundle = await self.search("Condition", params)
        entries = self.extract_entries(bundle)

        conditions: list[Condition] = []
        for entry in entries:
            coding = (
                entry.get("code", {}).get("coding", [{}])[0]
                if entry.get("code", {}).get("coding")
                else {}
            )
            conditions.append(
                Condition(
                    code=coding.get("code", "unknown"),
                    display=coding.get("display", entry.get("code", {}).get("text", "Unknown")),
                    onset_date=entry.get("onsetDateTime", "")[:4] or None,  # Year only
                    clinical_status=(
                        entry.get("clinicalStatus", {})
                        .get("coding", [{}])[0]
                        .get("code", "unknown")
                    ),
                )
            )
        return conditions

    # ── MedicationStatement search ──────────────────────────────────────

    async def search_medications(
        self,
        patient_id: str,
        status: str | None = "active",
        code: str | None = None,
    ) -> list[Medication]:
        """
        Search MedicationStatement resources.

        FHIR search params:
        - patient: Reference to Patient
        - status: active | completed | entered-in-error | intended | stopped | on-hold
        - code: RxNorm code (system|code)
        """
        params: dict[str, Any] = {"patient": patient_id}
        if status:
            params["status"] = status
        if code:
            params["code"] = code
        params["_include"] = "MedicationStatement:medication"

        bundle = await self.search("MedicationStatement", params)
        entries = self.extract_entries(bundle)

        medications: list[Medication] = []
        for entry in entries:
            if entry.get("resourceType") != "MedicationStatement":
                continue
            med_codeable = entry.get("medicationCodeableConcept", {})
            coding = med_codeable.get("coding", [{}])[0] if med_codeable.get("coding") else {}
            dosage_text = ""
            dosages = entry.get("dosage", [])
            if dosages:
                dosage_text = dosages[0].get("text", "")

            medications.append(
                Medication(
                    code=coding.get("code", "unknown"),
                    display=coding.get("display", med_codeable.get("text", "Unknown")),
                    status=entry.get("status", "unknown"),
                    dosage=dosage_text or None,
                )
            )
        return medications

    # ── Observation search ──────────────────────────────────────────────

    async def search_observations(
        self,
        patient_id: str,
        category: str | None = None,
        code: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[Observation]:
        """
        Search Observation resources.

        FHIR search params:
        - patient: Reference to Patient
        - category: vital-signs | laboratory | social-history | imaging
        - code: LOINC code (system|code)
        - date: ge{date}, le{date} for date ranges
        """
        params: dict[str, Any] = {"patient": patient_id}
        if category:
            params["category"] = category
        if code:
            params["code"] = code
        if date_from:
            params["date"] = [f"ge{date_from}"]
        if date_to:
            params.setdefault("date", [])
            if isinstance(params["date"], list):
                params["date"].append(f"le{date_to}")
            else:
                params["date"] = [params["date"], f"le{date_to}"]
        params["_sort"] = "-date"

        bundle = await self.search("Observation", params)
        entries = self.extract_entries(bundle)

        observations: list[Observation] = []
        for entry in entries:
            if entry.get("resourceType") != "Observation":
                continue
            coding = (
                entry.get("code", {}).get("coding", [{}])[0]
                if entry.get("code", {}).get("coding")
                else {}
            )
            value_quantity = entry.get("valueQuantity", {})
            value_str = entry.get("valueString")
            value_codeable = entry.get("valueCodeableConcept", {})

            display_value = (
                str(value_quantity.get("value", ""))
                if value_quantity.get("value") is not None
                else value_str
                or (value_codeable.get("coding", [{}])[0].get("display") if value_codeable.get("coding") else None)
                or None
            )

            observations.append(
                Observation(
                    code=coding.get("code", "unknown"),
                    display=coding.get("display", entry.get("code", {}).get("text", "Unknown")),
                    value=display_value,
                    unit=value_quantity.get("unit"),
                    effective_date=entry.get("effectiveDateTime", "")[:4] or None,
                )
            )
        return observations

    # ── Procedure search ────────────────────────────────────────────────

    async def search_procedures(
        self,
        patient_id: str,
        status: str | None = None,
        code: str | None = None,
        date_from: str | None = None,
    ) -> list[Procedure]:
        """
        Search Procedure resources.

        FHIR search params:
        - patient: Reference to Patient
        - status: preparation | in-progress | not-done | on-hold | stopped | completed
        - code: CPT / SNOMED CT code (system|code)
        - date: ge{date} for procedures after a given date
        """
        params: dict[str, Any] = {"patient": patient_id}
        if status:
            params["status"] = status
        if code:
            params["code"] = code
        if date_from:
            params["date"] = f"ge{date_from}"
        params["_sort"] = "-date"

        bundle = await self.search("Procedure", params)
        entries = self.extract_entries(bundle)

        procedures: list[Procedure] = []
        for entry in entries:
            if entry.get("resourceType") != "Procedure":
                continue
            coding = (
                entry.get("code", {}).get("coding", [{}])[0]
                if entry.get("code", {}).get("coding")
                else {}
            )
            procedures.append(
                Procedure(
                    code=coding.get("code", "unknown"),
                    display=coding.get("display", entry.get("code", {}).get("text", "Unknown")),
                    performed_date=entry.get("performedDateTime", "")[:4] or None,
                    status=entry.get("status", "unknown"),
                )
            )
        return procedures

    # ── AllergyIntolerance search ───────────────────────────────────────

    async def search_allergies(
        self,
        patient_id: str,
        clinical_status: str | None = "active",
    ) -> list[AllergyIntolerance]:
        """
        Search AllergyIntolerance resources.

        FHIR search params:
        - patient: Reference to Patient
        - clinical-status: active | inactive | resolved
        """
        params: dict[str, Any] = {"patient": patient_id}
        if clinical_status:
            params["clinical-status"] = clinical_status

        bundle = await self.search("AllergyIntolerance", params)
        entries = self.extract_entries(bundle)

        allergies: list[AllergyIntolerance] = []
        for entry in entries:
            if entry.get("resourceType") != "AllergyIntolerance":
                continue
            coding = (
                entry.get("code", {}).get("coding", [{}])[0]
                if entry.get("code", {}).get("coding")
                else {}
            )
            allergies.append(
                AllergyIntolerance(
                    code=coding.get("code", "unknown"),
                    display=coding.get("display", entry.get("code", {}).get("text", "Unknown")),
                    category=(entry.get("category", [None])[0] if entry.get("category") else None),
                    criticality=entry.get("criticality"),
                )
            )
        return allergies

    # ── Composite patient record ────────────────────────────────────────

    async def get_patient_clinical_summary(
        self, patient_id: str
    ) -> dict[str, Any]:
        """
        Build a comprehensive clinical summary for a patient by querying
        all relevant FHIR resource types.

        Returns a dictionary ready for de-identification and agent processing.
        """
        patient_resource = await self.read("Patient", patient_id)

        # Calculate age from birthDate.
        birth_date = patient_resource.get("birthDate")
        age = None
        if birth_date:
            from datetime import date

            try:
                bd = date.fromisoformat(birth_date)
                today = date.today()
                age = today.year - bd.year - (
                    (today.month, today.day) < (bd.month, bd.day)
                )
            except ValueError:
                pass

        gender = patient_resource.get("gender")
        address = patient_resource.get("address", [{}])[0] if patient_resource.get("address") else {}

        conditions = await self.search_conditions(patient_id)
        medications = await self.search_medications(patient_id)
        observations = await self.search_observations(patient_id)
        procedures = await self.search_procedures(patient_id)
        allergies = await self.search_allergies(patient_id)

        return {
            "patient_id": patient_id,
            "age": age,
            "gender": gender,
            "state": address.get("state"),
            "city": address.get("city"),
            "postal_code": address.get("postalCode"),
            "name": _extract_name(patient_resource),
            "conditions": [c.model_dump() for c in conditions],
            "medications": [m.model_dump() for m in medications],
            "observations": [o.model_dump() for o in observations],
            "procedures": [p.model_dump() for p in procedures],
            "allergies": [a.model_dump() for a in allergies],
        }


def _extract_name(patient_resource: dict[str, Any]) -> str | None:
    """Extract human name from Patient resource (will be de-identified)."""
    names = patient_resource.get("name", [])
    if not names:
        return None
    name = names[0]
    parts = []
    if name.get("prefix"):
        parts.extend(name["prefix"])
    if name.get("given"):
        parts.extend(name["given"])
    if name.get("family"):
        parts.append(name["family"])
    return " ".join(parts) if parts else None
