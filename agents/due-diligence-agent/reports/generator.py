"""
Due diligence report generator.

Produces structured reports organized by:
- Risk category
- Severity level
- Document type
- Cross-reference findings

Supports multiple output formats (structured JSON, markdown for rendering).
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

import boto3
import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.deal_isolation import DealIsolationContext
from config import settings
from models.schemas import (
    DealRoom,
    Document,
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
    Review,
)
from model_gateway import create_client

logger = structlog.get_logger()


class ReportGenerator:
    """Generates structured due diligence reports."""

    def __init__(
        self,
        db: AsyncSession,
        bedrock_client=None,
        model_id: str | None = None,
    ):
        self.db = db
        self.bedrock = bedrock_client or create_client(bedrock_factory=lambda: boto3.client(
            "bedrock-runtime", region_name=settings.aws_region
        ))
        self.model_id = model_id or settings.bedrock_model_id

    async def generate_full_report(
        self,
        deal_context: DealIsolationContext,
        include_draft: bool = False,
    ) -> dict:
        """Generate a complete due diligence report for a deal."""
        deal_room = await self.db.get(DealRoom, deal_context.deal_room_id)

        # Fetch all findings (by default only approved/final)
        status_filter = [FindingStatus.APPROVED, FindingStatus.FINAL]
        if include_draft:
            status_filter.extend([FindingStatus.DRAFT, FindingStatus.IN_REVIEW])

        findings_result = await self.db.execute(
            select(Finding)
            .where(
                Finding.deal_room_id == deal_context.deal_room_id,
                Finding.status.in_(status_filter),
            )
            .order_by(Finding.severity, Finding.category)
        )
        findings = list(findings_result.scalars())

        # Fetch document statistics
        doc_stats = await self._get_document_stats(deal_context.deal_room_id)

        # Build report sections
        report = {
            "metadata": {
                "deal_room_id": deal_context.deal_room_id,
                "deal_name": deal_room.name if deal_room else "",
                "target_company": deal_room.target_company if deal_room else "",
                "acquirer_company": deal_room.acquirer_company if deal_room else "",
                "deal_type": deal_room.deal_type if deal_room else "",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_findings": len(findings),
                "document_stats": doc_stats,
            },
            "executive_summary": await self._generate_executive_summary(
                findings, deal_room
            ),
            "risk_dashboard": self._build_risk_dashboard(findings),
            "findings_by_category": self._group_findings_by_category(findings),
            "findings_by_severity": self._group_findings_by_severity(findings),
            "cross_reference_findings": [
                self._serialize_finding(f)
                for f in findings
                if f.title.startswith("[Cross-Ref]")
            ],
            "financial_impact_summary": self._calculate_financial_impact(findings),
            "document_coverage": doc_stats,
            "recommendations": await self._generate_recommendations(findings),
        }

        logger.info(
            "report_generated",
            deal_room_id=deal_context.deal_room_id,
            total_findings=len(findings),
        )

        return report

    async def _generate_executive_summary(
        self,
        findings: list[Finding],
        deal_room: DealRoom | None,
    ) -> str:
        """Generate an executive summary using LLM synthesis."""
        if not findings:
            return "No material findings identified during due diligence review."

        findings_summary = "\n".join(
            f"- [{f.severity.value.upper()}] ({f.category.value}) {f.title}: {f.description[:150]}"
            for f in findings[:30]  # Cap for context window
        )

        deal_info = ""
        if deal_room:
            deal_info = (
                f"Deal: {deal_room.name}\n"
                f"Target: {deal_room.target_company}\n"
                f"Type: {deal_room.deal_type}\n"
            )

        critical_count = sum(1 for f in findings if f.severity == FindingSeverity.CRITICAL)
        high_count = sum(1 for f in findings if f.severity == FindingSeverity.HIGH)

        user_message = f"""Write a concise executive summary for this M&A due diligence report.

{deal_info}

Summary statistics:
- Total findings: {len(findings)}
- Critical: {critical_count}
- High: {high_count}
- Categories covered: {len(set(f.category for f in findings))} of 12

Key findings:
{findings_summary}

Write 3-4 paragraphs covering:
1. Overall risk assessment (proceed/caution/significant concerns)
2. The most critical findings and their deal implications
3. Key areas requiring further investigation or negotiation points
4. Recommended conditions or protections for the buyer

Write for a PE partner or corporate development VP who needs to make a bid decision."""

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": user_message}]}],
            system=[{"text": "You are a senior M&A advisor writing an executive summary. Be direct, specific, and action-oriented. No disclaimers."}],
            inferenceConfig={"maxTokens": 1024, "temperature": 0.3},
        )

        return response["output"]["message"]["content"][0]["text"]

    def _build_risk_dashboard(self, findings: list[Finding]) -> dict:
        """Build a risk dashboard with counts by category and severity."""
        dashboard: dict[str, dict[str, int]] = {}

        for category in RedFlagCategory:
            dashboard[category.value] = {
                "critical": 0,
                "high": 0,
                "medium": 0,
                "low": 0,
                "informational": 0,
                "total": 0,
            }

        for finding in findings:
            cat = finding.category.value
            sev = finding.severity.value
            dashboard[cat][sev] += 1
            dashboard[cat]["total"] += 1

        return dashboard

    def _group_findings_by_category(
        self, findings: list[Finding]
    ) -> dict[str, list[dict]]:
        """Group findings by risk category."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for finding in findings:
            grouped[finding.category.value].append(self._serialize_finding(finding))
        return dict(grouped)

    def _group_findings_by_severity(
        self, findings: list[Finding]
    ) -> dict[str, list[dict]]:
        """Group findings by severity level."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for finding in findings:
            grouped[finding.severity.value].append(self._serialize_finding(finding))
        return dict(grouped)

    def _calculate_financial_impact(self, findings: list[Finding]) -> dict:
        """Calculate aggregate financial impact across all findings."""
        total_low = 0.0
        total_high = 0.0
        by_category: dict[str, dict[str, float]] = {}

        for finding in findings:
            if finding.financial_impact_low:
                total_low += finding.financial_impact_low
            if finding.financial_impact_high:
                total_high += finding.financial_impact_high

            cat = finding.category.value
            if cat not in by_category:
                by_category[cat] = {"low": 0.0, "high": 0.0}
            if finding.financial_impact_low:
                by_category[cat]["low"] += finding.financial_impact_low
            if finding.financial_impact_high:
                by_category[cat]["high"] += finding.financial_impact_high

        return {
            "total_impact_low": total_low,
            "total_impact_high": total_high,
            "by_category": by_category,
        }

    async def _generate_recommendations(self, findings: list[Finding]) -> list[dict]:
        """Generate deal recommendations based on findings."""
        if not findings:
            return []

        critical_findings = [f for f in findings if f.severity == FindingSeverity.CRITICAL]
        high_findings = [f for f in findings if f.severity == FindingSeverity.HIGH]

        recommendations = []

        # Pre-closing conditions
        if critical_findings:
            recommendations.append({
                "type": "pre_closing_condition",
                "priority": "critical",
                "title": "Required Pre-Closing Remediation",
                "description": (
                    f"{len(critical_findings)} critical finding(s) require resolution "
                    f"before closing. See findings: "
                    + ", ".join(f.id[:8] for f in critical_findings)
                ),
                "findings": [f.id for f in critical_findings],
            })

        # Purchase price adjustments
        financial_findings = [
            f for f in findings
            if f.financial_impact_high and f.financial_impact_high > 0
        ]
        if financial_findings:
            total_high = sum(f.financial_impact_high or 0 for f in financial_findings)
            recommendations.append({
                "type": "price_adjustment",
                "priority": "high",
                "title": "Purchase Price Adjustment Consideration",
                "description": (
                    f"Identified financial exposures with aggregate high-end estimate "
                    f"of ${total_high:,.0f}. Consider escrow or indemnity provisions."
                ),
                "estimated_amount": total_high,
                "findings": [f.id for f in financial_findings],
            })

        # Indemnification provisions
        if high_findings:
            recommendations.append({
                "type": "indemnification",
                "priority": "high",
                "title": "Special Indemnification Provisions",
                "description": (
                    f"{len(high_findings)} high-severity finding(s) should be covered "
                    f"by specific indemnification provisions in the purchase agreement."
                ),
                "findings": [f.id for f in high_findings],
            })

        return recommendations

    async def _get_document_stats(self, deal_room_id: str) -> dict:
        """Get document processing statistics for the deal."""
        result = await self.db.execute(
            select(
                Document.doc_type,
                func.count(Document.id).label("count"),
                func.sum(Document.file_size_bytes).label("total_size"),
            )
            .where(Document.deal_room_id == deal_room_id)
            .group_by(Document.doc_type)
        )
        rows = result.fetchall()

        by_type = {}
        total_docs = 0
        total_size = 0
        for row in rows:
            doc_type = row.doc_type or "unclassified"
            by_type[doc_type] = {
                "count": row.count,
                "total_size_bytes": row.total_size or 0,
            }
            total_docs += row.count
            total_size += row.total_size or 0

        return {
            "total_documents": total_docs,
            "total_size_bytes": total_size,
            "by_type": by_type,
        }

    def _serialize_finding(self, finding: Finding) -> dict:
        """Serialize a finding for report output."""
        return {
            "id": finding.id,
            "title": finding.title,
            "description": finding.description,
            "category": finding.category.value,
            "severity": finding.severity.value,
            "status": finding.status.value,
            "citations": finding.citations,
            "cross_references": finding.cross_references,
            "financial_impact_low": finding.financial_impact_low,
            "financial_impact_high": finding.financial_impact_high,
            "recommended_action": finding.recommended_action,
            "approved_by": finding.approved_by,
            "approved_at": finding.approved_at.isoformat() if finding.approved_at else None,
        }

    async def generate_markdown_report(
        self,
        deal_context: DealIsolationContext,
    ) -> str:
        """Generate a markdown-formatted report suitable for export."""
        report_data = await self.generate_full_report(deal_context)
        meta = report_data["metadata"]

        lines = [
            f"# Due Diligence Report: {meta['deal_name']}",
            f"",
            f"**Target:** {meta['target_company']}  ",
            f"**Acquirer:** {meta['acquirer_company'] or 'N/A'}  ",
            f"**Deal Type:** {meta['deal_type']}  ",
            f"**Generated:** {meta['generated_at']}  ",
            f"**Total Findings:** {meta['total_findings']}  ",
            f"",
            f"---",
            f"",
            f"## Executive Summary",
            f"",
            report_data["executive_summary"],
            f"",
            f"---",
            f"",
            f"## Risk Dashboard",
            f"",
            f"| Category | Critical | High | Medium | Low | Total |",
            f"|----------|----------|------|--------|-----|-------|",
        ]

        for cat_name, counts in report_data["risk_dashboard"].items():
            if counts["total"] > 0:
                lines.append(
                    f"| {cat_name.replace('_', ' ').title()} "
                    f"| {counts['critical']} | {counts['high']} "
                    f"| {counts['medium']} | {counts['low']} "
                    f"| {counts['total']} |"
                )

        lines.extend(["", "---", ""])

        # Findings by category
        for cat_name, cat_findings in report_data["findings_by_category"].items():
            lines.append(f"## {cat_name.replace('_', ' ').title()}")
            lines.append("")

            for f in cat_findings:
                severity_badge = f"**[{f['severity'].upper()}]**"
                lines.append(f"### {severity_badge} {f['title']}")
                lines.append("")
                lines.append(f"{f['description']}")
                lines.append("")

                if f.get("recommended_action"):
                    lines.append(f"**Recommended Action:** {f['recommended_action']}")
                    lines.append("")

                if f.get("financial_impact_low") or f.get("financial_impact_high"):
                    low = f.get("financial_impact_low", 0) or 0
                    high = f.get("financial_impact_high", 0) or 0
                    lines.append(
                        f"**Estimated Financial Impact:** ${low:,.0f} - ${high:,.0f}"
                    )
                    lines.append("")

                # Citations
                if f.get("citations"):
                    lines.append("**Sources:**")
                    for cite in f["citations"]:
                        lines.append(
                            f"- {cite.get('filename', 'Unknown')} (p. {cite.get('page', '?')}): "
                            f'"{cite.get("exact_quote", "")[:100]}..."'
                        )
                    lines.append("")

                lines.append("---")
                lines.append("")

        # Financial Impact Summary
        impact = report_data["financial_impact_summary"]
        if impact["total_impact_high"] > 0:
            lines.extend([
                "## Financial Impact Summary",
                "",
                f"**Aggregate Estimated Impact:** ${impact['total_impact_low']:,.0f} "
                f"- ${impact['total_impact_high']:,.0f}",
                "",
            ])

        # Recommendations
        if report_data["recommendations"]:
            lines.extend(["## Recommendations", ""])
            for i, rec in enumerate(report_data["recommendations"], 1):
                lines.append(f"{i}. **{rec['title']}** ({rec['priority'].upper()})")
                lines.append(f"   {rec['description']}")
                lines.append("")

        return "\n".join(lines)
