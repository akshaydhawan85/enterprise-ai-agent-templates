import React, { useState } from "react";
import type { ValidationResult, ValidationSeverity } from "../types";

const SAMPLE_RESULTS: ValidationResult[] = [
  { rule_id: "IR001", rule_name: "Balance sheet equation: Assets = Liabilities + Equity", category: "intra_report", severity: "error", passed: true, schedule_name: "RC" },
  { rule_id: "IR002", rule_name: "Total assets = sum of asset line items", category: "intra_report", severity: "error", passed: true, schedule_name: "RC" },
  { rule_id: "IR003", rule_name: "Net income computation check", category: "intra_report", severity: "error", passed: true, schedule_name: "RI" },
  { rule_id: "IR004", rule_name: "Tier 1 = CET1 + Additional Tier 1", category: "intra_report", severity: "error", passed: true, schedule_name: "RC-R" },
  { rule_id: "IR006", rule_name: "Net loans = Gross loans - ALLL", category: "intra_report", severity: "error", passed: false, expected_value: "28500000000", actual_value: "28300000000", message: "Net loans mismatch of -200000000", schedule_name: "RC-C" },
  { rule_id: "TR001_total_assets", rule_name: "Trend analysis: total_assets period-over-period change", category: "trend_analysis", severity: "warning", passed: false, expected_value: "<=10% change", actual_value: "12.5% change", message: "total_assets changed by 12.5%" },
  { rule_id: "RS001", rule_name: "NIM reasonableness (1-5%)", category: "reasonableness", severity: "warning", passed: true, expected_value: "1.0% - 5.0%", actual_value: "3.2%" },
  { rule_id: "RS002", rule_name: "Efficiency ratio reasonableness (40-90%)", category: "reasonableness", severity: "warning", passed: true, expected_value: "40% - 90%", actual_value: "62.5%" },
  { rule_id: "CL001", rule_name: "RWA computation from standardized approach", category: "calculation", severity: "error", passed: true, schedule_name: "RC-R" },
  { rule_id: "XB001", rule_name: "XBRL: Required context present", category: "xbrl", severity: "error", passed: true },
  { rule_id: "XR001", rule_name: "Call Report total assets = FR Y-9C total assets", category: "inter_report", severity: "error", passed: false, expected_value: "50000000000", actual_value: "49800000000", message: "Cross-report asset mismatch: -200000000" },
];

const CATEGORIES = ["all", "intra_report", "inter_report", "trend_analysis", "reasonableness", "xbrl", "calculation"];

export default function ValidationResults() {
  const [filter, setFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState<"all" | ValidationSeverity>("all");

  const filtered = SAMPLE_RESULTS.filter((r) => {
    if (filter !== "all" && r.category !== filter) return false;
    if (severityFilter !== "all" && r.severity !== severityFilter) return false;
    return true;
  });

  const passed = SAMPLE_RESULTS.filter((r) => r.passed).length;
  const failed = SAMPLE_RESULTS.filter((r) => !r.passed && r.severity === "error").length;
  const warnings = SAMPLE_RESULTS.filter((r) => !r.passed && r.severity === "warning").length;
  const score = Math.round((1 - (failed + warnings * 0.5) / SAMPLE_RESULTS.length) * 100 * 10) / 10;

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Data Validation Results</h2>
      <p className="text-gray-500 mb-6">Quality checks across all validation categories</p>

      {/* Summary */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4 text-center">
          <p className="text-2xl font-bold text-regulatory-700">{SAMPLE_RESULTS.length}</p>
          <p className="text-xs text-gray-500">Total Rules</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 text-center">
          <p className="text-2xl font-bold text-green-600">{passed}</p>
          <p className="text-xs text-gray-500">Passed</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 text-center">
          <p className="text-2xl font-bold text-red-600">{failed}</p>
          <p className="text-xs text-gray-500">Failed</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 text-center">
          <p className="text-2xl font-bold text-yellow-600">{warnings}</p>
          <p className="text-xs text-gray-500">Warnings</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4 text-center">
          <p className={`text-2xl font-bold ${score >= 90 ? "text-green-600" : score >= 70 ? "text-yellow-600" : "text-red-600"}`}>{score}</p>
          <p className="text-xs text-gray-500">Quality Score</p>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-lg shadow p-4 mb-4 flex flex-wrap gap-2">
        {CATEGORIES.map((cat) => (
          <button
            key={cat}
            onClick={() => setFilter(cat)}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              filter === cat ? "bg-regulatory-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            }`}
          >
            {cat === "all" ? "All" : cat.replace(/_/g, " ")}
          </button>
        ))}
        <span className="border-l border-gray-300 mx-2" />
        {(["all", "error", "warning", "info"] as const).map((sev) => (
          <button
            key={sev}
            onClick={() => setSeverityFilter(sev)}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              severityFilter === sev ? "bg-regulatory-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            }`}
          >
            {sev === "all" ? "All Severity" : sev}
          </button>
        ))}
      </div>

      {/* Results Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 text-gray-500 font-medium">Status</th>
              <th className="text-left px-4 py-3 text-gray-500 font-medium">Rule</th>
              <th className="text-left px-4 py-3 text-gray-500 font-medium">Category</th>
              <th className="text-left px-4 py-3 text-gray-500 font-medium">Severity</th>
              <th className="text-left px-4 py-3 text-gray-500 font-medium">Details</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.rule_id} className="border-t border-gray-50 hover:bg-gray-50">
                <td className="px-4 py-3">
                  {r.passed ? (
                    <span className="w-6 h-6 inline-flex items-center justify-center rounded-full bg-green-100 text-green-600 text-xs">P</span>
                  ) : (
                    <span className="w-6 h-6 inline-flex items-center justify-center rounded-full bg-red-100 text-red-600 text-xs">F</span>
                  )}
                </td>
                <td className="px-4 py-3">
                  <p className="font-medium text-gray-900">{r.rule_name}</p>
                  <p className="text-xs text-gray-400">{r.rule_id}{r.schedule_name ? ` | ${r.schedule_name}` : ""}</p>
                </td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 bg-gray-100 rounded text-xs">{r.category.replace(/_/g, " ")}</span>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded text-xs ${
                    r.severity === "error" ? "bg-red-100 text-red-700" : r.severity === "warning" ? "bg-yellow-100 text-yellow-700" : "bg-blue-100 text-blue-700"
                  }`}>
                    {r.severity}
                  </span>
                </td>
                <td className="px-4 py-3 text-gray-500 text-xs max-w-xs truncate">{r.message || (r.passed ? "Passed" : `Expected: ${r.expected_value}, Actual: ${r.actual_value}`)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
