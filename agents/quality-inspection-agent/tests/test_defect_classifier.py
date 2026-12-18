"""Tests for defect classification engine (25+ tests)."""

import pytest
from app.services.defect_classifier import (
    classify_defect, classify_severity_from_measurements,
    get_defect_by_code, list_defect_codes, get_severity_criteria,
    Industry, Severity, DEFECT_TAXONOMY,
)


class TestClassifyDefect:
    def test_classify_solder_bridge(self):
        r = classify_defect("solder bridge between pins", Industry.ELECTRONICS)
        assert r.defect_code == "ELEC-SLD-001"
        assert r.severity == Severity.CRITICAL
        assert r.category == "solder"

    def test_classify_cold_joint(self):
        r = classify_defect("cold solder joint on U5 pin 3", Industry.ELECTRONICS)
        assert r.defect_code == "ELEC-SLD-002"
        assert r.severity == Severity.MAJOR

    def test_classify_tombstone(self):
        r = classify_defect("component tombstone on C12", Industry.ELECTRONICS)
        assert r.defect_code == "ELEC-SLD-003"
        assert r.severity == Severity.CRITICAL

    def test_classify_missing_component(self):
        r = classify_defect("missing component at R24 location", Industry.ELECTRONICS)
        assert r.defect_code == "ELEC-CMP-002"

    def test_classify_wrong_component(self):
        r = classify_defect("wrong part value on C5, expected 100nF", Industry.ELECTRONICS)
        assert r.defect_code == "ELEC-CMP-001"

    def test_classify_scratch_mechanical(self):
        r = classify_defect("scratch on machined surface", Industry.MECHANICAL)
        assert r.defect_code == "MECH-SRF-001"
        assert r.severity == Severity.MINOR

    def test_classify_crack_mechanical(self):
        r = classify_defect("crack found on casting surface", Industry.MECHANICAL)
        assert r.defect_code == "MECH-SRF-004"
        assert r.severity == Severity.CRITICAL

    def test_classify_porosity_mechanical(self):
        r = classify_defect("porosity defect in weld area", Industry.MECHANICAL)
        assert r.defect_code == "MECH-SRF-003"

    def test_classify_oversize_dimensional(self):
        r = classify_defect("bore diameter oversize by 0.05mm", Industry.MECHANICAL)
        assert r.defect_code == "MECH-DIM-001"

    def test_classify_undersize_dimensional(self):
        r = classify_defect("shaft diameter too small, under tolerance", Industry.MECHANICAL)
        assert r.defect_code == "MECH-DIM-002"

    def test_classify_delamination(self):
        r = classify_defect("delamination between composite layers", Industry.MECHANICAL)
        assert r.defect_code == "MECH-STR-002"
        assert r.severity == Severity.CRITICAL

    def test_classify_orange_peel_automotive(self):
        r = classify_defect("orange peel texture on fender", Industry.AUTOMOTIVE)
        assert r.defect_code == "AUTO-PNT-001"
        assert r.severity == Severity.MINOR

    def test_classify_paint_run_automotive(self):
        r = classify_defect("paint run on door panel", Industry.AUTOMOTIVE)
        assert r.defect_code == "AUTO-PNT-002"

    def test_classify_weld_undercut(self):
        r = classify_defect("undercut along weld toe", Industry.AUTOMOTIVE)
        assert r.defect_code == "AUTO-WLD-001"

    def test_classify_incomplete_fusion(self):
        r = classify_defect("incomplete fusion in butt weld joint", Industry.AUTOMOTIVE)
        assert r.defect_code == "AUTO-WLD-003"
        assert r.severity == Severity.CRITICAL

    def test_classify_particulate_pharma(self):
        r = classify_defect("particulate contamination in vial", Industry.PHARMACEUTICAL)
        assert r.defect_code == "PHRM-PRT-001"
        assert r.severity == Severity.CRITICAL

    def test_classify_weight_variation_pharma(self):
        r = classify_defect("tablet weight variation exceeded spec", Industry.PHARMACEUTICAL)
        assert r.defect_code == "PHRM-WGT-001"

    def test_classify_dissolution_failure(self):
        r = classify_defect("dissolution failure in batch 42", Industry.PHARMACEUTICAL)
        assert r.defect_code == "PHRM-DSL-001"

    def test_classify_potency_pharma(self):
        r = classify_defect("potency assay out of spec", Industry.PHARMACEUTICAL)
        assert r.defect_code == "PHRM-POT-001"

    def test_classify_unknown_defect(self):
        r = classify_defect("completely unrelated text about cats", Industry.GENERAL)
        assert r.defect_code == "GEN-UNK-001"
        assert r.confidence < 0.5

    def test_classify_general_industry(self):
        r = classify_defect("solder bridge", Industry.GENERAL)
        assert "SLD" in r.defect_code

    def test_classify_string_industry(self):
        r = classify_defect("crack on surface", "mechanical")
        assert r.industry == Industry.MECHANICAL

    def test_classify_invalid_industry_falls_back(self):
        r = classify_defect("crack on surface", "nonexistent")
        # Should fall back to general
        assert r is not None

    def test_severity_escalation_with_measurements(self):
        r = classify_defect("scratch on surface", Industry.MECHANICAL,
                           measurements={"actual": 10.5, "usl": 10.02, "lsl": 9.98})
        # Large deviation should escalate severity
        assert r.severity in (Severity.CRITICAL, Severity.MAJOR)

    def test_severity_safety_critical_context(self):
        r = classify_defect("scratch on surface", Industry.MECHANICAL,
                           context={"safety_critical": True})
        assert r.severity == Severity.CRITICAL

    def test_severity_customer_reported_escalation(self):
        r = classify_defect("minor dent on housing", Industry.MECHANICAL,
                           context={"customer_reported": True})
        # Minor with customer_reported should become major
        assert r.severity in (Severity.MAJOR, Severity.CRITICAL)

    def test_recommended_actions_critical(self):
        r = classify_defect("crack in structural member", Industry.MECHANICAL)
        assert any("quarantine" in a.lower() or "stop" in a.lower() for a in r.recommended_actions)

    def test_recommended_actions_minor(self):
        r = classify_defect("scratch on surface", Industry.MECHANICAL)
        assert any("document" in a.lower() for a in r.recommended_actions)

    def test_confidence_range(self):
        r = classify_defect("solder bridge", Industry.ELECTRONICS)
        assert 0.0 <= r.confidence <= 1.0


class TestSeverityFromMeasurements:
    def test_in_spec_observation(self):
        s = classify_severity_from_measurements(10.0, 10.0, 10.02, 9.98)
        assert s == Severity.OBSERVATION

    # Bands are the overshoot as a share of the tolerance range (0.04 here):
    # up to 20% minor, over 20% major, over 50% critical

    def test_slight_out_of_spec_minor(self):
        s = classify_severity_from_measurements(10.025, 10.0, 10.02, 9.98)  # 12.5% over
        assert s == Severity.MINOR

    def test_moderate_out_of_spec_major(self):
        s = classify_severity_from_measurements(10.03, 10.0, 10.02, 9.98)  # 25% over
        assert s == Severity.MAJOR

    def test_far_out_of_spec_critical(self):
        s = classify_severity_from_measurements(10.05, 10.0, 10.02, 9.98)  # 75% over
        assert s == Severity.CRITICAL

    def test_severe_out_of_spec_critical(self):
        s = classify_severity_from_measurements(10.10, 10.0, 10.02, 9.98)
        assert s == Severity.CRITICAL

    def test_below_lsl(self):
        s = classify_severity_from_measurements(9.90, 10.0, 10.02, 9.98)
        assert s == Severity.CRITICAL


class TestDefectCodeLookup:
    def test_get_valid_code(self):
        d = get_defect_by_code("ELEC-SLD-001")
        assert d is not None
        assert d.name == "Solder Bridge"

    def test_get_invalid_code(self):
        d = get_defect_by_code("NONEXISTENT-001")
        assert d is None

    def test_list_all_codes(self):
        codes = list_defect_codes()
        assert len(codes) > 20

    def test_list_codes_by_industry(self):
        codes = list_defect_codes(Industry.ELECTRONICS)
        assert all(c["industry"] == "electronics" for c in codes)

    def test_list_codes_string_industry(self):
        codes = list_defect_codes("automotive")
        assert len(codes) > 0

    def test_severity_criteria(self):
        criteria = get_severity_criteria()
        assert "critical" in criteria
        assert "major" in criteria
        assert "description" in criteria["critical"]

    def test_taxonomy_has_keywords(self):
        for d in DEFECT_TAXONOMY:
            assert len(d.keywords) > 0, f"Defect {d.code} has no keywords"

    def test_taxonomy_has_root_causes(self):
        for d in DEFECT_TAXONOMY:
            assert len(d.root_cause_categories) > 0, f"Defect {d.code} has no root causes"
