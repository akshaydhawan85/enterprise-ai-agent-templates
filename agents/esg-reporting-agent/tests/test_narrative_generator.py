"""Tests for AI narrative generation service (20+ tests)."""

import pytest
from app.services.narrative_generator import NarrativeGenerator, NARRATIVE_TEMPLATES


class TestTemplateBuilding:
    def test_gri_305_1_template_exists(self, narrative_generator):
        assert "GRI 305-1" in NARRATIVE_TEMPLATES["gri"]

    def test_tcfd_governance_template(self, narrative_generator):
        assert "TCFD-G-a" in NARRATIVE_TEMPLATES["tcfd"]

    def test_csrd_e1_template(self, narrative_generator):
        assert "ESRS E1" in NARRATIVE_TEMPLATES["csrd"]

    def test_default_template_fallback(self, narrative_generator):
        assert "default" in NARRATIVE_TEMPLATES["gri"]
        assert "default" in NARRATIVE_TEMPLATES["tcfd"]
        assert "default" in NARRATIVE_TEMPLATES["csrd"]

    def test_build_prompt_includes_framework(self, narrative_generator):
        prompt = narrative_generator._build_prompt(
            "gri", "GRI 305-1", "Scope 1 emissions",
            {"total_emissions": 10000}, None, None,
        )
        assert "GRI" in prompt
        assert "305-1" in prompt

    def test_build_prompt_includes_data(self, narrative_generator):
        prompt = narrative_generator._build_prompt(
            "gri", "GRI 305-1", "Scope 1 emissions",
            {"total_emissions": 10000, "methodology": "GHG Protocol"}, None, None,
        )
        assert "10000" in prompt
        assert "GHG Protocol" in prompt

    def test_build_prompt_includes_org_context(self, narrative_generator):
        prompt = narrative_generator._build_prompt(
            "gri", "GRI 305-1", "Scope 1 emissions",
            {}, {"name": "Acme Corp", "industry": "manufacturing"}, None,
        )
        assert "Acme Corp" in prompt

    def test_build_prompt_includes_instructions(self, narrative_generator):
        prompt = narrative_generator._build_prompt(
            "gri", "GRI 305-1", "Scope 1 emissions",
            {}, None, "Focus on year-over-year reduction",
        )
        assert "year-over-year" in prompt


class TestNarrativeGeneration:
    @pytest.mark.asyncio
    async def test_generate_single_narrative(self, narrative_generator):
        result = await narrative_generator.generate_narrative(
            framework="gri",
            disclosure_id="GRI 305-1",
            disclosure_name="Direct (Scope 1) GHG emissions",
            data={"total_emissions": 10200, "base_year": 2020},
        )
        assert result["disclosure_id"] == "GRI 305-1"
        assert result["framework"] == "gri"
        assert len(result["narrative"]) > 0
        assert result["generated"] is True

    @pytest.mark.asyncio
    async def test_generate_tcfd_narrative(self, narrative_generator):
        result = await narrative_generator.generate_narrative(
            framework="tcfd",
            disclosure_id="TCFD-G-a",
            disclosure_name="Board oversight",
            data={"board_frequency": "quarterly"},
        )
        assert result["framework"] == "tcfd"
        assert len(result["narrative"]) > 0

    @pytest.mark.asyncio
    async def test_generate_csrd_narrative(self, narrative_generator):
        result = await narrative_generator.generate_narrative(
            framework="csrd",
            disclosure_id="ESRS E1",
            disclosure_name="Climate change",
            data={"scope_1": 10200, "scope_2": 4600},
        )
        assert result["framework"] == "csrd"

    @pytest.mark.asyncio
    async def test_narrative_word_count(self, narrative_generator):
        result = await narrative_generator.generate_narrative(
            framework="gri",
            disclosure_id="GRI 305-1",
            disclosure_name="Scope 1 emissions",
            data={"emissions": 10000},
        )
        assert result["word_count"] > 0

    @pytest.mark.asyncio
    async def test_data_references_tracked(self, narrative_generator):
        result = await narrative_generator.generate_narrative(
            framework="gri",
            disclosure_id="GRI 305-1",
            disclosure_name="Scope 1 emissions",
            data={"total_emissions": 10200, "methodology": "GHG Protocol"},
        )
        assert "total_emissions" in result["data_references"]


class TestReportSections:
    @pytest.mark.asyncio
    async def test_generate_report_section(self, narrative_generator):
        result = await narrative_generator.generate_report_section(
            framework="gri",
            section_name="Environmental",
            disclosures=[
                {"disclosure_id": "GRI 305-1", "disclosure_name": "Scope 1", "data": {"emissions": 10000}},
                {"disclosure_id": "GRI 305-2", "disclosure_name": "Scope 2", "data": {"emissions": 5000}},
            ],
        )
        assert result["section_name"] == "Environmental"
        assert result["total_disclosures"] == 2
        assert len(result["narratives"]) == 2


class TestExecutiveSummary:
    @pytest.mark.asyncio
    async def test_generate_executive_summary(self, narrative_generator):
        result = await narrative_generator.generate_executive_summary(
            data={"total_emissions": 47900, "score": 72, "targets_on_track": 4},
            organization_context={"name": "Acme Corp"},
        )
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_executive_summary_mentions_sustainability(self, narrative_generator):
        result = await narrative_generator.generate_executive_summary(
            data={"total_emissions": 47900},
        )
        assert "sustainab" in result.lower() or "esg" in result.lower() or "report" in result.lower()


class TestGapNarrative:
    @pytest.mark.asyncio
    async def test_generate_gap_narrative(self, narrative_generator):
        result = await narrative_generator.generate_gap_narrative(
            gap_analysis={"coverage_pct": 65, "critical_gaps": 3},
            framework="gri",
        )
        assert len(result) > 0
        assert "gap" in result.lower()


class TestRefineNarrative:
    @pytest.mark.asyncio
    async def test_refine_narrative(self, narrative_generator):
        result = await narrative_generator.refine_narrative(
            existing_narrative="Our Scope 1 emissions were 10,200 tCO2e.",
            feedback="Add more context about reduction initiatives.",
        )
        assert len(result) > 0


class TestFallbackBehavior:
    @pytest.mark.asyncio
    async def test_fallback_for_executive_summary(self, narrative_generator):
        result = await narrative_generator._call_bedrock("Generate executive summary")
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_fallback_for_gap_analysis(self, narrative_generator):
        result = await narrative_generator._call_bedrock("Summarize gap analysis results")
        assert "gap" in result.lower()

    @pytest.mark.asyncio
    async def test_fallback_generic(self, narrative_generator):
        result = await narrative_generator._call_bedrock("Generate disclosure text")
        assert len(result) > 0
