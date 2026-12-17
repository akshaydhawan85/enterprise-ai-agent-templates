"""Result processor -- store and transform crew outputs into reports and sources."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CrewExecution, Report, Source


class ResultProcessor:
    """Process crew execution outputs into structured reports and tracked sources."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_report_from_execution(
        self,
        execution: CrewExecution,
        title: str | None = None,
        report_type: str | None = None,
    ) -> Report:
        """Create a Report record from a completed crew execution.

        Extracts the final output from the execution's result_summary, determines
        report type from the crew type, and stores it as a versioned report.
        """
        if not execution.result_summary:
            raise ValueError("Execution has no result summary to process")

        # Derive report type from crew type
        crew_to_report = {
            "market_research": "market_research_report",
            "competitive_intel": "competitive_battle_cards",
            "strategy": "strategic_advisory_report",
            "due_diligence": "due_diligence_report",
        }
        derived_type = report_type or crew_to_report.get(execution.crew_type.value, "general_report")
        derived_title = title or f"{execution.crew_type.value.replace('_', ' ').title()} Report"

        # Extract executive summary (first 500 chars or first paragraph)
        content = execution.result_summary
        exec_summary = self._extract_executive_summary(content)

        # Determine version (increment from previous reports for same project & type)
        result = await self.db.execute(
            select(Report)
            .where(Report.project_id == execution.project_id)
            .where(Report.report_type == derived_type)
            .order_by(Report.version.desc())  # type: ignore[attr-defined]
        )
        prev = result.scalars().first()
        version = (prev.version + 1) if prev else 1

        report = Report(
            project_id=execution.project_id,
            execution_id=execution.id,
            title=derived_title,
            report_type=derived_type,
            content=content,
            executive_summary=exec_summary,
            format="markdown",
            version=version,
        )
        self.db.add(report)
        await self.db.flush()
        await self.db.refresh(report)

        # Extract and store sources mentioned in the content
        sources = self._extract_sources(content)
        for src in sources:
            source_record = Source(
                execution_id=execution.id,
                report_id=report.id,
                title=src["title"],
                url=src.get("url"),
                source_type=src.get("type", "web"),
                snippet=src.get("snippet"),
                credibility_score=src.get("credibility", 0.8),
            )
            self.db.add(source_record)

        await self.db.flush()
        return report

    async def get_reports_for_project(self, project_id: str) -> list[Report]:
        """Retrieve all reports for a project, newest first."""
        result = await self.db.execute(
            select(Report)
            .where(Report.project_id == project_id)
            .order_by(Report.created_at.desc())  # type: ignore[attr-defined]
        )
        return list(result.scalars().all())

    async def get_sources_for_report(self, report_id: str) -> list[Source]:
        """Retrieve all sources cited in a report."""
        result = await self.db.execute(
            select(Source).where(Source.report_id == report_id)
        )
        return list(result.scalars().all())

    async def get_sources_for_execution(self, execution_id: str) -> list[Source]:
        """Retrieve all sources collected during an execution."""
        result = await self.db.execute(
            select(Source).where(Source.execution_id == execution_id)
        )
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_executive_summary(content: str) -> str:
        """Extract or generate an executive summary from report content."""
        # Try to find an explicit executive summary section
        patterns = [
            r"(?:##?\s*Executive Summary\s*\n)(.*?)(?=\n##|\Z)",
            r"(?:##?\s*Summary\s*\n)(.*?)(?=\n##|\Z)",
        ]
        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if match:
                summary = match.group(1).strip()
                if len(summary) > 50:
                    return summary[:1000]

        # Fallback: first 500 characters
        return content[:500].strip()

    @staticmethod
    def _extract_sources(content: str) -> list[dict]:
        """Extract source references from report content."""
        sources: list[dict] = []

        # Find URLs in the content
        url_pattern = r'https?://[^\s\)\]\"\'<>]+'
        urls = re.findall(url_pattern, content)
        seen_urls = set()
        for url in urls:
            if url not in seen_urls:
                seen_urls.add(url)
                # Derive a title from the URL
                domain = url.split("//")[-1].split("/")[0].replace("www.", "")
                sources.append({
                    "title": f"Source from {domain}",
                    "url": url,
                    "type": "web",
                    "credibility": 0.8,
                })

        # Find source citations in common formats
        citation_patterns = [
            r"Source:\s*(.+?)(?:\n|$)",
            r"\[Source:\s*(.+?)\]",
            r"Reference:\s*(.+?)(?:\n|$)",
        ]
        for pattern in citation_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                if match.strip() and match.strip() not in seen_urls:
                    sources.append({
                        "title": match.strip()[:200],
                        "type": "citation",
                        "credibility": 0.75,
                    })

        return sources
