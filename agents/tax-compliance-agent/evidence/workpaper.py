"""Automated workpaper generation with structured format and cross-references."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any


class WorkpaperGenerator:
    """
    Generates structured tax workpapers with the standard format:
      - Purpose
      - Facts
      - Analysis
      - Conclusion
      - Citations

    Supports cross-references to supporting documents and calculation sheets.
    """

    def generate(
        self,
        *,
        title: str,
        purpose: str,
        facts: str,
        analysis: str,
        conclusion: str,
        citations: list[dict[str, Any]],
        jurisdiction_code: str | None = None,
        engagement_id: str | None = None,
        preparer: str | None = None,
        cross_references: list[dict[str, Any]] | None = None,
        calculation_sheets: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Generate a complete workpaper document.

        Returns a structured dict representing the workpaper content.
        """
        workpaper_id = str(uuid.uuid4())
        generated_at = datetime.utcnow().isoformat()

        # Format citations
        formatted_citations = self._format_citations(citations)

        # Build cross-reference table
        xref_table = self._build_cross_references(cross_references or [])

        # Build calculation section
        calc_section = self._build_calculation_section(calculation_sheets or [])

        workpaper = {
            "workpaper_id": workpaper_id,
            "generated_at": generated_at,
            "title": title,
            "jurisdiction_code": jurisdiction_code,
            "engagement_id": engagement_id,
            "preparer": preparer,
            "sections": {
                "purpose": {
                    "heading": "I. PURPOSE",
                    "content": purpose,
                },
                "facts": {
                    "heading": "II. FACTS AND BACKGROUND",
                    "content": facts,
                },
                "analysis": {
                    "heading": "III. ANALYSIS",
                    "content": analysis,
                },
                "conclusion": {
                    "heading": "IV. CONCLUSION AND RISK ASSESSMENT",
                    "content": conclusion,
                },
                "citations": {
                    "heading": "V. AUTHORITIES CITED",
                    "entries": formatted_citations,
                },
            },
            "cross_references": xref_table,
            "calculation_sheets": calc_section,
            "disclaimer": (
                "This workpaper is produced by an AI system for use as a preliminary "
                "analytical document within a professional tax engagement. It does not "
                "constitute tax advice or a tax opinion. All positions and conclusions "
                "require review and approval by a qualified tax professional."
            ),
            "metadata": {
                "version": "1.0",
                "format": "structured_json",
                "status": "draft",
            },
        }

        return workpaper

    def generate_formatted_text(
        self,
        *,
        title: str,
        purpose: str,
        facts: str,
        analysis: str,
        conclusion: str,
        citations: list[dict[str, Any]],
        jurisdiction_code: str | None = None,
    ) -> str:
        """Generate a human-readable text version of the workpaper."""
        lines = [
            "=" * 80,
            f"WORKPAPER: {title}",
            "=" * 80,
            "",
            f"Jurisdiction: {jurisdiction_code or 'N/A'}",
            f"Prepared: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            f"Workpaper ID: {uuid.uuid4()}",
            "",
            "-" * 80,
            "I. PURPOSE",
            "-" * 80,
            purpose,
            "",
            "-" * 80,
            "II. FACTS AND BACKGROUND",
            "-" * 80,
            facts,
            "",
            "-" * 80,
            "III. ANALYSIS",
            "-" * 80,
            analysis,
            "",
            "-" * 80,
            "IV. CONCLUSION AND RISK ASSESSMENT",
            "-" * 80,
            conclusion,
            "",
            "-" * 80,
            "V. AUTHORITIES CITED",
            "-" * 80,
        ]

        for i, cit in enumerate(citations, 1):
            auth_type = cit.get("authority_type", "unknown").replace("_", " ").title()
            ref = cit.get("citation_ref", "N/A")
            title_text = cit.get("title", "")
            lines.append(f"  [{i}] ({auth_type}) {ref}")
            if title_text:
                lines.append(f"      {title_text}")
            lines.append("")

        lines.extend([
            "-" * 80,
            "DISCLAIMER",
            "-" * 80,
            "This workpaper is produced by an AI system for use as a preliminary",
            "analytical document within a professional tax engagement. It does not",
            "constitute tax advice or a tax opinion. All positions and conclusions",
            "require review and approval by a qualified tax professional.",
            "=" * 80,
        ])

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _format_citations(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Format and number citations."""
        formatted = []
        for i, cit in enumerate(citations, 1):
            formatted.append({
                "number": i,
                "authority_type": cit.get("authority_type", "unknown"),
                "citation_ref": cit.get("citation_ref", ""),
                "title": cit.get("title", ""),
                "excerpt": cit.get("excerpt", ""),
                "url": cit.get("url", ""),
            })
        return formatted

    @staticmethod
    def _build_cross_references(
        xrefs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Build cross-reference table for linking workpaper sections to evidence."""
        table = []
        for xref in xrefs:
            table.append({
                "ref_id": xref.get("ref_id", str(uuid.uuid4())[:8]),
                "section": xref.get("section", ""),
                "document_id": xref.get("document_id", ""),
                "document_name": xref.get("document_name", ""),
                "page_reference": xref.get("page_reference", ""),
                "description": xref.get("description", ""),
            })
        return table

    @staticmethod
    def _build_calculation_section(
        sheets: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Build calculation sheet references."""
        section = []
        for sheet in sheets:
            section.append({
                "sheet_id": sheet.get("sheet_id", str(uuid.uuid4())[:8]),
                "title": sheet.get("title", ""),
                "inputs": sheet.get("inputs", {}),
                "formula": sheet.get("formula", ""),
                "result": sheet.get("result", ""),
                "notes": sheet.get("notes", ""),
            })
        return section
