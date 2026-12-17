"""AI-powered narrative generation for ESG reports.

Uses AWS Bedrock Claude to generate framework-specific disclosure narratives,
integrating quantitative data with contextual narrative text.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import boto3
from botocore.config import Config as BotoConfig

from ..config import settings
from ..model_gateway import create_client

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Framework-specific narrative templates
# ---------------------------------------------------------------------------

NARRATIVE_TEMPLATES: dict[str, dict[str, str]] = {
    "gri": {
        "GRI 305-1": (
            "Describe the organization's direct (Scope 1) GHG emissions. Include: "
            "gross emissions in metric tonnes CO2e, gases included, biogenic emissions, "
            "base year and rationale, methodology (GHG Protocol), emission factors used, "
            "and consolidation approach."
        ),
        "GRI 305-2": (
            "Describe the organization's energy indirect (Scope 2) GHG emissions. Include: "
            "gross location-based and market-based emissions, gases included, base year, "
            "methodology, emission factors, and consolidation approach."
        ),
        "GRI 305-3": (
            "Describe the organization's other indirect (Scope 3) GHG emissions. Include: "
            "gross emissions by category, gases included, biogenic emissions, categories "
            "included, methodology, and emission factors."
        ),
        "GRI 302-1": (
            "Report energy consumption within the organization. Include: total fuel "
            "consumption from non-renewable and renewable sources, electricity/heating/"
            "cooling/steam consumption and sales, total energy consumption, standards "
            "and methodologies used."
        ),
        "GRI 401-1": (
            "Report new employee hires and employee turnover. Include: total number and "
            "rate of new hires and turnover by age group, gender, and region."
        ),
        "GRI 405-1": (
            "Report diversity of governance bodies and employees. Include: percentage of "
            "individuals by gender, age group, and other indicators of diversity."
        ),
        "default": (
            "Provide a comprehensive disclosure narrative for {disclosure_id}: {disclosure_name}. "
            "Include quantitative data, methodology, and management approach."
        ),
    },
    "tcfd": {
        "TCFD-G-a": (
            "Describe the board's oversight of climate-related risks and opportunities. "
            "Include: frequency of climate briefings, dedicated committee or full board, "
            "how the board monitors climate targets and strategy."
        ),
        "TCFD-G-b": (
            "Describe management's role in assessing and managing climate-related risks. "
            "Include: organizational structure, reporting lines, and how management is "
            "informed about climate-related issues."
        ),
        "TCFD-S-a": (
            "Describe the climate-related risks and opportunities identified over the "
            "short, medium, and long term. Include: physical risks (acute and chronic), "
            "transition risks (policy, legal, technology, market, reputation), and opportunities."
        ),
        "TCFD-S-b": (
            "Describe the impact of climate-related risks and opportunities on the "
            "organization's business, strategy, and financial planning."
        ),
        "TCFD-S-c": (
            "Describe the resilience of the organization's strategy under different "
            "climate-related scenarios, including a 2C or lower scenario. Include: "
            "scenarios considered, time horizons, key assumptions, and strategic implications."
        ),
        "TCFD-MT-b": (
            "Disclose Scope 1, Scope 2, and, if appropriate, Scope 3 GHG emissions. "
            "Include: methodology, emission factors, organizational boundary, and trends."
        ),
        "default": (
            "Provide a TCFD-aligned disclosure for {disclosure_id}: {disclosure_name}. "
            "Follow TCFD implementation guidance."
        ),
    },
    "csrd": {
        "ESRS E1": (
            "Provide disclosure under ESRS E1 - Climate Change. Include: transition plan, "
            "policies, actions and resources, targets, energy consumption and mix, "
            "Scope 1/2/3 emissions, GHG removals and carbon credits, internal carbon pricing, "
            "and financial effects of climate-related risks and opportunities."
        ),
        "ESRS S1": (
            "Provide disclosure under ESRS S1 - Own Workforce. Include: policies, "
            "engagement processes, remediation, working conditions, equal treatment and "
            "opportunities, and other work-related rights."
        ),
        "ESRS G1": (
            "Provide disclosure under ESRS G1 - Business Conduct. Include: corporate "
            "culture, protection of whistleblowers, animal welfare, political engagement "
            "and lobbying, management of relationships with suppliers, and corruption and bribery."
        ),
        "default": (
            "Provide a CSRD/ESRS-compliant disclosure for {disclosure_id}: {disclosure_name}. "
            "Follow EFRAG implementation guidance and include all mandatory data points."
        ),
    },
    "cdp": {
        "default": (
            "Provide a CDP-quality disclosure for section {disclosure_id}: {disclosure_name}. "
            "Include quantitative data, management approach, and forward-looking statements."
        ),
    },
    "sasb": {
        "default": (
            "Provide a SASB-compliant disclosure for metric {disclosure_id}: {disclosure_name}. "
            "Follow industry-specific guidance and include quantitative data."
        ),
    },
}


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class NarrativeGenerator:
    """Generate ESG report narratives using AWS Bedrock Claude."""

    def __init__(self, bedrock_client=None):
        if bedrock_client:
            self.client = bedrock_client
        else:
            try:
                boto_config = BotoConfig(
                    region_name=settings.aws_region,
                    retries={"max_attempts": 3, "mode": "adaptive"},
                )
                self.client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", config=boto_config))
            except Exception:
                self.client = None

    def _build_prompt(
        self,
        framework: str,
        disclosure_id: str,
        disclosure_name: str,
        data: dict[str, Any],
        organization_context: Optional[dict[str, Any]] = None,
        additional_instructions: Optional[str] = None,
    ) -> str:
        """Build a structured prompt for narrative generation."""
        # Get template
        fw_templates = NARRATIVE_TEMPLATES.get(framework, {})
        template = fw_templates.get(disclosure_id, fw_templates.get("default", ""))
        template = template.format(
            disclosure_id=disclosure_id, disclosure_name=disclosure_name
        )

        # Build context sections
        sections = [
            "You are an ESG reporting specialist generating a disclosure narrative.",
            f"\n## Framework: {framework.upper()}",
            f"## Disclosure: {disclosure_id} - {disclosure_name}",
            f"\n## Instructions:\n{template}",
        ]

        if organization_context:
            sections.append(f"\n## Organization Context:\n{json.dumps(organization_context, indent=2)}")

        if data:
            sections.append(f"\n## Available Data:\n{json.dumps(data, indent=2)}")

        if additional_instructions:
            sections.append(f"\n## Additional Instructions:\n{additional_instructions}")

        sections.append(
            "\n## Requirements:\n"
            "- Write in a professional, third-person tone suitable for an annual sustainability report\n"
            "- Integrate all provided quantitative data naturally into the narrative\n"
            "- Include year-over-year comparisons where data permits\n"
            "- Note any data limitations or areas for improvement\n"
            "- Structure the response with clear paragraphs\n"
            "- Use metric tonnes CO2e for emissions, with appropriate precision\n"
            "- Reference specific framework requirements addressed\n"
        )

        return "\n".join(sections)

    async def generate_narrative(
        self,
        framework: str,
        disclosure_id: str,
        disclosure_name: str,
        data: dict[str, Any],
        organization_context: Optional[dict[str, Any]] = None,
        additional_instructions: Optional[str] = None,
    ) -> dict[str, Any]:
        """Generate a single disclosure narrative.

        Args:
            framework: Reporting framework (gri, tcfd, csrd, cdp, sasb).
            disclosure_id: Framework-specific disclosure identifier.
            disclosure_name: Human-readable disclosure name.
            data: Quantitative and qualitative data for the disclosure.
            organization_context: Company information for context.
            additional_instructions: Extra guidance for the AI.

        Returns:
            Dict with narrative text, metadata, and data references.
        """
        prompt = self._build_prompt(
            framework, disclosure_id, disclosure_name, data,
            organization_context, additional_instructions,
        )

        narrative_text = await self._call_bedrock(prompt)

        return {
            "disclosure_id": disclosure_id,
            "disclosure_name": disclosure_name,
            "framework": framework,
            "narrative": narrative_text,
            "data_references": list(data.keys()),
            "word_count": len(narrative_text.split()),
            "generated": True,
        }

    async def generate_report_section(
        self,
        framework: str,
        section_name: str,
        disclosures: list[dict[str, Any]],
        organization_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Generate narratives for an entire report section.

        Args:
            framework: Reporting framework.
            section_name: Section name (e.g., "Environmental", "Governance").
            disclosures: List of disclosures with data.
            organization_context: Company context.
        """
        narratives = []
        for disc in disclosures:
            result = await self.generate_narrative(
                framework=framework,
                disclosure_id=disc["disclosure_id"],
                disclosure_name=disc["disclosure_name"],
                data=disc.get("data", {}),
                organization_context=organization_context,
            )
            narratives.append(result)

        return {
            "section_name": section_name,
            "framework": framework,
            "narratives": narratives,
            "total_disclosures": len(narratives),
        }

    async def generate_executive_summary(
        self,
        data: dict[str, Any],
        organization_context: Optional[dict[str, Any]] = None,
    ) -> str:
        """Generate an executive summary for the ESG report.

        Args:
            data: Aggregated ESG data including scores, emissions, targets.
            organization_context: Company information.
        """
        prompt = (
            "You are an ESG reporting specialist. Generate a concise executive summary "
            "for an annual sustainability report.\n\n"
            "## Requirements:\n"
            "- 3-5 paragraphs\n"
            "- Highlight key achievements and challenges\n"
            "- Include headline metrics (emissions, scores, progress)\n"
            "- Professional tone suitable for stakeholders and investors\n"
            "- Forward-looking commitments\n\n"
            f"## Organization:\n{json.dumps(organization_context or {}, indent=2)}\n\n"
            f"## Data:\n{json.dumps(data, indent=2)}"
        )

        return await self._call_bedrock(prompt)

    async def generate_gap_narrative(
        self,
        gap_analysis: dict[str, Any],
        framework: str,
    ) -> str:
        """Generate a narrative describing gap analysis results.

        Args:
            gap_analysis: Gap analysis results from GapAnalyzer.
            framework: Target framework.
        """
        prompt = (
            f"You are an ESG reporting specialist. Generate a narrative summary of the "
            f"gap analysis results for {framework.upper()} framework compliance.\n\n"
            f"## Gap Analysis Data:\n{json.dumps(gap_analysis, indent=2)}\n\n"
            "## Requirements:\n"
            "- Summarize overall readiness\n"
            "- Highlight critical gaps that need immediate attention\n"
            "- Recommend a phased approach to closing gaps\n"
            "- Professional, action-oriented tone\n"
        )

        return await self._call_bedrock(prompt)

    async def refine_narrative(
        self,
        existing_narrative: str,
        feedback: str,
        data: Optional[dict[str, Any]] = None,
    ) -> str:
        """Refine an existing narrative based on reviewer feedback.

        Args:
            existing_narrative: Current narrative text.
            feedback: Reviewer comments and requested changes.
            data: Additional data to incorporate.
        """
        prompt = (
            "You are an ESG reporting specialist. Refine the following narrative "
            "based on the reviewer feedback provided.\n\n"
            f"## Current Narrative:\n{existing_narrative}\n\n"
            f"## Reviewer Feedback:\n{feedback}\n\n"
        )
        if data:
            prompt += f"## Additional Data:\n{json.dumps(data, indent=2)}\n\n"

        prompt += (
            "## Requirements:\n"
            "- Address all feedback points\n"
            "- Maintain professional tone\n"
            "- Preserve existing structure where not specifically flagged\n"
            "- Ensure factual accuracy with provided data\n"
        )

        return await self._call_bedrock(prompt)

    async def _call_bedrock(self, prompt: str) -> str:
        """Call AWS Bedrock with the Converse API.

        Falls back to a template-based response if Bedrock is unavailable.
        """
        if self.client is None:
            return self._fallback_response(prompt)

        try:
            response = self.client.converse(
                modelId=settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={
                    "maxTokens": settings.bedrock_max_tokens,
                    "temperature": 0.3,
                    "topP": 0.9,
                },
            )
            output = response.get("output", {})
            message = output.get("message", {})
            content_blocks = message.get("content", [])
            return content_blocks[0].get("text", "") if content_blocks else ""
        except Exception as e:
            logger.warning(f"Bedrock call failed, using fallback: {e}")
            return self._fallback_response(prompt)

    def _fallback_response(self, prompt: str) -> str:
        """Generate a template-based fallback when Bedrock is unavailable."""
        if "executive summary" in prompt.lower():
            return (
                "This report presents our organization's Environmental, Social, and Governance "
                "performance for the reporting period. We have made significant progress toward "
                "our sustainability targets, with notable achievements in emissions reduction "
                "and workforce development. Key highlights include progress on our science-based "
                "targets, expanded ESG data collection, and strengthened governance practices. "
                "We remain committed to our net-zero targets and continued improvement in all "
                "ESG dimensions."
            )
        elif "gap analysis" in prompt.lower():
            return (
                "Our gap analysis reveals areas where additional disclosure is needed to "
                "achieve full framework compliance. Priority areas have been identified and "
                "a phased remediation plan has been developed to address critical gaps within "
                "the next reporting cycle."
            )
        else:
            return (
                "The organization is committed to transparent and comprehensive ESG reporting. "
                "This disclosure addresses the relevant framework requirements with available "
                "quantitative and qualitative data. Data collection and reporting processes "
                "are being continuously improved to enhance disclosure quality."
            )
