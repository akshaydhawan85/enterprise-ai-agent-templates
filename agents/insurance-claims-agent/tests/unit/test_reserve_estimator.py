"""
Tests for the reserve estimation engine.
"""

import pytest
from decimal import Decimal

from analysis.reserve_estimator import (
    estimate_case_reserve,
    estimate_ibnr,
    apply_loss_development,
    estimate_reserves,
    _get_loss_development_factor,
    CASE_RESERVE_BY_SEVERITY,
    IBNR_FACTORS,
)


class TestCaseReserve:
    def test_minor_injury(self):
        result = estimate_case_reserve(injury_severity=1)
        total = Decimal(result["total_case_reserve"])
        assert total > 0
        assert result["severity_label"] == "Minor"

    def test_moderate_injury(self):
        result = estimate_case_reserve(injury_severity=2, medical_costs_to_date=Decimal("5000"))
        total = Decimal(result["total_case_reserve"])
        assert total > Decimal("10000")

    def test_severe_injury(self):
        result = estimate_case_reserve(
            injury_severity=4,
            medical_costs_to_date=Decimal("50000"),
            lost_wages_to_date=Decimal("20000"),
        )
        total = Decimal(result["total_case_reserve"])
        assert total > Decimal("100000")
        assert result["severity_label"] == "Severe"

    def test_catastrophic_injury(self):
        result = estimate_case_reserve(injury_severity=5)
        total = Decimal(result["total_case_reserve"])
        assert total > Decimal("500000")

    def test_with_property_damage(self):
        result = estimate_case_reserve(
            injury_severity=2,
            property_damage=Decimal("10000"),
        )
        total = Decimal(result["total_case_reserve"])
        prop_reserve = Decimal(result["property_reserve"])
        assert prop_reserve == Decimal("11000")  # 10% buffer

    def test_severity_clamped(self):
        result_low = estimate_case_reserve(injury_severity=0)
        assert result_low["severity_level"] == 1

        result_high = estimate_case_reserve(injury_severity=10)
        assert result_high["severity_level"] == 5

    def test_pain_suffering_multiplier_scales(self):
        mild = estimate_case_reserve(injury_severity=1)
        severe = estimate_case_reserve(injury_severity=4)
        assert Decimal(mild["pain_suffering_multiplier"]) < Decimal(severe["pain_suffering_multiplier"])


class TestIBNR:
    def test_auto_collision_ibnr(self):
        result = estimate_ibnr(claim_type="auto_collision", case_reserve=Decimal("50000"))
        ibnr = Decimal(result["ibnr_amount"])
        assert ibnr == Decimal("50000") * Decimal(str(IBNR_FACTORS["auto_collision"]))

    def test_workers_comp_higher_ibnr(self):
        auto_result = estimate_ibnr(claim_type="auto_collision", case_reserve=Decimal("100000"))
        wc_result = estimate_ibnr(claim_type="workers_compensation", case_reserve=Decimal("100000"))
        assert Decimal(wc_result["ibnr_amount"]) > Decimal(auto_result["ibnr_amount"])

    def test_unknown_claim_type_default(self):
        result = estimate_ibnr(claim_type="unknown_type", case_reserve=Decimal("50000"))
        assert Decimal(result["ibnr_amount"]) > 0


class TestLossDevelopment:
    def test_early_maturity_high_ldf(self):
        ldf = _get_loss_development_factor("auto_collision", 3)
        assert ldf >= 1.0

    def test_late_maturity_low_ldf(self):
        ldf = _get_loss_development_factor("auto_collision", 48)
        assert ldf <= 1.01

    def test_interpolation(self):
        ldf_6 = _get_loss_development_factor("auto_collision", 6)
        ldf_12 = _get_loss_development_factor("auto_collision", 12)
        ldf_9 = _get_loss_development_factor("auto_collision", 9)
        assert ldf_12 <= ldf_9 <= ldf_6

    def test_apply_loss_development(self):
        result = apply_loss_development(
            claim_type="auto_collision",
            current_incurred=Decimal("50000"),
            months_since_loss=6,
        )
        projected = Decimal(result["projected_ultimate"])
        assert projected >= Decimal("50000")
        assert Decimal(result["additional_reserve"]) >= 0

    def test_bodily_injury_higher_ldf(self):
        auto_ldf = _get_loss_development_factor("auto_collision", 6)
        bi_ldf = _get_loss_development_factor("bodily_injury", 6)
        assert bi_ldf > auto_ldf


class TestFullReserveEstimation:
    @pytest.mark.asyncio
    async def test_basic_estimation(self):
        result = await estimate_reserves(
            claim_type="auto_collision",
            injury_severity=2,
            months_since_loss=3,
        )
        assert Decimal(result["total_reserve"]) > 0
        assert len(result["reserves"]) == 3
        assert result["adequacy_rating"] in ["preliminary", "developing", "adequate", "under_review"]

    @pytest.mark.asyncio
    async def test_with_known_costs(self):
        result = await estimate_reserves(
            claim_type="bodily_injury",
            injury_severity=3,
            medical_costs_to_date=Decimal("25000"),
            lost_wages_to_date=Decimal("10000"),
            months_since_loss=6,
        )
        total = Decimal(result["total_reserve"])
        assert total > Decimal("25000")

    @pytest.mark.asyncio
    async def test_property_only(self):
        result = await estimate_reserves(
            claim_type="property_damage",
            injury_severity=1,
            property_damage=Decimal("15000"),
            months_since_loss=2,
        )
        assert Decimal(result["total_reserve"]) > 0

    @pytest.mark.asyncio
    async def test_reserve_components_add_up(self):
        result = await estimate_reserves(
            claim_type="auto_collision",
            injury_severity=3,
            months_since_loss=6,
        )
        component_total = sum(Decimal(r["amount"]) for r in result["reserves"])
        assert abs(component_total - Decimal(result["total_reserve"])) < Decimal("1.00")

    @pytest.mark.asyncio
    async def test_adequacy_preliminary_at_zero_months(self):
        result = await estimate_reserves(
            claim_type="auto_collision",
            injury_severity=2,
            months_since_loss=0,
        )
        assert result["adequacy_rating"] == "preliminary"

    @pytest.mark.asyncio
    async def test_severe_injury_developing(self):
        result = await estimate_reserves(
            claim_type="bodily_injury",
            injury_severity=4,
            months_since_loss=3,
        )
        assert result["adequacy_rating"] == "developing"
