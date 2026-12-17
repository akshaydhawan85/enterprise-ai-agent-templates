import React, { useState } from "react";
import type { StressScenario, QuarterProjection } from "../types";

const SCENARIOS: Record<StressScenario, QuarterProjection[]> = {
  baseline: [
    { quarter: 1, gdp_growth: 2.0, unemployment: 4.0, losses: 62.5, ppnr: 250, cet1_ratio: 0.129, tier1_ratio: 0.143, total_capital_ratio: 0.164 },
    { quarter: 2, gdp_growth: 2.1, unemployment: 3.9, losses: 62.5, ppnr: 250, cet1_ratio: 0.130, tier1_ratio: 0.144, total_capital_ratio: 0.165 },
    { quarter: 3, gdp_growth: 2.0, unemployment: 3.9, losses: 62.5, ppnr: 250, cet1_ratio: 0.131, tier1_ratio: 0.145, total_capital_ratio: 0.166 },
    { quarter: 4, gdp_growth: 2.0, unemployment: 3.8, losses: 62.5, ppnr: 250, cet1_ratio: 0.132, tier1_ratio: 0.146, total_capital_ratio: 0.167 },
    { quarter: 5, gdp_growth: 1.9, unemployment: 3.8, losses: 62.5, ppnr: 250, cet1_ratio: 0.133, tier1_ratio: 0.147, total_capital_ratio: 0.168 },
    { quarter: 6, gdp_growth: 2.0, unemployment: 3.8, losses: 62.5, ppnr: 250, cet1_ratio: 0.134, tier1_ratio: 0.148, total_capital_ratio: 0.169 },
    { quarter: 7, gdp_growth: 2.0, unemployment: 3.7, losses: 62.5, ppnr: 250, cet1_ratio: 0.135, tier1_ratio: 0.149, total_capital_ratio: 0.170 },
    { quarter: 8, gdp_growth: 2.1, unemployment: 3.7, losses: 62.5, ppnr: 250, cet1_ratio: 0.136, tier1_ratio: 0.150, total_capital_ratio: 0.171 },
    { quarter: 9, gdp_growth: 2.0, unemployment: 3.7, losses: 62.5, ppnr: 250, cet1_ratio: 0.137, tier1_ratio: 0.151, total_capital_ratio: 0.172 },
  ],
  adverse: [
    { quarter: 1, gdp_growth: -1.0, unemployment: 5.0, losses: 93.75, ppnr: 225, cet1_ratio: 0.127, tier1_ratio: 0.141, total_capital_ratio: 0.162 },
    { quarter: 2, gdp_growth: -2.0, unemployment: 6.0, losses: 125, ppnr: 200, cet1_ratio: 0.124, tier1_ratio: 0.138, total_capital_ratio: 0.159 },
    { quarter: 3, gdp_growth: -1.5, unemployment: 7.0, losses: 156.25, ppnr: 187.5, cet1_ratio: 0.120, tier1_ratio: 0.134, total_capital_ratio: 0.155 },
    { quarter: 4, gdp_growth: -0.5, unemployment: 7.5, losses: 125, ppnr: 200, cet1_ratio: 0.117, tier1_ratio: 0.131, total_capital_ratio: 0.152 },
    { quarter: 5, gdp_growth: 0.5, unemployment: 7.5, losses: 93.75, ppnr: 212.5, cet1_ratio: 0.116, tier1_ratio: 0.130, total_capital_ratio: 0.151 },
    { quarter: 6, gdp_growth: 1.0, unemployment: 7.0, losses: 75, ppnr: 225, cet1_ratio: 0.117, tier1_ratio: 0.131, total_capital_ratio: 0.152 },
    { quarter: 7, gdp_growth: 1.5, unemployment: 6.5, losses: 62.5, ppnr: 237.5, cet1_ratio: 0.119, tier1_ratio: 0.133, total_capital_ratio: 0.154 },
    { quarter: 8, gdp_growth: 2.0, unemployment: 6.0, losses: 62.5, ppnr: 250, cet1_ratio: 0.121, tier1_ratio: 0.135, total_capital_ratio: 0.156 },
    { quarter: 9, gdp_growth: 2.0, unemployment: 5.5, losses: 62.5, ppnr: 250, cet1_ratio: 0.123, tier1_ratio: 0.137, total_capital_ratio: 0.158 },
  ],
  severely_adverse: [
    { quarter: 1, gdp_growth: -3.0, unemployment: 6.0, losses: 156.25, ppnr: 175, cet1_ratio: 0.123, tier1_ratio: 0.137, total_capital_ratio: 0.158 },
    { quarter: 2, gdp_growth: -5.0, unemployment: 8.0, losses: 218.75, ppnr: 150, cet1_ratio: 0.117, tier1_ratio: 0.131, total_capital_ratio: 0.152 },
    { quarter: 3, gdp_growth: -4.0, unemployment: 10.0, losses: 281.25, ppnr: 125, cet1_ratio: 0.108, tier1_ratio: 0.122, total_capital_ratio: 0.143 },
    { quarter: 4, gdp_growth: -2.0, unemployment: 10.0, losses: 218.75, ppnr: 150, cet1_ratio: 0.102, tier1_ratio: 0.116, total_capital_ratio: 0.137 },
    { quarter: 5, gdp_growth: -0.5, unemployment: 9.5, losses: 156.25, ppnr: 175, cet1_ratio: 0.099, tier1_ratio: 0.113, total_capital_ratio: 0.134 },
    { quarter: 6, gdp_growth: 0.5, unemployment: 9.0, losses: 125, ppnr: 200, cet1_ratio: 0.098, tier1_ratio: 0.112, total_capital_ratio: 0.133 },
    { quarter: 7, gdp_growth: 1.0, unemployment: 8.5, losses: 93.75, ppnr: 212.5, cet1_ratio: 0.099, tier1_ratio: 0.113, total_capital_ratio: 0.134 },
    { quarter: 8, gdp_growth: 1.5, unemployment: 8.0, losses: 75, ppnr: 225, cet1_ratio: 0.101, tier1_ratio: 0.115, total_capital_ratio: 0.136 },
    { quarter: 9, gdp_growth: 2.0, unemployment: 7.5, losses: 62.5, ppnr: 237.5, cet1_ratio: 0.104, tier1_ratio: 0.118, total_capital_ratio: 0.139 },
  ],
  custom: [],
};

export default function StressTestResults() {
  const [scenario, setScenario] = useState<StressScenario>("severely_adverse");
  const data = SCENARIOS[scenario];
  const minCET1 = Math.min(...data.map((d) => d.cet1_ratio));
  const passesMin = minCET1 >= 0.045;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Stress Test Results</h2>
      <p className="text-gray-500 mb-6">CCAR/DFAST capital trajectory projections</p>

      {/* Scenario Selector */}
      <div className="flex gap-3 mb-6">
        {(["baseline", "adverse", "severely_adverse"] as const).map((s) => (
          <button
            key={s}
            onClick={() => setScenario(s)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              scenario === s
                ? s === "severely_adverse" ? "bg-red-600 text-white" : s === "adverse" ? "bg-yellow-500 text-white" : "bg-green-600 text-white"
                : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            }`}
          >
            {s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
          </button>
        ))}
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Min CET1 Ratio</p>
          <p className={`text-2xl font-bold ${passesMin ? "text-green-600" : "text-red-600"}`}>
            {(minCET1 * 100).toFixed(1)}%
          </p>
          <p className="text-xs text-gray-400">Floor: 4.5%</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Total Losses</p>
          <p className="text-2xl font-bold text-red-600">${data.reduce((s, d) => s + d.losses, 0).toLocaleString()}M</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Total PPNR</p>
          <p className="text-2xl font-bold text-green-600">${data.reduce((s, d) => s + d.ppnr, 0).toLocaleString()}M</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Passes Minimum</p>
          <p className={`text-2xl font-bold ${passesMin ? "text-green-600" : "text-red-600"}`}>
            {passesMin ? "PASS" : "FAIL"}
          </p>
        </div>
      </div>

      {/* Quarter Projections Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="p-4 border-b">
          <h3 className="font-semibold">Quarter-by-Quarter Projections</h3>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-2">Quarter</th>
              <th className="text-right px-4 py-2">GDP Growth</th>
              <th className="text-right px-4 py-2">Unemployment</th>
              <th className="text-right px-4 py-2">Losses ($M)</th>
              <th className="text-right px-4 py-2">PPNR ($M)</th>
              <th className="text-right px-4 py-2">CET1 Ratio</th>
              <th className="text-right px-4 py-2">Tier 1 Ratio</th>
              <th className="text-right px-4 py-2">Total Capital</th>
            </tr>
          </thead>
          <tbody>
            {data.map((q) => (
              <tr key={q.quarter} className="border-t border-gray-50">
                <td className="px-4 py-2 font-medium">Q{q.quarter}</td>
                <td className={`px-4 py-2 text-right ${q.gdp_growth < 0 ? "text-red-600" : "text-green-600"}`}>
                  {q.gdp_growth > 0 ? "+" : ""}{q.gdp_growth}%
                </td>
                <td className="px-4 py-2 text-right">{q.unemployment}%</td>
                <td className="px-4 py-2 text-right text-red-600">{q.losses.toFixed(1)}</td>
                <td className="px-4 py-2 text-right text-green-600">{q.ppnr.toFixed(1)}</td>
                <td className={`px-4 py-2 text-right font-medium ${q.cet1_ratio < 0.045 ? "text-red-600" : ""}`}>
                  {(q.cet1_ratio * 100).toFixed(1)}%
                </td>
                <td className="px-4 py-2 text-right">{(q.tier1_ratio * 100).toFixed(1)}%</td>
                <td className="px-4 py-2 text-right">{(q.total_capital_ratio * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
