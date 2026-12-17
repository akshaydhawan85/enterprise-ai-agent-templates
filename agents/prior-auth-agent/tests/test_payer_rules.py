"""Tests for the payer rules engine."""

import pytest
from integrations.payer_rules import payer_rules_engine
from models.schemas import ServiceType


class TestPayerRulesList:
    def test_get_all_payers(self):
        payers = payer_rules_engine.get_all_payers()
        assert len(payers) >= 4
        payer_ids = [p["payer_id"] for p in payers]
        assert "unitedhealth" in payer_ids
        assert "aetna" in payer_ids
        assert "cigna" in payer_ids
        assert "bluecross" in payer_ids

    def test_payer_has_rule_count(self):
        payers = payer_rules_engine.get_all_payers()
        for p in payers:
            assert "rule_count" in p
            assert p["rule_count"] >= 1


class TestGetPayerRules:
    def test_get_unitedhealth_rules(self):
        rules = payer_rules_engine.get_payer_rules("unitedhealth")
        assert len(rules) >= 2
        for rule in rules:
            assert rule.payer_id == "unitedhealth"

    def test_get_aetna_rules(self):
        rules = payer_rules_engine.get_payer_rules("aetna")
        assert len(rules) >= 1

    def test_get_unknown_payer(self):
        rules = payer_rules_engine.get_payer_rules("nonexistent")
        assert len(rules) == 0

    def test_rules_have_criteria(self):
        rules = payer_rules_engine.get_payer_rules("bluecross")
        for rule in rules:
            assert rule.medical_necessity_criteria
            assert rule.documentation_required


class TestFindMatchingRules:
    def test_match_by_cpt(self):
        rules = payer_rules_engine.find_matching_rules(
            payer_id="unitedhealth",
            cpt_codes=["27447"],
        )
        assert len(rules) >= 1
        assert "27447" in rules[0].cpt_codes

    def test_match_by_icd10(self):
        rules = payer_rules_engine.find_matching_rules(
            payer_id="aetna",
            icd10_codes=["C34.11"],
        )
        assert len(rules) >= 1

    def test_match_by_service_type(self):
        rules = payer_rules_engine.find_matching_rules(
            payer_id="cigna",
            service_type="imaging",
        )
        assert len(rules) >= 1

    def test_no_match(self):
        rules = payer_rules_engine.find_matching_rules(
            payer_id="unitedhealth",
            cpt_codes=["99999"],
        )
        assert len(rules) == 0


class TestGetRuleById:
    def test_get_existing_rule(self):
        rule = payer_rules_engine.get_rule_by_id("UHC-RULE-001")
        assert rule is not None
        assert rule.payer_id == "unitedhealth"
        assert rule.step_therapy_required is True

    def test_get_nonexistent_rule(self):
        rule = payer_rules_engine.get_rule_by_id("NONEXISTENT")
        assert rule is None


class TestRuleStepTherapy:
    def test_uhc_knee_step_therapy(self):
        rule = payer_rules_engine.get_rule_by_id("UHC-RULE-001")
        assert rule.step_therapy_required is True
        assert len(rule.step_therapy_drugs) >= 3
        assert "Acetaminophen" in rule.step_therapy_drugs

    def test_aetna_oncology_no_step_therapy(self):
        rule = payer_rules_engine.get_rule_by_id("AET-RULE-001")
        assert rule.step_therapy_required is False


class TestRuleRestrictions:
    def test_age_restriction(self):
        rule = payer_rules_engine.get_rule_by_id("AET-RULE-002")
        assert rule.age_min == 18

    def test_gender_restriction(self):
        rule = payer_rules_engine.get_rule_by_id("AET-RULE-002")
        assert rule.gender_restriction == "female"

    def test_quantity_limit(self):
        rule = payer_rules_engine.get_rule_by_id("UHC-RULE-002")
        assert rule.quantity_limit == 4
        assert rule.quantity_period_days == 28
