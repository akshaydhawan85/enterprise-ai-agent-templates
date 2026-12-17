import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import { analyzeShrinkage } from "../api";
import type { ShrinkageAnalysis } from "../types";

interface Props {
  storeId: string;
}

const CAUSE_COLORS: Record<string, string> = {
  external_theft: "#ef4444",
  internal_theft: "#f97316",
  admin_error: "#eab308",
  vendor_fraud: "#8b5cf6",
  damage: "#6b7280",
  unknown: "#94a3b8",
};

const CAUSE_LABELS: Record<string, string> = {
  external_theft: "External Theft",
  internal_theft: "Internal Theft",
  admin_error: "Admin Error",
  vendor_fraud: "Vendor Fraud",
  damage: "Damage",
  unknown: "Unknown",
};

export function ShrinkageReport({ storeId }: Props) {
  const [analysis, setAnalysis] = useState<ShrinkageAnalysis | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    analyzeShrinkage(storeId)
      .then(setAnalysis)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [storeId]);

  if (loading) return <p className="text-gray-400 p-4">Loading shrinkage analysis...</p>;
  if (!analysis) return <p className="text-gray-400 p-4">No data available.</p>;

  const causeData = Object.entries(analysis.by_cause).map(([cause, amount]) => ({
    name: CAUSE_LABELS[cause] || cause,
    value: amount,
    color: CAUSE_COLORS[cause] || "#94a3b8",
  }));

  const deptData = Object.entries(analysis.by_department)
    .sort((a, b) => b[1] - a[1])
    .map(([dept, amount]) => ({ department: dept, amount }));

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold text-gray-900">Shrinkage Analysis</h2>

      {/* Summary */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <p className="text-sm text-gray-500">Total Shrinkage</p>
          <p className="text-2xl font-bold text-red-600">${analysis.total_shrinkage.toLocaleString()}</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <p className="text-sm text-gray-500">Shrinkage Rate</p>
          <p className={`text-2xl font-bold ${analysis.shrinkage_pct_of_sales <= 1.4 ? "text-green-600" : "text-red-600"}`}>
            {analysis.shrinkage_pct_of_sales}%
          </p>
          <p className="text-xs text-gray-400">Industry avg: 1.4%</p>
        </div>
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <p className="text-sm text-gray-500">Risk Indicators</p>
          <p className={`text-2xl font-bold ${analysis.high_risk_indicators.length > 0 ? "text-amber-600" : "text-green-600"}`}>
            {analysis.high_risk_indicators.length}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* By Cause pie chart */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <h3 className="font-medium text-gray-900 mb-4">By Cause</h3>
          {causeData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={causeData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={90} label={(entry) => `${entry.name}: $${entry.value.toLocaleString()}`}>
                  {causeData.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip formatter={(value: number) => `$${value.toLocaleString()}`} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-400 text-sm">No data</p>
          )}
        </div>

        {/* By Department bar chart */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <h3 className="font-medium text-gray-900 mb-4">By Department</h3>
          {deptData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={deptData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="department" tick={{ fontSize: 12 }} />
                <YAxis tickFormatter={(v) => `$${v}`} />
                <Tooltip formatter={(value: number) => `$${value.toLocaleString()}`} />
                <Bar dataKey="amount" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-400 text-sm">No data</p>
          )}
        </div>
      </div>

      {/* Monthly trend */}
      {analysis.trend.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
          <h3 className="font-medium text-gray-900 mb-4">Monthly Trend</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={analysis.trend}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(v) => `$${v}`} />
              <Tooltip
                formatter={(value: number, name: string) =>
                  name === "amount" ? `$${value.toLocaleString()}` : value
                }
              />
              <Bar dataKey="amount" fill="#f97316" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* High risk indicators */}
      {analysis.high_risk_indicators.length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <h3 className="font-medium text-red-900 mb-2">High Risk Indicators</h3>
          <ul className="space-y-2">
            {analysis.high_risk_indicators.map((indicator, i) => (
              <li key={i} className="text-sm text-red-800 pl-4 border-l-2 border-red-400">
                {indicator}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Recommendations */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4">
        <h3 className="font-medium text-gray-900 mb-3">Recommendations</h3>
        <ul className="space-y-2">
          {analysis.recommendations.map((rec, i) => (
            <li key={i} className="text-sm text-gray-700 pl-4 border-l-2 border-primary-400">
              {rec}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
