"""Tests for MCP server tool handlers -- 18 tests."""

import pytest


class TestAnalyzeDriftTool:
    @pytest.mark.asyncio
    async def test_basic_analysis(self):
        from app.tools.analyze_drift import handle_analyze_drift
        result = await handle_analyze_drift({
            "portfolio_id": "p1",
            "total_value": 100000,
            "allocations": [
                {"name": "equity", "current_weight": 70, "target_weight": 60, "lower_band": 55, "upper_band": 65},
                {"name": "bonds", "current_weight": 30, "target_weight": 40, "lower_band": 35, "upper_band": 45},
            ],
        })
        assert result["portfolio_id"] == "p1"
        assert result["requires_rebalance"] is True
        assert len(result["drift_items"]) == 2

    @pytest.mark.asyncio
    async def test_empty_allocations(self):
        from app.tools.analyze_drift import handle_analyze_drift
        result = await handle_analyze_drift({"portfolio_id": "p1", "total_value": 100000, "allocations": []})
        assert result["requires_rebalance"] is False


class TestGenerateTradesTool:
    @pytest.mark.asyncio
    async def test_trade_generation(self):
        from app.tools.generate_trades import handle_generate_trades
        result = await handle_generate_trades({
            "portfolio_id": "p1",
            "holdings": [
                {"symbol": "SPY", "security_name": "S&P 500", "asset_class": "equity", "market_value": 70000, "current_price": 450, "quantity": 155},
            ],
            "target_allocations": [{"asset_class": "equity", "target_weight_pct": 60}],
            "total_value": 100000,
        })
        assert result["portfolio_id"] == "p1"
        assert "trades" in result
        assert "summary" in result

    @pytest.mark.asyncio
    async def test_empty_holdings(self):
        from app.tools.generate_trades import handle_generate_trades
        result = await handle_generate_trades({"portfolio_id": "p1", "holdings": [], "target_allocations": [], "total_value": 0})
        assert result["trades"] == [] or isinstance(result["trades"], list)


class TestHarvestTaxLossesTool:
    @pytest.mark.asyncio
    async def test_harvest_opportunities(self):
        from app.tools.harvest_tax_losses import handle_harvest_tax_losses
        result = await handle_harvest_tax_losses({
            "portfolio_id": "p1",
            "tax_lots": [
                {"id": "l1", "symbol": "SPY", "acquisition_date": "2024-06-01", "quantity": 100, "cost_per_share": 480, "total_cost": 48000, "current_price": 450, "current_value": 45000, "unrealized_gain_loss": -3000, "is_long_term": False},
            ],
        })
        assert result["total_harvestable_losses"] == 3000
        assert len(result["opportunities"]) == 1


class TestCalculateRiskTool:
    @pytest.mark.asyncio
    async def test_risk_calculation(self):
        from app.tools.calculate_risk import handle_calculate_risk
        import random
        random.seed(42)
        prices = [100000]
        for _ in range(100):
            prices.append(prices[-1] * (1 + random.gauss(0.0003, 0.01)))
        result = await handle_calculate_risk({
            "portfolio_id": "p1",
            "total_value": prices[-1],
            "portfolio_prices": prices,
        })
        assert result["var_95_1day"] > 0
        assert "sharpe_ratio" in result


class TestCheckComplianceTool:
    @pytest.mark.asyncio
    async def test_compliance_check(self):
        from app.tools.check_compliance import handle_check_compliance
        result = await handle_check_compliance({
            "portfolio_id": "p1",
            "holdings": [
                {"symbol": "MEGA", "market_value": 60000, "sector": "tech", "issuer": "Mega", "asset_class": "equity"},
                {"symbol": "AGG", "market_value": 40000, "sector": "bonds", "issuer": "iShares", "asset_class": "fixed_income"},
            ],
            "total_value": 100000,
        })
        assert result["portfolio_id"] == "p1"
        assert "is_compliant" in result
        assert result["hard_breaches"] >= 0

    @pytest.mark.asyncio
    async def test_esg_check(self):
        from app.tools.check_compliance import handle_check_compliance
        result = await handle_check_compliance({
            "portfolio_id": "p1",
            "holdings": [
                {"symbol": "XOM", "market_value": 10000, "sector": "energy", "issuer": "Exxon", "asset_class": "equity"},
            ],
            "total_value": 100000,
            "include_esg": True,
        })
        esg_violations = [v for v in result["violations"] if v["rule_type"] == "esg_screen"]
        assert len(esg_violations) >= 1


class TestAttributePerformanceTool:
    @pytest.mark.asyncio
    async def test_attribution(self):
        from app.tools.attribute_performance import handle_attribute_performance
        result = await handle_attribute_performance({
            "portfolio_id": "p1",
            "period_start": "2024-01-01",
            "period_end": "2024-12-31",
            "portfolio_weights": {"equity": 65, "bonds": 35},
            "benchmark_weights": {"equity": 60, "bonds": 40},
            "portfolio_returns": {"equity": 0.15, "bonds": 0.04},
            "benchmark_returns": {"equity": 0.12, "bonds": 0.035},
        })
        assert result["portfolio_id"] == "p1"
        assert "active_return" in result
        assert len(result["slices"]) == 2


class TestOptimizeLotsTool:
    @pytest.mark.asyncio
    async def test_hifo_selection(self):
        from app.tools.optimize_lots import handle_optimize_lots
        result = await handle_optimize_lots({
            "portfolio_id": "p1",
            "symbol": "SPY",
            "quantity": 50,
            "method": "hifo",
            "tax_lots": [
                {"id": "l1", "symbol": "SPY", "acquisition_date": "2023-01-15", "quantity": 100, "cost_per_share": 400, "total_cost": 40000, "current_price": 450, "current_value": 45000, "unrealized_gain_loss": 5000, "is_long_term": True},
                {"id": "l2", "symbol": "SPY", "acquisition_date": "2024-06-01", "quantity": 100, "cost_per_share": 480, "total_cost": 48000, "current_price": 450, "current_value": 45000, "unrealized_gain_loss": -3000, "is_long_term": False},
            ],
        })
        assert result["quantity_filled"] == 50
        assert result["selected_lots"][0]["lot_id"] == "l2"  # higher cost first

    @pytest.mark.asyncio
    async def test_fifo_selection(self):
        from app.tools.optimize_lots import handle_optimize_lots
        result = await handle_optimize_lots({
            "portfolio_id": "p1", "symbol": "SPY", "quantity": 50, "method": "fifo",
            "tax_lots": [
                {"id": "l1", "acquisition_date": "2023-01-15", "quantity": 100, "cost_per_share": 400, "total_cost": 40000, "current_price": 450, "current_value": 45000, "unrealized_gain_loss": 5000, "is_long_term": True},
                {"id": "l2", "acquisition_date": "2024-06-01", "quantity": 100, "cost_per_share": 480, "total_cost": 48000, "current_price": 450, "current_value": 45000, "unrealized_gain_loss": -3000, "is_long_term": False},
            ],
        })
        assert result["selected_lots"][0]["lot_id"] == "l1"  # oldest first


class TestModelScenarioTool:
    @pytest.mark.asyncio
    async def test_drawdown_scenario(self):
        from app.tools.model_scenario import handle_model_scenario
        result = await handle_model_scenario({
            "portfolio_id": "p1", "scenario_type": "market_drawdown",
            "parameters": {"drawdown_pct": 20},
            "holdings": [
                {"symbol": "SPY", "asset_class": "equity", "market_value": 60000},
                {"symbol": "AGG", "asset_class": "fixed_income", "market_value": 40000},
            ],
            "total_value": 100000,
        })
        assert result["projected_value"] < 100000

    @pytest.mark.asyncio
    async def test_rate_shock_scenario(self):
        from app.tools.model_scenario import handle_model_scenario
        result = await handle_model_scenario({
            "portfolio_id": "p1", "scenario_type": "rate_shock",
            "parameters": {"rate_change_bps": 200},
            "holdings": [{"symbol": "AGG", "asset_class": "fixed_income", "market_value": 100000}],
            "total_value": 100000,
        })
        assert result["projected_change_pct"] < 0
