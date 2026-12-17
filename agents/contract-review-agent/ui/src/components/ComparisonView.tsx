import React, { useEffect, useState } from "react";
import { getComparison } from "../api";
import type { ComparisonResult } from "../types";

interface Props {
  contractId: string;
}

interface ComparisonReport {
  contract_id: string;
  comparisons: ComparisonResult[];
  overall_deviation: number;
  favorable_count: number;
  unfavorable_count: number;
  neutral_count: number;
}

const ASSESSMENT_COLORS: Record<string, string> = {
  above_market: "bg-green-100 text-green-800",
  at_market: "bg-blue-100 text-blue-800",
  below_market: "bg-amber-100 text-amber-800",
  significantly_below_market: "bg-red-100 text-red-800",
  neutral: "bg-gray-100 text-gray-800",
};

export function ComparisonView({ contractId }: Props) {
  const [report, setReport] = useState<ComparisonReport | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getComparison(contractId)
      .then((data) => setReport(data as ComparisonReport))
      .finally(() => setLoading(false));
  }, [contractId]);

  if (loading) return <p className="text-gray-500">Loading market comparison...</p>;
  if (!report) return <p className="text-red-500">Comparison data unavailable</p>;

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold">Market Comparison</h2>

      <div className="grid grid-cols-4 gap-4">
        <div className="bg-white border rounded-lg p-4 text-center">
          <p className="text-2xl font-bold">{report.overall_deviation.toFixed(1)}%</p>
          <p className="text-xs text-gray-500">Overall Deviation</p>
        </div>
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-center">
          <p className="text-2xl font-bold text-green-700">{report.favorable_count}</p>
          <p className="text-xs text-green-600">Favorable</p>
        </div>
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-center">
          <p className="text-2xl font-bold text-red-700">{report.unfavorable_count}</p>
          <p className="text-xs text-red-600">Unfavorable</p>
        </div>
        <div className="bg-gray-50 border rounded-lg p-4 text-center">
          <p className="text-2xl font-bold text-gray-700">{report.neutral_count}</p>
          <p className="text-xs text-gray-500">Neutral</p>
        </div>
      </div>

      <div className="space-y-2">
        {report.comparisons.map((comp, i) => (
          <div key={i} className="bg-white border rounded-lg p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="font-medium text-sm capitalize">
                {comp.clause_type.replace(/_/g, " ")}
              </span>
              <div className="flex items-center gap-2">
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${ASSESSMENT_COLORS[comp.assessment] || ASSESSMENT_COLORS.neutral}`}>
                  {comp.assessment.replace(/_/g, " ")}
                </span>
                <span className={`text-xs font-mono ${comp.deviation_pct > 0 ? "text-red-600" : comp.deviation_pct < 0 ? "text-green-600" : "text-gray-500"}`}>
                  {comp.deviation_pct > 0 ? "+" : ""}{comp.deviation_pct.toFixed(1)}%
                </span>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <span className="text-gray-500 font-semibold">Contract:</span>
                <p className="text-gray-700 mt-0.5">{comp.contract_value.slice(0, 150)}...</p>
              </div>
              <div>
                <span className="text-gray-500 font-semibold">Market Standard:</span>
                <p className="text-gray-700 mt-0.5">{comp.market_standard}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
