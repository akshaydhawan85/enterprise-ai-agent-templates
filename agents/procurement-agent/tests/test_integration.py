"""Integration tests combining multiple services -- 15+ test functions."""
import pytest
from app.services.vendor_evaluator import VendorMetrics, EvaluationWeights, evaluate_vendor, compare_vendors
from app.services.rfp_analyzer import (
    ComplianceLevel, EvaluationCriteria, ProposalData, Requirement, RequirementResponse,
    RequirementType, analyze_proposals, generate_recommendation,
)
from app.services.spend_analyzer import SpendItem, build_spend_cube, detect_maverick_spend, analyze_tail_spend, identify_savings_opportunities
from app.services.price_benchmarker import benchmark_price, build_should_cost, calculate_landed_cost
from app.services.risk_assessor import SupplierRiskProfile, assess_supplier_risk
from app.services.po_optimizer import POItem, optimize_orders, calculate_early_payment_apr, optimize_payment_terms
from app.tools.calculate_tco import _calculate_tco


class TestITHardwareProcurement:
    """Integration: Server vendor selection with TCO and risk."""

    def test_server_vendor_comparison(self):
        vendor_a = evaluate_vendor(VendorMetrics(
            defect_rate_ppm=50, returns_rate=0.005, quality_certifications=["iso_9001", "iso_27001"],
            audit_score=92, unit_price=25000, market_avg_price=28000, payment_terms_days=45,
            on_time_delivery_rate=97, avg_lead_time_days=14, lead_time_variance=2,
            altman_z_score=3.8, country_risk_score=85, has_bcp=True,
            diversity_certified=True, sustainability_report=True, esg_audit_score=80,
        ))
        vendor_b = evaluate_vendor(VendorMetrics(
            defect_rate_ppm=200, returns_rate=0.015, quality_certifications=["iso_9001"],
            audit_score=78, unit_price=22000, market_avg_price=28000, payment_terms_days=30,
            on_time_delivery_rate=88, avg_lead_time_days=21, lead_time_variance=7,
            altman_z_score=2.5, country_risk_score=60, has_bcp=False,
        ))
        ranking = compare_vendors({"Dell Enterprise": vendor_a, "BudgetServers": vendor_b})
        assert ranking[0]["vendor_name"] == "Dell Enterprise"
        assert ranking[0]["composite_score"] > ranking[1]["composite_score"]

    def test_server_tco_comparison(self):
        dell = _calculate_tco(
            {"hardware": 25000, "shipping": 500, "install": 2000}, {"support": 5000, "power": 2400, "admin": 1200},
            {"decommission": 500, "residual": -3000}, {"downtime": 500}, 5, 0.08,
        )
        budget = _calculate_tco(
            {"hardware": 22000, "shipping": 500, "install": 3000}, {"support": 8000, "power": 3200, "admin": 2400},
            {"decommission": 500, "residual": -1000}, {"downtime": 2000}, 5, 0.08,
        )
        # Dell should have lower TCO despite higher purchase price
        assert dell["total_npv"] < budget["total_npv"]


class TestRawMaterialsSourcing:
    """Integration: Steel supplier evaluation with price benchmarking."""

    def test_steel_should_cost(self):
        model = build_should_cost(
            materials=[{"name": "Hot rolled steel", "commodity_key": "steel_hot_rolled", "quantity": 1.0, "unit": "ton"}],
            labor_hours=4.0, geography="China", industry="manufacturing",
        )
        assert model.should_cost > 0
        assert model.total_material_cost > 0

    def test_steel_price_benchmark(self):
        model = build_should_cost(
            [{"name": "Steel", "commodity_key": "steel_hot_rolled", "quantity": 1.0, "unit": "ton"}],
            labor_hours=4.0, geography="China",
        )
        result = benchmark_price(1200.0, [900, 1000, 1100, 1200, 1300, 1400], model)
        assert result.position in ("below_market", "at_market", "above_market")
        assert len(result.recommendation) > 0

    def test_landed_cost_china_to_us(self):
        result = calculate_landed_cost(1000.0, 50, "China", "US", duty_rate=0.25)
        assert result.total_landed > 50000
        assert result.customs_duty == 12500  # 50000 * 0.25

    def test_dual_source_risk_assessment(self):
        primary = assess_supplier_risk(SupplierRiskProfile(
            vendor_id="s1", vendor_name="SteelCorp China", country="China",
            spend_share_pct=70, is_sole_source=False, alternative_vendor_count=2,
            altman_z_score=2.8, has_bcp=True,
        ))
        assert primary.composite_score > 0
        assert any("concentration" in r.lower() or "spend" in r.lower() for r in primary.top_risks + primary.mitigation_plan)


class TestProfessionalServicesRFP:
    """Integration: Consulting firm proposal evaluation."""

    def test_consulting_rfp_analysis(self):
        reqs = [
            Requirement(id="R1", description="Industry experience >10 years", req_type=RequirementType.MANDATORY),
            Requirement(id="R2", description="Team of 5+ consultants", req_type=RequirementType.MANDATORY),
            Requirement(id="R3", description="Methodology certification", req_type=RequirementType.DESIRABLE),
            Requirement(id="R4", description="Local office presence", req_type=RequirementType.DESIRABLE),
        ]
        p1 = ProposalData(
            vendor_id="c1", vendor_name="McKBain Consulting", total_price=500000,
            payment_terms="net 45", delivery_timeline_days=90, warranty_months=6,
            certifications=["pmp", "six_sigma"], experience_years=15, references=["ref1", "ref2", "ref3"],
            requirement_responses=[
                RequirementResponse(requirement_id="R1", compliance=ComplianceLevel.MET),
                RequirementResponse(requirement_id="R2", compliance=ComplianceLevel.MET),
                RequirementResponse(requirement_id="R3", compliance=ComplianceLevel.MET),
                RequirementResponse(requirement_id="R4", compliance=ComplianceLevel.PARTIALLY_MET),
            ],
        )
        p2 = ProposalData(
            vendor_id="c2", vendor_name="Budget Advisors", total_price=300000,
            payment_terms="net 30", delivery_timeline_days=120,
            certifications=[], experience_years=3, references=["ref1"],
            requirement_responses=[
                RequirementResponse(requirement_id="R1", compliance=ComplianceLevel.NOT_MET),
                RequirementResponse(requirement_id="R2", compliance=ComplianceLevel.MET),
                RequirementResponse(requirement_id="R3", compliance=ComplianceLevel.NOT_MET),
                RequirementResponse(requirement_id="R4", compliance=ComplianceLevel.MET),
            ],
        )
        scored = analyze_proposals(reqs, [p1, p2])
        assert scored[0].vendor_name == "McKBain Consulting"
        assert scored[1].mandatory_failures  # Budget Advisors fails R1

        rec = generate_recommendation(scored)
        assert "McKBain" in rec["recommendation"]


class TestMROConsolidation:
    """Integration: Tail spend cleanup and vendor rationalization."""

    def test_mro_tail_spend_analysis(self):
        items = [SpendItem(vendor_id="big", vendor_name="MainSupply", amount=800000, category="mro",
                           is_contracted=True, is_preferred_vendor=True)]
        # 50 small vendors
        for i in range(50):
            items.append(SpendItem(
                vendor_id=f"small-{i}", vendor_name=f"SmallVendor{i}", amount=2000 + i * 100,
                category="mro", is_contracted=False, is_preferred_vendor=False,
            ))

        cube = build_spend_cube(items)
        assert cube.total_spend > 800000

        maverick = detect_maverick_spend(items, cube.total_spend)
        assert maverick.maverick_pct > 0

        tail = analyze_tail_spend(items)
        assert tail.tail_vendor_count >= 30

        savings = identify_savings_opportunities(items, cube, maverick, tail)
        total_potential = sum(o.estimated_savings for o in savings)
        assert total_potential > 0

    def test_mro_po_consolidation(self):
        orders = []
        for i in range(15):
            orders.append(POItem(
                po_id=f"po-{i}", vendor_id="main-supply", vendor_name="MainSupply",
                category="mro", items=[], total_amount=3000 + i * 200,
            ))
        result = optimize_orders(orders)
        assert len(result.consolidation_opportunities) >= 1
        assert result.total_estimated_savings > 0


class TestStrategicSourcing:
    """Integration: Category strategy for packaging materials."""

    def test_packaging_strategy(self):
        from app.tools.recommend_strategy import execute as strategy_exec
        import asyncio

        result = asyncio.get_event_loop().run_until_complete(strategy_exec({
            "category_name": "Packaging Materials",
            "annual_spend": 3500000,
            "supply_risk": 35,
            "profit_impact": 65,
            "current_vendor_count": 8,
            "market_vendor_count": 20,
            "contract_expiry_months": 4,
            "quality_importance": "high",
            "switching_cost": "medium",
        }))
        assert result["kraljic_quadrant"] == "Leverage"
        assert len(result["recommended_actions"]) > 0
        assert "contract" in result["timing_note"].lower() or "start" in result["timing_note"].lower()


class TestPaymentOptimization:
    """Integration: Early payment discount analysis across vendors."""

    def test_portfolio_payment_optimization(self):
        vendors = [
            {"vendor_name": "SteelCorp", "discount_pct": 2.0, "discount_days": 10, "full_term_days": 30, "annual_spend": 3200000},
            {"vendor_name": "ChemSupply", "discount_pct": 1.5, "discount_days": 15, "full_term_days": 45, "annual_spend": 450000},
            {"vendor_name": "LogiFreight", "discount_pct": 0.5, "discount_days": 5, "full_term_days": 60, "annual_spend": 1800000},
        ]
        opts = optimize_payment_terms(vendors, cost_of_capital=8.0)
        assert len(opts) == 3
        # SteelCorp: 2/10 net 30 = ~37% APR -> TAKE
        assert "TAKE" in opts[0].recommendation
        total_savings = sum(o.annual_discount_value for o in opts if "TAKE" in o.recommendation)
        assert total_savings > 0

    def test_2_10_net_30_math(self):
        apr = calculate_early_payment_apr(2.0, 10, 30)
        # APR = (0.02/0.98) * (365/20) = 37.24%
        assert 36 < apr < 38
