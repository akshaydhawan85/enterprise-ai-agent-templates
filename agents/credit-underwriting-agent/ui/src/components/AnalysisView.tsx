import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { Analysis, RatioRow, StressScenario } from "../types";

interface Props {
  analysisId: string;
}

export default function AnalysisView({ analysisId }: Props) {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"ratios" | "scorecard" | "stress" | "narrative">("scorecard");

  useEffect(() => {
    loadAnalysis();
  }, [analysisId]);

  const loadAnalysis = async () => {
    try {
      const result = await api.getAnalysis(analysisId);
      setAnalysis(result as unknown as Analysis);
    } catch {
      // handle error
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <p className="text-gray-500">Loading analysis...</p>;
  if (!analysis) return <p className="text-gray-500">Analysis not found.</p>;

  const tabs = [
    { id: "scorecard", label: "Scorecard" },
    { id: "ratios", label: "Financial Ratios" },
    { id: "stress", label: "Stress Test" },
    { id: "narrative", label: "AI Narrative" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Underwriting Analysis</h2>
        {analysis.risk_rating && <StatusBadge value={analysis.risk_rating} type="rating" />}
      </div>

      {/* Tab Bar */}
      <div className="flex gap-1 border-b border-gray-700">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as typeof tab)}
            className={`px-4 py-2.5 text-sm font-medium transition ${
              tab === t.id
                ? "text-credit-400 border-b-2 border-credit-400"
                : "text-gray-400 hover:text-gray-200"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === "scorecard" && analysis.scorecard && (
        <div className="space-y-4">
          <div className="bg-gray-800 rounded-lg p-6 border border-gray-700 text-center">
            <p className="text-sm text-gray-400">Overall Credit Score</p>
            <p className="text-6xl font-bold text-credit-400 mt-2">{analysis.scorecard.overall_score}</p>
            <StatusBadge value={analysis.scorecard.risk_rating} type="rating" />
            <p className="text-sm text-gray-400 mt-3">{analysis.scorecard.recommended_action}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
            {analysis.scorecard.factors.map((f) => (
              <div key={f.factor} className="bg-gray-800 rounded-lg p-4 border border-gray-700 text-center">
                <p className="text-xs text-gray-400 uppercase">{f.factor}</p>
                <p className="text-2xl font-bold mt-1">{f.score}</p>
                <p className="text-xs text-gray-500">Weight: {(f.weight * 100).toFixed(0)}%</p>
                <p className="text-xs text-gray-500">Weighted: {f.weighted_score.toFixed(1)}</p>
              </div>
            ))}
          </div>

          {analysis.scorecard.strengths.length > 0 && (
            <div className="bg-emerald-900/20 border border-emerald-800 rounded-lg p-4">
              <h4 className="text-sm font-semibold text-emerald-400 mb-2">Strengths</h4>
              <ul className="list-disc pl-5 text-sm text-gray-300 space-y-1">
                {analysis.scorecard.strengths.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
          )}

          {analysis.scorecard.weaknesses.length > 0 && (
            <div className="bg-red-900/20 border border-red-800 rounded-lg p-4">
              <h4 className="text-sm font-semibold text-red-400 mb-2">Weaknesses</h4>
              <ul className="list-disc pl-5 text-sm text-gray-300 space-y-1">
                {analysis.scorecard.weaknesses.map((w, i) => <li key={i}>{w}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}

      {tab === "ratios" && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-700">
                <th className="text-left py-3 px-3 text-gray-400">Ratio</th>
                {analysis.financial_ratios.map((r: RatioRow) => (
                  <th key={r.fiscal_year} className="text-right py-3 px-3 text-gray-400">FY{r.fiscal_year}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[
                { key: "current_ratio", label: "Current Ratio" },
                { key: "quick_ratio", label: "Quick Ratio" },
                { key: "debt_to_equity", label: "Debt/Equity" },
                { key: "interest_coverage", label: "Interest Coverage" },
                { key: "dscr", label: "DSCR" },
                { key: "gross_margin", label: "Gross Margin" },
                { key: "operating_margin", label: "Operating Margin" },
                { key: "net_margin", label: "Net Margin" },
                { key: "roe", label: "ROE" },
                { key: "roa", label: "ROA" },
                { key: "dso", label: "DSO (days)" },
              ].map((metric) => (
                <tr key={metric.key} className="border-b border-gray-800">
                  <td className="py-2 px-3 text-gray-300">{metric.label}</td>
                  {analysis.financial_ratios.map((r: RatioRow) => {
                    const val = r[metric.key as keyof RatioRow] as number;
                    const display = metric.key.includes("margin") || metric.key === "roe" || metric.key === "roa"
                      ? `${(val * 100).toFixed(1)}%`
                      : metric.key === "dso"
                        ? val.toFixed(0)
                        : val.toFixed(2) + "x";
                    return <td key={r.fiscal_year} className="text-right py-2 px-3">{display}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "stress" && analysis.stress_test && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 text-center">
              <p className="text-xs text-gray-400">Base Case DSCR</p>
              <p className="text-3xl font-bold text-blue-400">{analysis.stress_test.base_case_dscr.toFixed(2)}x</p>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 text-center">
              <p className="text-xs text-gray-400">Worst Case DSCR</p>
              <p className={`text-3xl font-bold ${analysis.stress_test.worst_case_dscr >= 1.0 ? "text-emerald-400" : "text-red-400"}`}>
                {analysis.stress_test.worst_case_dscr.toFixed(2)}x
              </p>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 text-center">
              <p className="text-xs text-gray-400">Overall</p>
              <p className={`text-xl font-bold ${analysis.stress_test.passes_all_scenarios ? "text-emerald-400" : "text-red-400"}`}>
                {analysis.stress_test.passes_all_scenarios ? "PASS" : "FAIL"}
              </p>
            </div>
          </div>

          <div className="bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-700">
                  <th className="text-left py-3 px-4 text-gray-400">Scenario</th>
                  <th className="text-right py-3 px-4 text-gray-400">Stressed DSCR</th>
                  <th className="text-center py-3 px-4 text-gray-400">Result</th>
                </tr>
              </thead>
              <tbody>
                {analysis.stress_test.scenarios.map((s: StressScenario, i: number) => (
                  <tr key={i} className="border-b border-gray-800">
                    <td className="py-2 px-4 text-gray-300">{s.scenario_name}</td>
                    <td className="text-right py-2 px-4">{s.stressed_dscr.toFixed(2)}x</td>
                    <td className="text-center py-2 px-4">
                      <span className={`text-xs font-medium ${s.passes_minimum_dscr ? "text-emerald-400" : "text-red-400"}`}>
                        {s.passes_minimum_dscr ? "PASS" : "FAIL"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-sm text-gray-400">{analysis.stress_test.overall_assessment}</p>
        </div>
      )}

      {tab === "narrative" && (
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
          <div className="prose prose-invert max-w-none text-sm whitespace-pre-wrap text-gray-300">
            {analysis.agent_narrative || "No narrative available."}
          </div>
        </div>
      )}
    </div>
  );
}
