import React, { useState } from "react";
import type { FilingDeadline } from "../types";

const ALL_DEADLINES: FilingDeadline[] = [
  { report_type: "FR_2052A", regulator: "Federal Reserve", frequency: "monthly", deadline: "2026-12-15", days_remaining: 35, is_overdue: false, grace_period_days: 5, penalty_description: "Enhanced supervisory scrutiny." },
  { report_type: "FFIEC_031", regulator: "FDIC/OCC/Federal Reserve", frequency: "quarterly", deadline: "2027-01-30", days_remaining: 81, is_overdue: false, grace_period_days: 15, penalty_description: "Late filing penalty: up to $1M/day." },
  { report_type: "FFIEC_041", regulator: "FDIC/OCC/Federal Reserve", frequency: "quarterly", deadline: "2027-01-30", days_remaining: 81, is_overdue: false, grace_period_days: 15, penalty_description: "Late filing penalty: up to $1M/day." },
  { report_type: "FR_Y9C", regulator: "Federal Reserve", frequency: "quarterly", deadline: "2027-02-09", days_remaining: 91, is_overdue: false, grace_period_days: 10, penalty_description: "Subject to Federal Reserve enforcement actions." },
  { report_type: "FR_2052A", regulator: "Federal Reserve", frequency: "monthly", deadline: "2027-01-15", days_remaining: 66, is_overdue: false, grace_period_days: 5 },
  { report_type: "FR_Y14Q", regulator: "Federal Reserve", frequency: "quarterly", deadline: "2027-02-14", days_remaining: 96, is_overdue: false, grace_period_days: 5 },
  { report_type: "CCAR", regulator: "Federal Reserve", frequency: "annual", deadline: "2027-04-05", days_remaining: 146, is_overdue: false, grace_period_days: 0, penalty_description: "Capital distribution restrictions." },
];

export default function FilingCalendar() {
  const [view, setView] = useState<"list" | "timeline">("list");

  const urgencyColor = (days: number) => {
    if (days <= 7) return "bg-red-100 text-red-700 border-red-200";
    if (days <= 30) return "bg-yellow-100 text-yellow-700 border-yellow-200";
    return "bg-green-100 text-green-700 border-green-200";
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Filing Calendar</h2>
          <p className="text-gray-500 mt-1">Regulatory filing deadlines and reminders</p>
        </div>
        <div className="flex bg-gray-100 rounded-lg p-0.5">
          <button
            onClick={() => setView("list")}
            className={`px-4 py-1.5 rounded text-sm ${view === "list" ? "bg-white shadow text-gray-900" : "text-gray-500"}`}
          >
            List
          </button>
          <button
            onClick={() => setView("timeline")}
            className={`px-4 py-1.5 rounded text-sm ${view === "timeline" ? "bg-white shadow text-gray-900" : "text-gray-500"}`}
          >
            Timeline
          </button>
        </div>
      </div>

      {view === "list" ? (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="text-left px-4 py-3 text-gray-500">Report</th>
                <th className="text-left px-4 py-3 text-gray-500">Regulator</th>
                <th className="text-left px-4 py-3 text-gray-500">Frequency</th>
                <th className="text-left px-4 py-3 text-gray-500">Deadline</th>
                <th className="text-left px-4 py-3 text-gray-500">Days Left</th>
                <th className="text-left px-4 py-3 text-gray-500">Grace Period</th>
                <th className="text-left px-4 py-3 text-gray-500">Penalty</th>
              </tr>
            </thead>
            <tbody>
              {ALL_DEADLINES.sort((a, b) => a.days_remaining - b.days_remaining).map((d, i) => (
                <tr key={i} className="border-t border-gray-50 hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium">{d.report_type.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3 text-gray-500">{d.regulator}</td>
                  <td className="px-4 py-3">
                    <span className="px-2 py-0.5 bg-gray-100 rounded text-xs">{d.frequency}</span>
                  </td>
                  <td className="px-4 py-3">{d.deadline}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs border ${urgencyColor(d.days_remaining)}`}>
                      {d.days_remaining} days
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500">{d.grace_period_days} days</td>
                  <td className="px-4 py-3 text-gray-500 text-xs max-w-xs truncate">{d.penalty_description || "N/A"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="relative">
            <div className="absolute left-4 top-0 bottom-0 w-0.5 bg-gray-200" />
            {ALL_DEADLINES.sort((a, b) => a.days_remaining - b.days_remaining).map((d, i) => (
              <div key={i} className="relative pl-10 pb-6">
                <div className={`absolute left-2.5 w-3 h-3 rounded-full border-2 border-white ${
                  d.days_remaining <= 30 ? "bg-yellow-500" : "bg-regulatory-500"
                }`} />
                <div className="flex items-start justify-between">
                  <div>
                    <p className="font-medium text-gray-900">{d.report_type.replace(/_/g, " ")}</p>
                    <p className="text-sm text-gray-500">{d.regulator} | {d.frequency}</p>
                  </div>
                  <div className="text-right">
                    <p className="font-medium">{d.deadline}</p>
                    <p className={`text-sm ${d.days_remaining <= 30 ? "text-yellow-600" : "text-gray-400"}`}>
                      {d.days_remaining} days remaining
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
