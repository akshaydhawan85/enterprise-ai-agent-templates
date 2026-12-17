"""Tests for TCO calculator -- 15+ test functions."""
import pytest
from app.tools.calculate_tco import _calculate_tco, _npv_factor, execute


class TestNPVFactor:
    def test_year_zero(self):
        assert _npv_factor(0.08, 0) == 1.0

    def test_year_one(self):
        assert _npv_factor(0.08, 1) == pytest.approx(1 / 1.08, abs=0.001)

    def test_year_five(self):
        assert _npv_factor(0.10, 5) == pytest.approx(1 / (1.1 ** 5), abs=0.001)

    def test_zero_rate(self):
        assert _npv_factor(0, 10) == 1.0


class TestTCOCalculation:
    def test_basic_tco(self):
        result = _calculate_tco(
            acquisition_costs={"purchase": 100000, "shipping": 5000, "installation": 10000},
            annual_operating_costs={"maintenance": 12000, "energy": 3000},
            disposal_costs={"decommission": 5000},
            hidden_costs={},
            useful_life_years=5,
            discount_rate=0.08,
        )
        assert result["acquisition_total"] == 115000
        assert result["annual_operating_total"] == 15000
        assert result["total_nominal_cost"] == 115000 + 75000 + 5000
        assert result["total_npv"] < result["total_nominal_cost"]

    def test_residual_value_reduces_tco(self):
        r1 = _calculate_tco({"purchase": 100000}, {"maintenance": 10000}, {"decommission": 5000}, {}, 5, 0.08)
        r2 = _calculate_tco({"purchase": 100000}, {"maintenance": 10000}, {"residual": -20000}, {}, 5, 0.08)
        assert r2["total_nominal_cost"] < r1["total_nominal_cost"]

    def test_hidden_costs_included(self):
        r1 = _calculate_tco({"purchase": 100000}, {"maintenance": 10000}, {}, {}, 5, 0.08)
        r2 = _calculate_tco({"purchase": 100000}, {"maintenance": 10000}, {}, {"rework": 5000}, 5, 0.08)
        assert r2["total_npv"] > r1["total_npv"]

    def test_yearly_breakdown_length(self):
        result = _calculate_tco({"purchase": 10000}, {"ops": 1000}, {}, {}, 5, 0.08)
        assert len(result["yearly_breakdown"]) == 6  # Year 0 through 5

    def test_year_zero_is_acquisition(self):
        result = _calculate_tco({"purchase": 50000}, {"ops": 5000}, {}, {}, 3, 0.08)
        assert result["yearly_breakdown"][0]["nominal_cost"] == 50000

    def test_annualized_cost(self):
        result = _calculate_tco({"purchase": 100000}, {"ops": 20000}, {}, {}, 5, 0.08)
        assert result["annualized_cost"] > 0

    def test_zero_discount_rate(self):
        result = _calculate_tco({"purchase": 10000}, {"ops": 1000}, {}, {}, 5, 0.0)
        assert result["total_npv"] == result["total_nominal_cost"]

    def test_server_tco_scenario(self):
        """IT hardware scenario: server with 5yr lifecycle."""
        result = _calculate_tco(
            acquisition_costs={"hardware": 25000, "shipping": 500, "installation": 2000, "training": 1000},
            annual_operating_costs={"support_contract": 5000, "power": 2000, "rack_space": 1200, "admin_labor": 3000},
            disposal_costs={"decommission": 500, "data_wipe": 200, "residual_value": -2000},
            hidden_costs={"downtime_cost": 1000},
            useful_life_years=5,
            discount_rate=0.08,
        )
        assert result["acquisition_total"] == 28500
        assert result["total_annual_cost"] == 12200  # ops + hidden
        assert result["disposal_total"] == -1300  # net disposal

    def test_comparison_two_vendors(self):
        """Compare two server vendors on TCO."""
        vendor_a = _calculate_tco(
            {"hardware": 20000, "install": 2000}, {"support": 8000, "power": 2500}, {"disposal": 500}, {}, 5, 0.08,
        )
        vendor_b = _calculate_tco(
            {"hardware": 30000, "install": 1000}, {"support": 4000, "power": 1800}, {"disposal": 300}, {}, 5, 0.08,
        )
        # Vendor A cheaper upfront but higher operating; Vendor B may be lower TCO
        assert vendor_a["total_npv"] != vendor_b["total_npv"]


class TestTCOToolExecute:
    @pytest.mark.asyncio
    async def test_execute(self):
        result = await execute({
            "item_description": "Server Rack",
            "acquisition_costs": {"purchase": 50000},
            "annual_operating_costs": {"maintenance": 5000},
            "disposal_costs": {},
            "useful_life_years": 5,
            "discount_rate": 0.08,
        })
        assert result["item_description"] == "Server Rack"
        assert result["total_npv"] > 0

    @pytest.mark.asyncio
    async def test_execute_defaults(self):
        result = await execute({
            "item_description": "Test",
            "acquisition_costs": {"purchase": 1000},
            "annual_operating_costs": {"ops": 100},
            "useful_life_years": 3,
        })
        assert result["discount_rate"] == 0.08
        assert result["useful_life_years"] == 3
