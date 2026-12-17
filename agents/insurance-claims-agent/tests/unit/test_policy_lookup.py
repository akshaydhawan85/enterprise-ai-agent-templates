"""
Tests for policy verification and coverage lookups.
"""

import pytest
from decimal import Decimal

from integrations.policy_lookup import (
    PolicyVerificationResult,
    check_exclusion_applicability,
    calculate_net_coverage,
    CLAIM_TYPE_TO_COVERAGE,
)


class TestCoverageMapping:
    def test_auto_collision_coverage(self):
        keys = CLAIM_TYPE_TO_COVERAGE["auto_collision"]
        assert "collision" in keys

    def test_bodily_injury_coverage(self):
        keys = CLAIM_TYPE_TO_COVERAGE["bodily_injury"]
        assert "bodily_injury_per_person" in keys
        assert "bodily_injury_per_accident" in keys

    def test_homeowners_coverage(self):
        keys = CLAIM_TYPE_TO_COVERAGE["homeowners"]
        assert "dwelling" in keys
        assert "personal_property" in keys

    def test_all_claim_types_mapped(self):
        expected = [
            "auto_collision", "auto_comprehensive", "auto_liability",
            "property_damage", "bodily_injury", "personal_injury_protection",
            "uninsured_motorist", "homeowners", "renters",
            "commercial_property", "workers_compensation", "general_liability",
        ]
        for ct in expected:
            assert ct in CLAIM_TYPE_TO_COVERAGE


class TestExclusionCheck:
    def test_racing_exclusion(self):
        applicable = check_exclusion_applicability(
            ["racing", "commercial_use"],
            "Accident occurred during a drag racing event",
        )
        assert "racing" in applicable

    def test_commercial_use_exclusion(self):
        applicable = check_exclusion_applicability(
            ["commercial_use", "racing"],
            "Vehicle was being used for Uber deliveries at the time",
        )
        assert "commercial_use" in applicable

    def test_no_applicable_exclusions(self):
        applicable = check_exclusion_applicability(
            ["racing", "commercial_use", "intentional_damage"],
            "Normal commute accident on highway",
        )
        assert len(applicable) == 0

    def test_flood_exclusion(self):
        applicable = check_exclusion_applicability(
            ["flood", "earthquake"],
            "Damage caused by flood waters rising in the basement",
        )
        assert "flood" in applicable

    def test_multiple_exclusions(self):
        applicable = check_exclusion_applicability(
            ["intentional_damage", "commercial_use"],
            "Intentional damage caused during commercial delivery",
        )
        assert len(applicable) == 2


class TestNetCoverageCalculation:
    def test_basic_calculation(self):
        result = calculate_net_coverage(
            applicable_coverage={"collision": Decimal("50000")},
            applicable_deductibles={"collision": Decimal("500")},
            estimated_amount=Decimal("15000"),
        )
        assert Decimal(result["net_payable"]) == Decimal("14500")

    def test_capped_at_coverage_limit(self):
        result = calculate_net_coverage(
            applicable_coverage={"collision": Decimal("20000")},
            applicable_deductibles={"collision": Decimal("500")},
            estimated_amount=Decimal("50000"),
        )
        assert Decimal(result["net_payable"]) == Decimal("19500")

    def test_no_deductible(self):
        result = calculate_net_coverage(
            applicable_coverage={"collision": Decimal("50000")},
            applicable_deductibles={},
            estimated_amount=Decimal("15000"),
        )
        assert Decimal(result["net_payable"]) == Decimal("15000")

    def test_coverage_utilization(self):
        result = calculate_net_coverage(
            applicable_coverage={"collision": Decimal("50000")},
            applicable_deductibles={},
            estimated_amount=Decimal("25000"),
        )
        assert Decimal(result["coverage_utilization"]) == Decimal("50.00")

    def test_zero_coverage(self):
        result = calculate_net_coverage(
            applicable_coverage={"collision": Decimal("0")},
            applicable_deductibles={},
            estimated_amount=Decimal("10000"),
        )
        assert Decimal(result["net_payable"]) == Decimal("0")


class TestPolicyVerificationResult:
    def test_valid_result_to_dict(self):
        result = PolicyVerificationResult(
            valid=True,
            policy_number="POL-001",
            holder_name="John Smith",
            is_active=True,
            applicable_coverage={"collision": Decimal("50000")},
        )
        d = result.to_dict()
        assert d["valid"]
        assert d["policy_number"] == "POL-001"
        assert "50000" in d["applicable_coverage"]["collision"]

    def test_invalid_result(self):
        result = PolicyVerificationResult(
            valid=False,
            issues=["Policy not found"],
        )
        d = result.to_dict()
        assert not d["valid"]
        assert len(d["issues"]) == 1
