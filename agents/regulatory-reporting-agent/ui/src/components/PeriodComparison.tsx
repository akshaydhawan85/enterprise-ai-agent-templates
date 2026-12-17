import React from "react";
import type { VarianceItem } from "../types";

const VARIANCES: VarianceItem[] = [
  { field: "total_assets", schedule: "RC", current_value: 50000000000, prior_value: 47500000000, absolute_change: 2500000000, percentage_change: 5.26, requires_explanation: false },
  { field: "total_liabilities", schedule: "RC", current_value: 44000000000, prior_value: 42000000000, absolute_change: 2000000000, percentage_change: 4.76, requires_explanation: false },
  { field: "total_equity", schedule: "RC", current_value: 6000000000, prior_value: 5500000000, absolute_change: 500000000, percentage_change: 9.09, requires_explanation: false },
  { field: "net_income", schedule: "RI", current_value: 500000000, prior_value: 420000000, absolute_change: 80000000, percentage_change: 19.05, requires_explanation: true },
  { field: "loans_and_leases", schedule: "RC-C", current_value: 30000000000, prior_value: 26000000000, absolute_change: 4000000000, percentage_change: 15.38, requires_explanation: true },
  { field: "total_deposits", schedule: "RC", current_value: 35000000000, prior_value: 33000000000, absolute_change: 2000000000, percentage_change: 6.06, requires_explanation: false },
  { field: "interest_income", schedule: "RI", current_value: 2000000000, prior_value: 1800000000, absolute_change: 200000000, percentage_change: 11.11, requires_explanation: true },
  { field: "interest_expense", schedule: "RI", current_value: 800000000, prior_value: 650000000, absolute_change: 150000000, percentage_change: 23.08, requires_explanation: true },
  { field: "net_interest_income", schedule: "RI", current_value: 1200000000, prior_value: 1150000000, absolute_change: 50000000, percentage_change: 4.35, requires_explanation: false },
  { field: "non_interest_income", schedule: "RI", current_value: 350000000, prior_value: 320000000, absolute_change: 30000000, percentage_change: 9.38, requires_explanation: false },
  { field: "non_interest_expense", schedule: "RI", current_value: 900000000, prior_value: 850000000, absolute_change: 50000000, percentage_change: 5.88, requires_explanation: false },
  { field: "cet1_ratio", schedule: "RC-R", current_value: 0.128, prior_value: 0.122, absolute_change: 0.006, percentage_change: 4.92, requires_explanation: false },
  { field: "tier1_ratio", schedule: "RC-R", current_value: 0.142, prior_value: 0.135, absolute_change: 0.007, percentage_change: 5.19, requires_explanation: false },
  { field: "total_capital_ratio", schedule: "RC-R", current_value: 0.163, prior_value: 0.155, absolute_change: 0.008, percentage_change: 5.16, requires_explanation: false },
];

function formatValue(field: string, value: number): string {
  if (field.includes("ratio")) return `${(value * 100).toFixed(2)}%`;
  if (Math.abs(value) >= 1_000_000_000) return `$${(value / 1_000_000_000).toFixed(1)}B`;
  if (Math.abs(value) >= 1_000_000) return `$${(value / 1_000_000).toFixed(1)}M`;
  return `$${value.toLocaleString()}`;
}

export default function PeriodComparison() {
  const material = VARIANCES.filter((v) => v.requires_explanation);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Period Comparison</h2>
      <p className="text-gray-500 mb-6">Side-by-side variance analysis: Q3 2026 vs Q2 2026</p>

      {/* Summary */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Fields Compared</p>
          <p className="text-2xl font-bold text-regulatory-700">{VARIANCES.length}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Material Variances (&gt;10%)</p>
          <p className="text-2xl font-bold text-yellow-600">{material.length}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-sm text-gray-500">Requires Explanation</p>
          <p className="text-2xl font-bold text-red-600">{material.length}</p>
        </div>
      </div>

      {/* Material Variances Alert */}
      {material.length > 0 && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 mb-6">
          <h3 className="font-semibold text-yellow-800 mb-2">Material Variances Requiring Explanation</h3>
          <ul className="space-y-1 text-sm text-yellow-700">
            {material.map((v) => (
              <li key={v.field}>
                <span className="font-medium">{v.field.replace(/_/g, " ")}:</span>{" "}
                {v.percentage_change > 0 ? "+" : ""}{v.percentage_change.toFixed(1)}% ({formatValue(v.field, v.absolute_change)} change)
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Comparison Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 text-gray-500">Field</th>
              <th className="text-left px-4 py-3 text-gray-500">Schedule</th>
              <th className="text-right px-4 py-3 text-gray-500">Current (Q3)</th>
              <th className="text-right px-4 py-3 text-gray-500">Prior (Q2)</th>
              <th className="text-right px-4 py-3 text-gray-500">Change</th>
              <th className="text-right px-4 py-3 text-gray-500">% Change</th>
              <th className="text-center px-4 py-3 text-gray-500">Flag</th>
            </tr>
          </thead>
          <tbody>
            {VARIANCES.map((v) => (
              <tr key={v.field} className={`border-t border-gray-50 ${v.requires_explanation ? "bg-yellow-50" : "hover:bg-gray-50"}`}>
                <td className="px-4 py-2 font-medium text-gray-900">{v.field.replace(/_/g, " ")}</td>
                <td className="px-4 py-2"><span className="px-2 py-0.5 bg-gray-100 rounded text-xs">{v.schedule}</span></td>
                <td className="px-4 py-2 text-right font-mono">{formatValue(v.field, v.current_value)}</td>
                <td className="px-4 py-2 text-right font-mono text-gray-500">{formatValue(v.field, v.prior_value)}</td>
                <td className={`px-4 py-2 text-right font-mono ${v.absolute_change >= 0 ? "text-green-600" : "text-red-600"}`}>
                  {v.absolute_change >= 0 ? "+" : ""}{formatValue(v.field, v.absolute_change)}
                </td>
                <td className={`px-4 py-2 text-right font-medium ${Math.abs(v.percentage_change) > 10 ? "text-yellow-600" : "text-gray-600"}`}>
                  {v.percentage_change > 0 ? "+" : ""}{v.percentage_change.toFixed(1)}%
                </td>
                <td className="px-4 py-2 text-center">
                  {v.requires_explanation && <span className="text-yellow-500 text-lg">!</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
