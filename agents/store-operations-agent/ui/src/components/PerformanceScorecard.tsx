import React, { useEffect, useState } from "react";
import { fetchScorecard } from "../api";
import type { Scorecard } from "../types";

interface Props {
  storeId: string;
}

const KPI_LABELS: Record<string, string> = {
  total_sales: "Total Sales",
  avg_daily_sales: "Avg Daily Sales",
  sales_per_sqft: "Sales / Sqft",
  sales_per_labor_hour: "Sales / Labor Hour",
  comp_sales: "Comp Sales %",
  total_traffic: "Total Traffic",
  avg_daily_traffic: "Avg Daily Traffic",
  conversion_rate: "Conversion Rate",
  upt: "Units per Transaction",
  atv: "Avg Transaction Value",
  labor_pct: "Labor % of Sales",
  total_labor_hours: "Total Labor Hours",
  total_labor_cost: "Total Labor Cost",
  shrinkage_pct: "Shrinkage %",
  total_shrinkage: "Total Shrinkage",
  csat: "CSAT Score",
  safety_rate: "Safety Rate (OSHA)",
  safety_incidents: "Safety Incidents",
};

function scoreColor(score: number): string {
  if (score >= 75) return "text-green-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

function scoreBg(score: number): string {
  if (score >= 75) return "bg-green-100";
  if (score >= 50) return "bg-amber-100";
  return "bg-red-100";
}

function formatKpiValue(key: string, value: number | null): string {
  if (value === null || value === undefined) return "--";
  if (key.includes("sales") || key.includes("cost") || key.includes("shrinkage") || key === "atv" || key === "sales_per_sqft" || key === "sales_per_labor_hour") {
    return `$${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  }
  if (key.includes("pct") || key === "conversion_rate" || key === "comp_sales") {
    return `${value}%`;
  }
  if (key === "csat" || key === "upt" || key === "safety_rate") {
    return value.toFixed(2);
  }
  return value.toLocaleString();
}

export function PerformanceScorecard({ storeId }: Props) {
  const [scorecard, setScorecard] = useState<Scorecard | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchScorecard(storeId)
      .then(setScorecard)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [storeId]);

  if (loading) return <p className="text-gray-400 p-4">Calculating scorecard...</p>;
  if (!scorecard) return <p className="text-gray-400 p-4">No performance data available.</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">{scorecard.store_name} - Performance Scorecard</h2>
          <p className="text-sm text-gray-500">
            Period: {scorecard.period.from} to {scorecard.period.to}
          </p>
        </div>
        <div className={`text-center px-6 py-3 rounded-lg ${scoreBg(scorecard.composite_score)}`}>
          <p className="text-xs text-gray-600 font-medium">Composite Score</p>
          <p className={`text-3xl font-bold ${scoreColor(scorecard.composite_score)}`}>
            {scorecard.composite_score}
          </p>
          <p className="text-xs text-gray-500">out of 100</p>
        </div>
      </div>

      {/* Peer ranking */}
      {scorecard.peer_ranking && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 flex items-center justify-between">
          <div>
            <p className="font-medium text-blue-900">District Ranking: {scorecard.peer_ranking.district}</p>
            <p className="text-sm text-blue-700">
              Rank #{scorecard.peer_ranking.rank} of {scorecard.peer_ranking.total_peers} stores
            </p>
          </div>
          <div className="text-right">
            <p className="text-2xl font-bold text-blue-700">{scorecard.peer_ranking.percentile}th</p>
            <p className="text-xs text-blue-600">percentile</p>
          </div>
        </div>
      )}

      {/* KPI grid */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="px-4 py-3 border-b border-gray-200">
          <h3 className="font-medium text-gray-900">Key Performance Indicators</h3>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-px bg-gray-200">
          {Object.entries(scorecard.kpis)
            .filter(([key]) => key !== "days_in_period")
            .map(([key, value]) => (
              <div key={key} className="bg-white p-4">
                <p className="text-xs text-gray-500">{KPI_LABELS[key] || key}</p>
                <p className="text-lg font-semibold text-gray-900 mt-1">
                  {formatKpiValue(key, value as number | null)}
                </p>
              </div>
            ))}
        </div>
      </div>

      {/* Recommendations */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
        <h3 className="font-medium text-gray-900 mb-3">Recommendations</h3>
        <ul className="space-y-2">
          {scorecard.recommendations.map((rec, i) => (
            <li key={i} className="text-sm text-gray-700 pl-4 border-l-2 border-primary-400">
              {rec}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
