"""
Credit Underwriting Agent — Industry Benchmark Data
Provides industry median financial ratios by SIC/NAICS code.
In production, would connect to S&P Capital IQ, Bloomberg, or RMA Annual Statement Studies.
"""

from __future__ import annotations

from typing import Optional

from models.schemas import BenchmarkComparison, IndustryBenchmark


# -- Industry Benchmark Database ----------------------------------------------

_BENCHMARKS: dict[str, IndustryBenchmark] = {
    "2000": IndustryBenchmark(
        sic_code="2000", naics_code="311", industry_name="Food & Beverage Manufacturing",
        sample_size=1250,
        median_current_ratio=1.8, median_quick_ratio=0.9, median_debt_to_equity=1.2,
        median_interest_coverage=4.5, median_dscr=1.6,
        median_gross_margin=0.32, median_operating_margin=0.08, median_net_margin=0.04,
        median_roe=0.12, median_roa=0.05, median_dso=38.0, median_asset_turnover=1.3,
        default_rate_pct=1.8,
    ),
    "3400": IndustryBenchmark(
        sic_code="3400", naics_code="332", industry_name="Fabricated Metal Products",
        sample_size=890,
        median_current_ratio=2.1, median_quick_ratio=1.2, median_debt_to_equity=0.9,
        median_interest_coverage=5.2, median_dscr=1.8,
        median_gross_margin=0.28, median_operating_margin=0.07, median_net_margin=0.04,
        median_roe=0.10, median_roa=0.05, median_dso=42.0, median_asset_turnover=1.1,
        default_rate_pct=2.1,
    ),
    "3500": IndustryBenchmark(
        sic_code="3500", naics_code="333", industry_name="Industrial Machinery & Equipment",
        sample_size=720,
        median_current_ratio=2.3, median_quick_ratio=1.4, median_debt_to_equity=0.8,
        median_interest_coverage=6.0, median_dscr=2.0,
        median_gross_margin=0.35, median_operating_margin=0.10, median_net_margin=0.06,
        median_roe=0.14, median_roa=0.07, median_dso=45.0, median_asset_turnover=1.0,
        default_rate_pct=1.5,
    ),
    "3600": IndustryBenchmark(
        sic_code="3600", naics_code="334", industry_name="Electronic & Electrical Equipment",
        sample_size=950,
        median_current_ratio=2.5, median_quick_ratio=1.6, median_debt_to_equity=0.6,
        median_interest_coverage=7.5, median_dscr=2.3,
        median_gross_margin=0.42, median_operating_margin=0.12, median_net_margin=0.08,
        median_roe=0.16, median_roa=0.09, median_dso=50.0, median_asset_turnover=0.9,
        default_rate_pct=1.2,
    ),
    "4200": IndustryBenchmark(
        sic_code="4200", naics_code="484", industry_name="Trucking & Transportation",
        sample_size=680,
        median_current_ratio=1.4, median_quick_ratio=1.1, median_debt_to_equity=1.8,
        median_interest_coverage=3.5, median_dscr=1.4,
        median_gross_margin=0.22, median_operating_margin=0.05, median_net_margin=0.03,
        median_roe=0.10, median_roa=0.03, median_dso=35.0, median_asset_turnover=1.5,
        default_rate_pct=3.2,
    ),
    "5000": IndustryBenchmark(
        sic_code="5000", naics_code="423", industry_name="Wholesale Trade - Durable Goods",
        sample_size=1100,
        median_current_ratio=1.9, median_quick_ratio=1.0, median_debt_to_equity=1.1,
        median_interest_coverage=4.0, median_dscr=1.5,
        median_gross_margin=0.25, median_operating_margin=0.04, median_net_margin=0.02,
        median_roe=0.11, median_roa=0.04, median_dso=40.0, median_asset_turnover=2.0,
        default_rate_pct=2.5,
    ),
    "5400": IndustryBenchmark(
        sic_code="5400", naics_code="445", industry_name="Grocery Stores",
        sample_size=540,
        median_current_ratio=1.2, median_quick_ratio=0.5, median_debt_to_equity=1.5,
        median_interest_coverage=3.0, median_dscr=1.3,
        median_gross_margin=0.28, median_operating_margin=0.03, median_net_margin=0.01,
        median_roe=0.08, median_roa=0.02, median_dso=8.0, median_asset_turnover=3.5,
        default_rate_pct=3.0,
    ),
    "6500": IndustryBenchmark(
        sic_code="6500", naics_code="531", industry_name="Real Estate",
        sample_size=800,
        median_current_ratio=1.1, median_quick_ratio=0.8, median_debt_to_equity=2.5,
        median_interest_coverage=2.5, median_dscr=1.2,
        median_gross_margin=0.45, median_operating_margin=0.20, median_net_margin=0.10,
        median_roe=0.08, median_roa=0.03, median_dso=30.0, median_asset_turnover=0.3,
        default_rate_pct=2.8,
    ),
    "7300": IndustryBenchmark(
        sic_code="7300", naics_code="541", industry_name="Professional Services",
        sample_size=1500,
        median_current_ratio=1.6, median_quick_ratio=1.4, median_debt_to_equity=0.5,
        median_interest_coverage=8.0, median_dscr=2.5,
        median_gross_margin=0.55, median_operating_margin=0.15, median_net_margin=0.10,
        median_roe=0.20, median_roa=0.12, median_dso=55.0, median_asset_turnover=1.5,
        default_rate_pct=1.0,
    ),
    "7372": IndustryBenchmark(
        sic_code="7372", naics_code="511210", industry_name="Software & SaaS",
        sample_size=2000,
        median_current_ratio=2.8, median_quick_ratio=2.5, median_debt_to_equity=0.4,
        median_interest_coverage=10.0, median_dscr=3.0,
        median_gross_margin=0.70, median_operating_margin=0.15, median_net_margin=0.10,
        median_roe=0.18, median_roa=0.10, median_dso=60.0, median_asset_turnover=0.8,
        default_rate_pct=0.8,
    ),
    "1500": IndustryBenchmark(
        sic_code="1500", naics_code="236", industry_name="General Building Contractors",
        sample_size=650,
        median_current_ratio=1.5, median_quick_ratio=1.1, median_debt_to_equity=1.6,
        median_interest_coverage=3.0, median_dscr=1.3,
        median_gross_margin=0.20, median_operating_margin=0.04, median_net_margin=0.02,
        median_roe=0.09, median_roa=0.03, median_dso=48.0, median_asset_turnover=1.8,
        default_rate_pct=4.5,
    ),
    "8000": IndustryBenchmark(
        sic_code="8000", naics_code="621", industry_name="Healthcare Services",
        sample_size=1800,
        median_current_ratio=1.7, median_quick_ratio=1.3, median_debt_to_equity=1.0,
        median_interest_coverage=5.0, median_dscr=1.8,
        median_gross_margin=0.40, median_operating_margin=0.08, median_net_margin=0.05,
        median_roe=0.12, median_roa=0.06, median_dso=42.0, median_asset_turnover=1.2,
        default_rate_pct=1.5,
    ),
}

# Default benchmark for unknown industries
_DEFAULT_BENCHMARK = IndustryBenchmark(
    sic_code="9999", naics_code="999999", industry_name="All Industries (Composite)",
    sample_size=50000,
    median_current_ratio=1.8, median_quick_ratio=1.1, median_debt_to_equity=1.0,
    median_interest_coverage=5.0, median_dscr=1.7,
    median_gross_margin=0.35, median_operating_margin=0.08, median_net_margin=0.05,
    median_roe=0.12, median_roa=0.06, median_dso=42.0, median_asset_turnover=1.2,
    default_rate_pct=2.0,
)


class IndustryDataClient:
    """Industry benchmark data provider.

    In production, would connect to RMA Annual Statement Studies,
    S&P Capital IQ, or Bloomberg Industry Benchmarks.
    """

    def get_benchmark(
        self,
        sic_code: Optional[str] = None,
        naics_code: Optional[str] = None,
    ) -> IndustryBenchmark:
        """Look up industry benchmarks by SIC or NAICS code."""
        if sic_code and sic_code in _BENCHMARKS:
            return _BENCHMARKS[sic_code]

        if naics_code:
            for benchmark in _BENCHMARKS.values():
                if benchmark.naics_code == naics_code:
                    return benchmark

        # Try prefix match on SIC code
        if sic_code:
            prefix = sic_code[:2]
            for code, benchmark in _BENCHMARKS.items():
                if code.startswith(prefix):
                    return benchmark

        return _DEFAULT_BENCHMARK

    def compare_to_industry(
        self,
        ratios: dict[str, float],
        benchmark: IndustryBenchmark,
    ) -> list[BenchmarkComparison]:
        """Compare a borrower's ratios to industry medians."""
        comparisons = []

        ratio_to_median = {
            "current_ratio": benchmark.median_current_ratio,
            "quick_ratio": benchmark.median_quick_ratio,
            "debt_to_equity": benchmark.median_debt_to_equity,
            "interest_coverage": benchmark.median_interest_coverage,
            "dscr": benchmark.median_dscr,
            "gross_margin": benchmark.median_gross_margin,
            "operating_margin": benchmark.median_operating_margin,
            "net_margin": benchmark.median_net_margin,
            "roe": benchmark.median_roe,
            "roa": benchmark.median_roa,
            "dso": benchmark.median_dso,
            "asset_turnover": benchmark.median_asset_turnover,
        }

        # Ratios where higher is better vs lower is better
        higher_is_better = {
            "current_ratio", "quick_ratio", "interest_coverage", "dscr",
            "gross_margin", "operating_margin", "net_margin", "roe", "roa",
            "asset_turnover",
        }
        lower_is_better = {"debt_to_equity", "dso"}

        for ratio_name, median_value in ratio_to_median.items():
            borrower_value = ratios.get(ratio_name, 0.0)

            if median_value == 0:
                percentile = 50
                assessment = "at_median"
            else:
                # Estimate percentile based on distance from median
                ratio_diff = (borrower_value - median_value) / abs(median_value)

                if ratio_name in higher_is_better:
                    if ratio_diff >= 0.5:
                        percentile = 90
                        assessment = "above_median"
                    elif ratio_diff >= 0.1:
                        percentile = 70
                        assessment = "above_median"
                    elif ratio_diff >= -0.1:
                        percentile = 50
                        assessment = "at_median"
                    elif ratio_diff >= -0.3:
                        percentile = 30
                        assessment = "below_median"
                    else:
                        percentile = 10
                        assessment = "significantly_below"
                elif ratio_name in lower_is_better:
                    if ratio_diff <= -0.3:
                        percentile = 90
                        assessment = "above_median"
                    elif ratio_diff <= -0.1:
                        percentile = 70
                        assessment = "above_median"
                    elif ratio_diff <= 0.1:
                        percentile = 50
                        assessment = "at_median"
                    elif ratio_diff <= 0.3:
                        percentile = 30
                        assessment = "below_median"
                    else:
                        percentile = 10
                        assessment = "significantly_below"
                else:
                    percentile = 50
                    assessment = "at_median"

            comparisons.append(BenchmarkComparison(
                ratio_name=ratio_name,
                borrower_value=round(borrower_value, 4),
                industry_median=round(median_value, 4),
                percentile_estimate=percentile,
                assessment=assessment,
            ))

        return comparisons
