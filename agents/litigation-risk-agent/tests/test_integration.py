"""Integration tests - 18 tests covering cross-service workflows end-to-end.

These tests exercise the full pipeline from risk assessment through damages,
settlement, reserves, and portfolio analytics, verifying that service outputs
chain together correctly.
"""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.risk_scorer import (
    score_case_risk, calibrate_score_for_case_type, compute_factor_sensitivity,
)
from app.services.damages_estimator import (
    estimate_full_damages, estimate_compensatory_damages, compute_expected_value,
)
from app.services.settlement_advisor import (
    compute_settlement_analysis, calculate_batna, calculate_zopa, nash_bargaining_solution,
)
from app.services.reserve_calculator import (
    compute_full_reserve, classify_probability, compute_aggregate_reserve,
)
from app.services.precedent_analyzer import (
    search_precedents, compute_outcome_statistics, analyze_trends,
)
from app.services.portfolio_analyzer import (
    CaseSnapshot, compute_portfolio_summary, compute_concentration_analysis,
)
from app.tools.model_scenarios import run_monte_carlo, compute_tornado_sensitivity
from app.tools.tool_registry import get_tool_definitions, dispatch_tool
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Shared fixtures and helpers
# ---------------------------------------------------------------------------

HIGH_RISK_FACTORS = {
    "legal_theory_strength": 8.0, "factual_support": 7.5, "adverse_evidence": 9.0,
    "comparative_fault": 3.0, "damages_quantum": 8.0, "damages_certainty": 7.0,
    "punitive_risk": 8.5, "fee_shifting": 6.0, "jurisdiction_favorability": 7.0,
    "judge_history": 6.5, "litigation_stage": 7.0, "class_certification_risk": 8.0,
    "publicity_risk": 7.5, "regulatory_exposure": 8.0, "precedent_risk": 7.0,
    "business_impact": 8.0,
}

LOW_RISK_FACTORS = {
    "legal_theory_strength": 3.0, "factual_support": 2.5, "adverse_evidence": 2.0,
    "comparative_fault": 7.0, "damages_quantum": 3.0, "damages_certainty": 2.0,
    "punitive_risk": 2.0, "fee_shifting": 2.0, "jurisdiction_favorability": 3.0,
    "judge_history": 3.0, "litigation_stage": 3.0, "class_certification_risk": 2.0,
    "publicity_risk": 2.0, "regulatory_exposure": 2.0, "precedent_risk": 3.0,
    "business_impact": 2.0,
}


def _make_snapshot(idx, case_type="employment", status="active", risk_score=60.0, exposure=500_000):
    return CaseSnapshot(
        id=f"case-{idx}",
        case_number=f"LIT-{idx:03d}",
        title=f"Test Case {idx}",
        case_type=case_type,
        status=status,
        jurisdiction_state="CA",
        business_unit="Legal",
        outside_counsel="Firm A",
        claimed_damages=exposure * 2,
        expected_exposure=exposure,
        reserve_amount=exposure * 0.6,
        risk_score=risk_score,
        risk_level="high" if risk_score > 50 else "low",
        filing_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
        closed_at=None,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestRiskToDamagesPipeline:
    """Verify that risk scoring feeds correctly into damages estimation."""

    def test_high_risk_score_yields_higher_expected_damages(self):
        """A high-risk assessment should produce a higher expected value of damages."""
        high = score_case_risk(HIGH_RISK_FACTORS)
        low = score_case_risk(LOW_RISK_FACTORS)

        # Use the risk scores as proxies for liability probability
        high_prob = min(high["overall_score"] / 100.0, 0.99)
        low_prob = min(low["overall_score"] / 100.0, 0.99)

        high_damages = estimate_full_damages(
            claimed_amount=5_000_000, claim_types=["contract"],
            liability_probability=high_prob,
        )
        low_damages = estimate_full_damages(
            claimed_amount=5_000_000, claim_types=["contract"],
            liability_probability=low_prob,
        )

        assert high_damages["expected_value"] > low_damages["expected_value"]

    def test_calibrated_employment_case_flows_into_damages(self):
        """Employment case calibration should propagate to the damages pipeline."""
        base = score_case_risk(HIGH_RISK_FACTORS)
        calibrated = calibrate_score_for_case_type(
            base["overall_score"], "employment", HIGH_RISK_FACTORS,
        )
        # Calibrated score should be >= base for high-risk employment
        assert calibrated >= base["overall_score"]

        prob = min(calibrated / 100.0, 0.99)
        damages = estimate_full_damages(
            claimed_amount=2_000_000, claim_types=["Title_VII"],
            liability_probability=prob,
        )
        assert damages["expected_value"] > 0
        assert damages["total"]["mid"] > 0

    def test_risk_recommendations_match_risk_level(self):
        """Critical risk should produce urgent recommendations."""
        result = score_case_risk(HIGH_RISK_FACTORS)
        assert result["risk_level"] in ("high", "critical")
        # Either should have actionable settlement or escalation language
        rec_text = " ".join(result["recommendations"]).lower()
        assert any(kw in rec_text for kw in ["settlement", "senior", "mediation", "urgent"])


class TestDamagesToSettlementPipeline:
    """Verify that damages outputs chain into settlement analysis correctly."""

    def test_damages_feed_settlement_analysis(self):
        """Damages midpoint should become the expected judgment for settlement."""
        damages = estimate_full_damages(
            claimed_amount=3_000_000, claim_types=["contract"],
            liability_probability=0.6,
        )

        settlement = compute_settlement_analysis(
            expected_judgment=damages["total"]["mid"],
            probability_of_liability=damages["liability_probability"],
            defense_costs=500_000,
            plaintiff_costs=400_000,
        )

        assert settlement["defendant_batna"] > 0
        assert settlement["plaintiff_batna"] >= 0
        assert "recommendation" in settlement
        assert settlement["recommended_range"]["low"] <= settlement["recommended_range"]["high"]

    def test_high_damages_produce_larger_settlement_range(self):
        """Higher damages should widen the settlement range."""
        small = estimate_full_damages(
            claimed_amount=500_000, claim_types=["contract"], liability_probability=0.5,
        )
        large = estimate_full_damages(
            claimed_amount=50_000_000, claim_types=["contract"], liability_probability=0.5,
        )

        settlement_small = compute_settlement_analysis(
            expected_judgment=small["total"]["mid"],
            probability_of_liability=0.5,
            defense_costs=200_000, plaintiff_costs=150_000,
        )
        settlement_large = compute_settlement_analysis(
            expected_judgment=large["total"]["mid"],
            probability_of_liability=0.5,
            defense_costs=200_000, plaintiff_costs=150_000,
        )

        assert settlement_large["defendant_batna"] > settlement_small["defendant_batna"]


class TestSettlementToReservePipeline:
    """Settlement and reserve calculations should be consistent."""

    def test_settlement_informs_reserve(self):
        """The settlement recommended range should bound the reserve accrual."""
        settlement = compute_settlement_analysis(
            expected_judgment=2_000_000, probability_of_liability=0.8,
            defense_costs=500_000, plaintiff_costs=400_000,
        )

        reserve = compute_full_reserve(
            case_title="Smith v. Corp",
            case_type="contract",
            damages_low=settlement["recommended_range"]["low"],
            damages_mid=(settlement["recommended_range"]["low"] + settlement["recommended_range"]["high"]) / 2,
            damages_high=settlement["recommended_range"]["high"],
            remaining_defense_costs=500_000,
            probability_of_loss=0.8,
            quarter="2025Q1",
        )

        # Classification should be probable at 0.8
        assert reserve["classification"] == "probable"
        assert reserve["accrued_amount"] > 0
        assert reserve["disclosure_required"] is True
        assert len(reserve["disclosure_text"]) > 0

    def test_low_probability_settlement_no_accrual(self):
        """A low-probability case should not require reserve accrual under ASC 450."""
        reserve = compute_full_reserve(
            case_title="Weak v. Corp",
            case_type="employment",
            damages_low=100_000, damages_mid=300_000, damages_high=500_000,
            remaining_defense_costs=50_000,
            probability_of_loss=0.1,
            quarter="2025Q1",
        )
        assert reserve["classification"] == "remote"
        assert reserve["accrued_amount"] == 0


class TestPrecedentIntegration:
    """Precedent search feeds into risk and damages workflows."""

    def test_precedent_statistics_inform_probability(self):
        """Outcome statistics from precedents can be used as liability probability."""
        precedents = search_precedents(
            case_type="employment", claim_types=["Title_VII"],
        )
        assert precedents
        stats = compute_outcome_statistics("employment", ["Title_VII"])

        # Use plaintiff win rate as liability probability
        plaintiff_rate = stats.get("plaintiff_win_rate", 0.5)
        assert 0.0 <= plaintiff_rate <= 1.0

        # Feed into damages
        damages = estimate_full_damages(
            claimed_amount=1_000_000, claim_types=["Title_VII"],
            liability_probability=plaintiff_rate,
        )
        assert damages["expected_value"] >= 0

    def test_precedent_trends_are_available(self):
        """Trend analysis returns structured era-based data."""
        trends = analyze_trends("employment", ["Title_VII"])
        assert isinstance(trends["periods"], list)


class TestMonteCarloIntegration:
    """Monte Carlo simulation integrates with risk and settlement data."""

    def test_mc_uses_damages_outputs(self):
        """Monte Carlo should accept damages estimator outputs as inputs."""
        damages = estimate_full_damages(
            claimed_amount=5_000_000, claim_types=["contract"],
            liability_probability=0.6,
        )

        mc = run_monte_carlo(
            liability_probability=0.6,
            damages_mean=damages["total"]["mid"],
            damages_std=damages["total"]["mid"] * 0.5,
            num_simulations=1000, seed=42,
        )

        assert mc["expected_value"] > 0
        assert mc["var_95"] > mc["median"]

    def test_tornado_sensitivity_matches_risk_factors(self):
        """Tornado sensitivity factors should cover the main inputs."""
        base = {
            "liability_probability": 0.5,
            "damages_mean": 1_000_000,
            "damages_std": 500_000,
            "duration_mean_months": 24.0,
        }
        ranges = {
            "liability_probability": (0.3, 0.7),
            "damages_mean": (500_000, 1_500_000),
        }
        result = compute_tornado_sensitivity(base, ranges, num_simulations=500, seed=42)
        factors = {r["factor"] for r in result}
        assert "liability_probability" in factors
        assert "damages_mean" in factors


class TestPortfolioIntegration:
    """Portfolio analytics aggregate individual case assessments."""

    def test_portfolio_from_mixed_cases(self):
        """Portfolio summary should correctly aggregate mixed case types."""
        cases = [
            _make_snapshot(1, case_type="employment", risk_score=70, exposure=500_000),
            _make_snapshot(2, case_type="patent", risk_score=40, exposure=2_000_000),
            _make_snapshot(3, case_type="contract", risk_score=60, exposure=300_000),
            _make_snapshot(4, case_type="employment", risk_score=80, exposure=800_000),
            _make_snapshot(5, case_type="securities", risk_score=55, exposure=5_000_000),
        ]

        summary = compute_portfolio_summary(cases)
        assert summary["total_cases"] == 5
        assert summary["total_expected_exposure"] > 0
        assert "employment" in summary["by_type"]

        concentration = compute_concentration_analysis(cases)
        assert concentration["dimension"] == "case_type"
        assert concentration["herfindahl_index"] > 0

    def test_aggregate_reserves_across_portfolio(self):
        """Aggregate reserve should exceed simple sum due to correlation."""
        individual_reserves = [
            {"reserve_low": 100_000, "reserve_mid": 200_000, "reserve_high": 400_000, "accrued_amount": 100_000},
            {"reserve_low": 200_000, "reserve_mid": 400_000, "reserve_high": 800_000, "accrued_amount": 200_000},
            {"reserve_low": 50_000, "reserve_mid": 100_000, "reserve_high": 200_000, "accrued_amount": 50_000},
        ]

        aggregate = compute_aggregate_reserve(individual_reserves, correlation_factor=0.2)
        # With positive correlation, adjusted total should exceed simple mid total
        simple_mid = sum(r["reserve_mid"] for r in individual_reserves)
        assert aggregate["adjusted_total"] > simple_mid
        assert aggregate["correlation_adjustment"] > 0


class TestToolDispatchIntegration:
    """Tool dispatch integrates with underlying services."""

    @pytest.mark.asyncio
    async def test_assess_then_estimate_damages(self):
        """Assess liability, then use score to estimate damages."""
        risk_result = await dispatch_tool("assess_liability", {
            "case_facts": "Employee terminated after filing safety complaint",
            "claim_types": ["retaliation", "wrongful_termination"],
            "case_type": "employment",
        })
        assert "overall_score" in risk_result
        assert risk_result["overall_score"] > 0

        prob = min(risk_result["overall_score"] / 100.0, 0.95)
        damages_result = await dispatch_tool("estimate_damages", {
            "claimed_amount": 2_000_000,
            "claim_types": ["contract"],
            "liability_probability": prob,
        })
        assert "total" in damages_result
        assert damages_result["expected_value"] > 0

    @pytest.mark.asyncio
    async def test_settlement_then_reserves(self):
        """Calculate settlement, then use range for reserve estimation."""
        settlement_result = await dispatch_tool("calculate_settlement", {
            "expected_judgment": 3_000_000,
            "probability_of_liability": 0.7,
            "defense_costs": 600_000,
        })
        assert "defendant_batna" in settlement_result

        reserve_result = await dispatch_tool("estimate_reserves", {
            "case_title": "Integration Test v. Corp",
            "damages_low": 500_000,
            "damages_mid": 1_500_000,
            "damages_high": 3_000_000,
            "probability_of_loss": 0.7,
        })
        assert reserve_result["classification"] in ("probable", "reasonably_possible", "possible")


class TestEndToEndCaseWorkflow:
    """Simulate a complete case lifecycle from intake to reserve booking."""

    @pytest.mark.asyncio
    async def test_full_case_lifecycle(self):
        """
        1. Score risk
        2. Estimate damages
        3. Search precedents
        4. Analyze settlement
        5. Run Monte Carlo
        6. Compute reserve
        """
        # Step 1: Risk scoring
        risk = score_case_risk(HIGH_RISK_FACTORS)
        assert risk["risk_level"] in ("high", "critical")
        prob = min(risk["overall_score"] / 100.0, 0.95)

        # Step 2: Damages estimation
        damages = estimate_full_damages(
            claimed_amount=10_000_000, claim_types=["antitrust"],
            liability_probability=prob, conduct_egregiousness=8.0,
        )
        assert damages["total"]["mid"] > 0
        judgment = damages["total"]["mid"]

        # Step 3: Precedent search
        precedents = search_precedents(case_type="antitrust", claim_types=["antitrust"])
        stats = compute_outcome_statistics("antitrust", ["antitrust"])
        assert "total_cases" in stats

        # Step 4: Settlement analysis
        settlement = compute_settlement_analysis(
            expected_judgment=judgment,
            probability_of_liability=prob,
            defense_costs=1_000_000,
            plaintiff_costs=800_000,
            complexity="complex",
        )
        assert "recommendation" in settlement

        # Step 5: Monte Carlo
        mc = run_monte_carlo(
            liability_probability=prob,
            damages_mean=judgment,
            damages_std=judgment * 0.5,
            num_simulations=1000, seed=42,
        )
        assert mc["expected_value"] > 0

        # Step 6: Reserve
        reserve = compute_full_reserve(
            case_title="DOJ v. MegaCorp Antitrust",
            case_type="antitrust",
            damages_low=damages["total"]["low"],
            damages_mid=damages["total"]["mid"],
            damages_high=damages["total"]["high"],
            remaining_defense_costs=1_000_000,
            probability_of_loss=prob,
            quarter="2025Q2",
            standard="ASC 450",
        )
        # prob is 0.71 here; ASC 450 "probable" starts at 75%, so the loss is reasonably possible:
        # disclosed, not accrued
        assert prob < 0.75
        assert reserve["classification"] == "reasonably_possible"
        assert reserve["accrued_amount"] == 0
        assert reserve["disclosure_required"] is True
        assert "ASC 450" in reserve["disclosure_text"]
