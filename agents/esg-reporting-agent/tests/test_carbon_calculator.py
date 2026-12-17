"""Tests for the GHG Protocol carbon emissions calculator (25+ tests)."""

import pytest
from app.services.carbon_calculator import (
    CarbonCalculator, STATIONARY_COMBUSTION_EF, MOBILE_COMBUSTION_EF,
    GWP_100, GRID_EMISSION_FACTORS, SPEND_BASED_EF, WASTE_TREATMENT_EF,
    TRAVEL_EF, COMMUTE_EF,
)


class TestStationaryCombustion:
    def test_natural_gas_basic(self, calculator):
        result = calculator.calculate_stationary_combustion("natural_gas", 1000)
        assert result.co2e_tonnes > 0
        assert result.source == "stationary_combustion_natural_gas"
        assert result.category == "scope_1"

    def test_natural_gas_known_value(self, calculator):
        result = calculator.calculate_stationary_combustion("natural_gas", 1000)
        expected_co2 = 1000 * 53.06 / 1000
        assert abs(result.co2_tonnes - expected_co2) < 0.01

    def test_diesel_combustion(self, calculator):
        result = calculator.calculate_stationary_combustion("diesel", 500)
        assert result.co2e_tonnes > 0
        assert result.details["fuel_type"] == "diesel"

    def test_coal_combustion_highest_ef(self, calculator):
        coal = calculator.calculate_stationary_combustion("coal", 100)
        gas = calculator.calculate_stationary_combustion("natural_gas", 100)
        assert coal.co2e_tonnes > gas.co2e_tonnes

    def test_therms_unit_conversion(self, calculator):
        result_mmbtu = calculator.calculate_stationary_combustion("natural_gas", 100, "MMBtu")
        result_therms = calculator.calculate_stationary_combustion("natural_gas", 1000, "therms")
        assert abs(result_mmbtu.co2e_tonnes - result_therms.co2e_tonnes) < 0.001

    def test_unknown_fuel_raises(self, calculator):
        with pytest.raises(ValueError, match="Unknown fuel type"):
            calculator.calculate_stationary_combustion("plutonium", 100)

    def test_includes_ch4_and_n2o(self, calculator):
        result = calculator.calculate_stationary_combustion("natural_gas", 10000)
        assert result.ch4_tonnes > 0
        assert result.n2o_tonnes > 0
        assert result.co2e_tonnes > result.co2_tonnes  # GWP uplift


class TestMobileCombustion:
    def test_diesel_gallons(self, calculator):
        result = calculator.calculate_mobile_combustion("diesel", 1000)
        expected_co2 = 1000 * 10.21 / 1000
        assert abs(result.co2_tonnes - expected_co2) < 0.01

    def test_gasoline(self, calculator):
        result = calculator.calculate_mobile_combustion("gasoline", 500)
        assert result.co2e_tonnes > 0
        assert result.source == "mobile_combustion_gasoline"

    def test_jet_fuel(self, calculator):
        result = calculator.calculate_mobile_combustion("jet_fuel", 1000)
        assert result.co2e_tonnes > 0

    def test_liters_conversion(self, calculator):
        result_gal = calculator.calculate_mobile_combustion("diesel", 264.172)
        result_lit = calculator.calculate_mobile_combustion("diesel", 1000, "liter")
        assert abs(result_gal.co2e_tonnes - result_lit.co2e_tonnes) < 0.01

    def test_unknown_fuel_raises(self, calculator):
        with pytest.raises(ValueError):
            calculator.calculate_mobile_combustion("hydrogen", 100)


class TestFugitiveEmissions:
    def test_r410a(self, calculator):
        result = calculator.calculate_fugitive_emissions("R-410A", 10)
        expected = 10 * 2088 / 1000
        assert abs(result.co2e_tonnes - expected) < 0.01

    def test_r134a(self, calculator):
        result = calculator.calculate_fugitive_emissions("R-134a", 5)
        expected = 5 * 1430 / 1000
        assert abs(result.co2e_tonnes - expected) < 0.01

    def test_sf6_highest_gwp(self, calculator):
        sf6 = calculator.calculate_fugitive_emissions("SF6", 1)
        r134a = calculator.calculate_fugitive_emissions("R-134a", 1)
        assert sf6.co2e_tonnes > r134a.co2e_tonnes

    def test_unknown_refrigerant_raises(self, calculator):
        with pytest.raises(ValueError, match="Unknown refrigerant"):
            calculator.calculate_fugitive_emissions("R-999", 10)


class TestProcessEmissions:
    def test_cement_process(self, calculator):
        result = calculator.calculate_process_emissions("cement", 10000, 0.6)
        assert result.co2e_tonnes == pytest.approx(6000, rel=0.01)

    def test_zero_production(self, calculator):
        result = calculator.calculate_process_emissions("chemicals", 0, 0.5)
        assert result.co2e_tonnes == 0.0


class TestScope1Aggregate:
    def test_scope1_multiple_sources(self, calculator, manufacturing_activities):
        result = calculator.calculate_scope_1(manufacturing_activities["scope_1"])
        assert result.scope == "scope_1"
        assert result.total_co2e_tonnes > 0
        assert len(result.breakdown) == 3
        assert "GHG Protocol" in result.methodology

    def test_scope1_single_source(self, calculator):
        result = calculator.calculate_scope_1([
            {"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 1000},
        ])
        assert len(result.breakdown) == 1

    def test_scope1_unknown_type_raises(self, calculator):
        with pytest.raises(ValueError, match="Unknown Scope 1"):
            calculator.calculate_scope_1([{"type": "nuclear"}])


class TestScope2:
    def test_location_based(self, calculator):
        result = calculator.calculate_location_based(1000000, "SERC")
        expected = 1000000 * 0.41 / 1000
        assert abs(result.co2e_tonnes - expected) < 0.1

    def test_market_based_full_renewable(self, calculator):
        result = calculator.calculate_market_based(1000000, renewable_pct=100)
        assert result.co2e_tonnes == 0.0

    def test_market_based_partial_recs(self, calculator):
        result = calculator.calculate_market_based(1000000, rec_kwh=500000, residual_mix_ef=0.45)
        expected = 500000 * 0.45 / 1000
        assert abs(result.co2e_tonnes - expected) < 0.1

    def test_market_based_ppa(self, calculator):
        full = calculator.calculate_market_based(1000000, residual_mix_ef=0.45)
        with_ppa = calculator.calculate_market_based(1000000, ppa_kwh=400000, residual_mix_ef=0.45)
        assert with_ppa.co2e_tonnes < full.co2e_tonnes

    def test_steam_heating(self, calculator):
        result = calculator.calculate_steam_heating(100000, 0.20)
        assert result.co2e_tonnes > 0

    def test_scope2_aggregate(self, calculator, manufacturing_activities):
        result = calculator.calculate_scope_2(manufacturing_activities["scope_2"])
        assert result.scope == "scope_2"
        assert result.total_co2e_tonnes > 0

    def test_unknown_region_raises(self, calculator):
        with pytest.raises(ValueError):
            calculator.calculate_location_based(1000, "MARS")


class TestScope3:
    def test_purchased_goods_spend_based(self, calculator):
        result = calculator.calculate_purchased_goods([
            {"category": "electronics", "spend_usd": 1000000},
        ])
        assert result.co2e_tonnes > 0

    def test_purchased_goods_supplier_specific(self, calculator):
        result = calculator.calculate_purchased_goods([
            {"supplier_ef": 0.5, "quantity": 1000},
        ])
        assert result.co2e_tonnes == pytest.approx(500, rel=0.01)

    def test_capital_goods(self, calculator):
        result = calculator.calculate_capital_goods([
            {"category": "machinery", "spend_usd": 2000000},
        ])
        assert result.co2e_tonnes > 0

    def test_fuel_energy_related(self, calculator):
        result = calculator.calculate_fuel_energy_related(1000, 500)
        assert result.co2e_tonnes > 0
        assert result.details["upstream_fuel_production"] > 0

    def test_upstream_transportation(self, calculator):
        result = calculator.calculate_upstream_transportation([
            {"mode": "truck", "weight_tonnes": 100, "distance_km": 500},
        ])
        assert result.co2e_tonnes > 0

    def test_waste_landfill_vs_recycling(self, calculator):
        landfill = calculator.calculate_waste([{"weight_tonnes": 100, "treatment": "landfill"}])
        recycling = calculator.calculate_waste([{"weight_tonnes": 100, "treatment": "recycling"}])
        assert landfill.co2e_tonnes > recycling.co2e_tonnes

    def test_business_travel_air(self, calculator):
        result = calculator.calculate_business_travel([
            {"mode": "air_short_haul_km", "distance_km": 10000, "passengers": 1},
        ])
        assert result.co2e_tonnes > 0

    def test_business_travel_with_hotel(self, calculator):
        result = calculator.calculate_business_travel([
            {"mode": "air_long_haul_km", "distance_km": 5000, "hotel_nights": 3},
        ])
        assert result.co2e_tonnes > 0

    def test_employee_commuting(self, calculator):
        result = calculator.calculate_employee_commuting([
            {"mode": "car_solo", "distance_km": 20, "count": 100},
        ])
        assert result.co2e_tonnes > 0

    def test_commuting_remote_zero(self, calculator):
        result = calculator.calculate_employee_commuting([
            {"mode": "remote", "distance_km": 0, "count": 50},
        ])
        assert result.co2e_tonnes == 0.0

    def test_use_of_sold_products(self, calculator):
        result = calculator.calculate_use_of_sold_products([
            {"units_sold": 1000, "energy_per_use_kwh": 0.5, "uses_per_lifetime": 3650},
        ])
        assert result.co2e_tonnes > 0

    def test_end_of_life(self, calculator):
        result = calculator.calculate_end_of_life([
            {"units_sold": 1000, "weight_tonnes": 0.01, "treatment": "landfill"},
        ])
        assert result.co2e_tonnes > 0

    def test_financed_emissions_pcaf(self, calculator):
        result = calculator.calculate_financed_emissions([
            {"investment_usd": 10000000, "enterprise_value": 100000000, "investee_emissions": 50000},
        ])
        assert result.co2e_tonnes == pytest.approx(5000, rel=0.01)

    def test_scope3_aggregate(self, calculator, manufacturing_activities):
        result = calculator.calculate_scope_3(manufacturing_activities["scope_3"])
        assert result.scope == "scope_3"
        assert result.total_co2e_tonnes > 0
        assert len(result.breakdown) == 3

    def test_scope3_unknown_category_raises(self, calculator):
        with pytest.raises(ValueError, match="Unknown Scope 3"):
            calculator.calculate_scope_3([{"category": "cat_99"}])


class TestTotalEmissions:
    def test_all_scopes(self, calculator, manufacturing_activities):
        result = calculator.calculate_total_emissions(
            scope_1_activities=manufacturing_activities["scope_1"],
            scope_2_activities=manufacturing_activities["scope_2"],
            scope_3_activities=manufacturing_activities["scope_3"],
        )
        assert result["total_co2e_tonnes"] > 0
        assert "scope_1" in result["scopes"]
        assert "scope_2" in result["scopes"]
        assert "scope_3" in result["scopes"]

    def test_intensity_per_revenue(self, calculator):
        result = calculator.calculate_emissions_intensity(10000, revenue_usd=50000000)
        assert result["per_revenue_million"] is not None
        assert result["per_revenue_million"] == pytest.approx(200, rel=0.01)

    def test_intensity_per_employee(self, calculator):
        result = calculator.calculate_emissions_intensity(10000, employees=5000)
        assert result["per_employee"] == pytest.approx(2.0, rel=0.01)

    def test_year_over_year_decrease(self, calculator):
        result = calculator.calculate_year_over_year_change(9000, 10000)
        assert result["absolute_change"] == -1000
        assert result["pct_change"] == -10.0

    def test_year_over_year_increase(self, calculator):
        result = calculator.calculate_year_over_year_change(11000, 10000)
        assert result["pct_change"] == 10.0
