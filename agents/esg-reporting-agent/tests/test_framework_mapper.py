"""Tests for framework mapping service (25+ tests)."""

import pytest
from app.services.framework_mapper import (
    FrameworkMapper, GRI_DISCLOSURES, TCFD_PILLARS, CSRD_ESRS,
    SASB_INDUSTRY_METRICS, METRIC_DISCLOSURE_MAP, CDP_SCORING_LEVELS,
)


class TestGRIMapping:
    def test_get_gri_disclosures(self, framework_mapper):
        disclosures = framework_mapper.get_gri_disclosures()
        assert "GRI 305-1" in disclosures
        assert "GRI 305-2" in disclosures
        assert len(disclosures) > 20

    def test_gri_305_1_is_required(self, framework_mapper):
        disclosures = framework_mapper.get_gri_disclosures()
        assert disclosures["GRI 305-1"]["required"] is True

    def test_gri_environmental_category(self, framework_mapper):
        disclosures = framework_mapper.get_gri_disclosures()
        assert disclosures["GRI 302-1"]["category"] == "environmental"

    def test_gri_social_category(self, framework_mapper):
        disclosures = framework_mapper.get_gri_disclosures()
        assert disclosures["GRI 401-1"]["category"] == "social"

    def test_map_scope1_to_gri(self, framework_mapper):
        mappings = framework_mapper.map_metric_to_frameworks("scope_1_emissions")
        gri = [m for m in mappings if m["framework"] == "gri"]
        assert any(m["disclosure"] == "GRI 305-1" for m in gri)

    def test_gri_coverage_with_metrics(self, framework_mapper, tech_company_metrics):
        coverage = framework_mapper.map_metrics_to_framework(tech_company_metrics, "gri")
        assert coverage.framework == "gri"
        assert coverage.total_disclosures > 0
        assert coverage.covered > 0
        assert 0 <= coverage.coverage_pct <= 100


class TestSASBMapping:
    def test_technology_metrics(self, framework_mapper):
        metrics = framework_mapper.get_sasb_metrics("technology")
        assert len(metrics) > 5
        assert any("data breach" in m["name"].lower() for m in metrics)

    def test_financial_services_metrics(self, framework_mapper):
        metrics = framework_mapper.get_sasb_metrics("financial_services")
        assert len(metrics) > 3

    def test_energy_metrics(self, framework_mapper):
        metrics = framework_mapper.get_sasb_metrics("energy")
        assert any("Scope 1" in m["name"] for m in metrics)

    def test_manufacturing_metrics(self, framework_mapper):
        metrics = framework_mapper.get_sasb_metrics("manufacturing")
        assert len(metrics) > 3

    def test_unknown_industry_empty(self, framework_mapper):
        metrics = framework_mapper.get_sasb_metrics("underwater_basket_weaving")
        assert len(metrics) == 0

    def test_sasb_coverage(self, framework_mapper, tech_company_metrics):
        coverage = framework_mapper.map_metrics_to_framework(tech_company_metrics, "sasb", "technology")
        assert coverage.total_disclosures > 0


class TestTCFDMapping:
    def test_four_pillars(self, framework_mapper):
        recs = framework_mapper.get_tcfd_recommendations()
        assert len(recs) == 4
        assert "Governance" in recs
        assert "Strategy" in recs
        assert "Risk Management" in recs
        assert "Metrics and Targets" in recs

    def test_eleven_recommendations(self, framework_mapper):
        recs = framework_mapper.get_tcfd_recommendations()
        total = sum(len(v) for v in recs.values())
        assert total == 11

    def test_all_tcfd_required(self, framework_mapper):
        recs = framework_mapper.get_tcfd_recommendations()
        for pillar, items in recs.items():
            for item in items:
                assert item["required"] is True

    def test_tcfd_coverage(self, framework_mapper, tech_company_metrics):
        coverage = framework_mapper.map_metrics_to_framework(tech_company_metrics, "tcfd")
        assert coverage.total_disclosures == 11

    def test_emissions_maps_to_tcfd_mt_b(self, framework_mapper):
        mappings = framework_mapper.map_metric_to_frameworks("scope_1_emissions")
        tcfd = [m for m in mappings if m["framework"] == "tcfd"]
        assert any(m["disclosure"] == "TCFD-MT-b" for m in tcfd)


class TestCDPMapping:
    def test_cdp_sections(self, framework_mapper):
        sections = framework_mapper.get_cdp_sections()
        assert len(sections) == 15

    def test_cdp_score_high_coverage(self, framework_mapper):
        score = framework_mapper.estimate_cdp_score(90, has_targets=True, has_verification=True, has_engagement=True)
        assert score in ("A", "A-")

    def test_cdp_score_low_coverage(self, framework_mapper):
        score = framework_mapper.estimate_cdp_score(20)
        assert score in ("D", "D-")

    def test_cdp_score_medium(self, framework_mapper):
        score = framework_mapper.estimate_cdp_score(60, has_targets=True)
        assert score in ("B", "B-", "C", "C-")

    def test_cdp_targets_boost(self, framework_mapper):
        without = framework_mapper.estimate_cdp_score(50)
        with_targets = framework_mapper.estimate_cdp_score(50, has_targets=True)
        cdp_levels = CDP_SCORING_LEVELS
        assert cdp_levels.index(with_targets) >= cdp_levels.index(without)


class TestCSRDMapping:
    def test_csrd_standards(self, framework_mapper):
        standards = framework_mapper.get_csrd_standards()
        assert "Cross-cutting" in standards
        assert "Environmental" in standards
        assert "Social" in standards
        assert "Governance" in standards

    def test_esrs_1_2_required(self, framework_mapper):
        standards = framework_mapper.get_csrd_standards()
        cross_cutting = standards["Cross-cutting"]
        assert all(s["required"] for s in cross_cutting)

    def test_csrd_environmental_count(self, framework_mapper):
        standards = framework_mapper.get_csrd_standards()
        assert len(standards["Environmental"]) == 5

    def test_csrd_coverage(self, framework_mapper, tech_company_metrics):
        coverage = framework_mapper.map_metrics_to_framework(tech_company_metrics, "csrd")
        assert coverage.total_disclosures > 0


class TestCrossFramework:
    def test_map_all_frameworks(self, framework_mapper, tech_company_metrics):
        results = framework_mapper.map_all_frameworks(tech_company_metrics)
        assert len(results) == 5
        for fw in ["gri", "sasb", "tcfd", "cdp", "csrd"]:
            assert fw in results

    def test_metric_maps_to_multiple_frameworks(self, framework_mapper):
        mappings = framework_mapper.map_metric_to_frameworks("scope_1_emissions")
        frameworks = {m["framework"] for m in mappings}
        assert len(frameworks) >= 3

    def test_suggest_metrics_for_disclosure(self, framework_mapper):
        suggestions = framework_mapper.suggest_metrics_for_disclosure("GRI 305-1")
        assert "scope_1_emissions" in suggestions

    def test_unknown_metric_empty_mapping(self, framework_mapper):
        mappings = framework_mapper.map_metric_to_frameworks("unicorn_sparkles")
        assert len(mappings) == 0

    def test_framework_requirements(self, framework_mapper):
        reqs = framework_mapper.get_framework_requirements("gri")
        assert len(reqs) > 0
        assert all("disclosure_id" in r for r in reqs)

    def test_unknown_framework_raises(self, framework_mapper):
        with pytest.raises(ValueError, match="Unknown framework"):
            framework_mapper.map_metrics_to_framework(["scope_1_emissions"], "xyzzy")
