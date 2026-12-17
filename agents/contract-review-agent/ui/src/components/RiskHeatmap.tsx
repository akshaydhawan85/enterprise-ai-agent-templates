import React, { useEffect, useState } from "react";
import { getRiskSummary } from "../api";
import type { RiskSummary, RiskLevel, RISK_COLORS } from "../types";

interface Props {
  contractId: string;
}

const LEVEL_COLORS: Record<RiskLevel, string> = {
  critical: "bg-red-500",
  high: "bg-orange-500",
  medium: "bg-amber-500",
  low: "bg-lime-500",
  acceptable: "bg-green-500",
};

const LEVEL_TEXT: Record<RiskLevel, string> = {
  critical: "bg-red-100 text-red-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-amber-100 text-amber-800",
  low: "bg-lime-100 text-lime-800",
  acceptable: "bg-green-100 text-green-800",
};

export function RiskHeatmap({ contractId }: Props) {
  const [summary, setSummary] = useState<RiskSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getRiskSummary(contractId)
      .then((data) => setSummary(data as RiskSummary))
      .finally(() => setLoading(false));
  }, [contractId]);

  if (loading) return <p className="text-gray-500">Loading risk analysis...</p>;
  if (!summary) return <p className="text-red-500">Risk data unavailable</p>;

  const sections = Object.entries(summary.section_breakdown).sort(([, a], [, b]) => b - a);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Risk Assessment</h2>
        <span className={`px-3 py-1 rounded font-semibold text-sm ${LEVEL_TEXT[summary.overall_level]}`}>
          {summary.overall_level.toUpperCase()} ({(summary.overall_score * 100).toFixed(0)}%)
        </span>
      </div>

      {/* Risk level distribution */}
      <div className="bg-white rounded-lg border p-4">
        <h3 className="text-sm font-semibold text-gray-600 mb-3">Risk Distribution</h3>
        <div className="flex gap-3">
          {(["critical", "high", "medium", "low", "acceptable"] as RiskLevel[]).map((level) => {
            const count = summary[`${level}_count` as keyof RiskSummary] as number;
            return (
              <div key={level} className="flex-1 text-center">
                <div className={`h-24 rounded flex items-end justify-center ${LEVEL_COLORS[level]} bg-opacity-20`}>
                  <div
                    className={`w-full rounded ${LEVEL_COLORS[level]}`}
                    style={{ height: `${Math.max(count * 15, 4)}%` }}
                  />
                </div>
                <p className="mt-1 text-xs font-medium capitalize">{level}</p>
                <p className="text-lg font-bold">{count}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section heatmap */}
      <div className="bg-white rounded-lg border p-4">
        <h3 className="text-sm font-semibold text-gray-600 mb-3">Risk by Section</h3>
        <div className="grid grid-cols-2 gap-2">
          {sections.map(([section, score]) => {
            const pct = Math.round(score * 100);
            const color = score >= 0.8 ? "bg-red-500" : score >= 0.6 ? "bg-orange-500" :
              score >= 0.4 ? "bg-amber-500" : score >= 0.2 ? "bg-lime-500" : "bg-green-500";
            return (
              <div key={section} className="flex items-center gap-2">
                <span className="text-xs w-28 capitalize">{section}</span>
                <div className="flex-1 bg-gray-100 rounded h-4 overflow-hidden">
                  <div className={`h-full ${color} rounded`} style={{ width: `${pct}%` }} />
                </div>
                <span className="text-xs font-mono w-10 text-right">{pct}%</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Top risks */}
      <div className="bg-white rounded-lg border p-4">
        <h3 className="text-sm font-semibold text-gray-600 mb-3">Top Risks</h3>
        <div className="space-y-2">
          {summary.top_risks.slice(0, 10).map((risk) => (
            <div key={risk.id} className="flex items-start gap-3 text-sm p-2 rounded bg-gray-50">
              <span className={`px-2 py-0.5 rounded text-xs font-medium flex-shrink-0 ${LEVEL_TEXT[risk.risk_level]}`}>
                {risk.risk_level}
              </span>
              <div>
                <p className="font-medium">{risk.description}</p>
                {risk.recommendation && (
                  <p className="text-gray-500 text-xs mt-0.5">{risk.recommendation}</p>
                )}
              </div>
              <span className="ml-auto text-gray-400 text-xs">{(risk.score * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
