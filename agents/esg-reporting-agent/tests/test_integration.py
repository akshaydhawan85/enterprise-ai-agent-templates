"""Integration tests for end-to-end ESG workflows (15+ tests)."""

import pytest
from app.services.carbon_calculator import CarbonCalculator
from app.services.materiality_engine import MaterialityEngine
from app.services.framework_mapper import FrameworkMapper
from app.services.gap_analyzer import GapAnalyzer
from app.services.target_tracker import TargetTracker
from app.services.narrative_generator import NarrativeGenerator
from app.tools.score_esg import score_esg_handler
from app.tools.benchmark_peers import benchmark_peers_handler
from app.tools.calculate_emissions import calculate_emissions_handler
from app.tools.assess_materiality import assess_materiality_handler
from app.tools.map_frameworks import map_frameworks_handler
from app.tools.identify_gaps import identify_gaps_handler
from app.tools.track_targets import track_targets_handler


class TestManufacturingCompanyWorkflow:
    """End-to-end test for a manufacturing company's ESG reporting."""

    def test_scope1_emissions(self, calculator, manufacturing_activities):
        result = calculator.calculate_scope_1(manufacturing_activities["scope_1"])
        assert result.total_co2e_tonnes > 2000  # Manufacturing has significant Scope 1
        assert len(result.breakdown) == 3

    def test_scope2_emissions(self, calculator, manufacturing_activities):
        result = calculator.calculate_scope_2(manufacturing_activities["scope_2"])
        assert result.total_co2e_tonnes > 1000

    def test_total_emissions(self, calculator, manufacturing_activities):
        result = calculator.calculate_total_emissions(
            scope_1_activities=manufacturing_activities["scope_1"],
            scope_2_activities=manufacturing_activities["scope_2"],
            scope_3_activities=manufacturing_activities["scope_3"],
        )
        assert result["total_co2e_tonnes"] > 0
        assert len(result["scopes"]) == 3

    def test_materiality_for_manufacturing(self):
        engine = MaterialityEngine()
        topics = engine.get_industry_defaults("manufacturing")
        result = engine.run_assessment(topics)
        climate = next(t for t in result.material_topics if t.topic_name == "Climate change")
        assert climate.is_material

    def test_framework_gaps_for_manufacturing(self):
        analyzer = GapAnalyzer()
        metrics = ["scope_1_emissions", "scope_2_emissions", "energy_consumption", "safety_incident_rate"]
        result = analyzer.analyze_framework_gaps("gri", metrics, industry="manufacturing")
        assert result.covered_count > 0

    def test_target_tracking(self):
        tracker = TargetTracker()
        result = tracker.analyze_target(
            target_name="Manufacturing Scope 1+2",
            base_year=2019, base_value=25000,
            target_year=2030, target_value=12500,
            current_value=18000, current_year=2024,
            unit="tCO2e", sbti_aligned=True, pathway="1.5C",
        )
        assert result.progress_pct > 0
        assert result.status in ("on_track", "at_risk", "off_track", "achieved")


class TestTechCompanyWorkflow:
    """End-to-end test for a tech company's ESG reporting."""

    def test_low_scope1_high_scope3(self):
        calculator = CarbonCalculator()
        s1 = calculator.calculate_scope_1([
            {"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 500},
        ])
        s3 = calculator.calculate_scope_3([
            {"category": "cat_1", "items": [{"category": "electronics", "spend_usd": 10000000}]},
            {"category": "cat_6", "trips": [{"mode": "air_long_haul_km", "distance_km": 500000, "passengers": 1}]},
        ])
        assert s3.total_co2e_tonnes > s1.total_co2e_tonnes

    def test_data_privacy_material(self):
        engine = MaterialityEngine()
        topics = engine.get_industry_defaults("technology")
        result = engine.run_assessment(topics)
        privacy = next((t for t in result.material_topics if "privacy" in t.topic_name.lower()), None)
        assert privacy is not None

    def test_sasb_tech_metrics(self):
        mapper = FrameworkMapper()
        metrics = mapper.get_sasb_metrics("technology")
        assert any("data breach" in m["name"].lower() for m in metrics)


class TestFinancialServicesWorkflow:
    """End-to-end test for a financial services firm."""

    def test_financed_emissions_dominant(self):
        calculator = CarbonCalculator()
        s3 = calculator.calculate_scope_3([
            {"category": "cat_15", "investments": [
                {"investment_usd": 100000000, "enterprise_value": 500000000, "investee_emissions": 100000},
            ]},
        ])
        assert s3.total_co2e_tonnes > 10000

    def test_financial_materiality_high(self):
        engine = MaterialityEngine()
        topics = engine.get_industry_defaults("financial_services")
        result = engine.run_assessment(topics)
        conduct = next(t for t in result.material_topics if "conduct" in t.topic_name.lower())
        assert conduct.financial_score > conduct.impact_score


class TestEnergyCompanyWorkflow:
    """End-to-end test for an energy company."""

    def test_scope1_dominant(self):
        calculator = CarbonCalculator()
        s1 = calculator.calculate_scope_1([
            {"type": "stationary_combustion", "fuel_type": "coal", "quantity": 100000},
            {"type": "fugitive", "refrigerant": "CH4", "quantity_kg": 5000},
        ])
        assert s1.total_co2e_tonnes > 5000

    def test_sbti_power_sector_pathway(self):
        tracker = TargetTracker()
        trajectory = tracker.calculate_sector_trajectory("power", production_value=1000)
        assert trajectory[-1].required_value < trajectory[0].required_value


class TestToolIntegration:
    @pytest.mark.asyncio
    async def test_emissions_tool(self):
        result = await calculate_emissions_handler({
            "scope": "scope_1",
            "activities": [{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 1000}],
        })
        assert result["scope"] == "scope_1"
        assert result["total_co2e_tonnes"] > 0
        assert result["unit"] == "metric tonnes CO2e"

    @pytest.mark.asyncio
    async def test_materiality_tool(self):
        result = await assess_materiality_handler({
            "topics": [
                {"topic_name": "Climate", "category": "environmental", "impact_score": 8, "financial_score": 7},
                {"topic_name": "Privacy", "category": "governance", "impact_score": 4, "financial_score": 3},
            ],
            "threshold": 5.0,
        })
        assert result["material_count"] == 1
        assert result["non_material_count"] == 1

    @pytest.mark.asyncio
    async def test_framework_mapping_tool(self):
        result = await map_frameworks_handler({
            "metrics": ["scope_1_emissions", "scope_2_emissions"],
            "framework": "gri",
        })
        assert result["framework"] == "gri"
        assert result["covered"] > 0

    @pytest.mark.asyncio
    async def test_gap_analysis_tool(self):
        result = await identify_gaps_handler({
            "framework": "tcfd",
            "available_metrics": ["scope_1_emissions", "climate_targets"],
        })
        assert result["framework"] == "tcfd"
        assert "gaps" in result

    @pytest.mark.asyncio
    async def test_target_tracking_tool(self):
        result = await track_targets_handler({
            "targets": [{
                "target_name": "Test Target",
                "base_year": 2020, "base_value": 10000,
                "target_year": 2030, "target_value": 5000,
                "current_value": 7000, "current_year": 2024,
            }],
        })
        assert result["total_targets"] == 1
        assert result["targets"][0]["progress_pct"] > 0

    @pytest.mark.asyncio
    async def test_benchmark_tool(self):
        result = await benchmark_peers_handler({
            "organization_metrics": {"emissions_intensity_per_revenue_m": 15, "renewable_energy_pct": 70},
            "industry": "technology",
        })
        assert result["metrics_compared"] == 2
        assert result["overall_percentile"] > 0

    @pytest.mark.asyncio
    async def test_scoring_tool(self):
        result = await score_esg_handler({
            "environmental": {"emissions_intensity": 20, "renewable_energy_pct": 70},
            "social": {"employee_turnover_pct": 12, "diversity_pct": 42},
            "governance": {"board_independence_pct": 85, "ethics_violations": 1},
            "industry": "technology",
        })
        assert result["overall_score"] > 0
        assert result["letter_grade"] is not None

    @pytest.mark.asyncio
    async def test_full_pipeline(self):
        """Test complete pipeline: emissions -> scoring -> benchmarking."""
        emissions = await calculate_emissions_handler({
            "scope": "scope_1",
            "activities": [{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 5000}],
        })
        assert emissions["total_co2e_tonnes"] > 0

        score = await score_esg_handler({
            "environmental": {"emissions_intensity": 20},
            "social": {"employee_turnover_pct": 12},
            "governance": {"board_independence_pct": 85},
        })
        assert score["overall_score"] > 0

        benchmark = await benchmark_peers_handler({
            "organization_metrics": {"emissions_intensity_per_revenue_m": 20},
            "industry": "technology",
        })
        assert benchmark["overall_percentile"] > 0
