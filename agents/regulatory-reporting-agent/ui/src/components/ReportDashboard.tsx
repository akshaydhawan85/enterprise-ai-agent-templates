import React, { useEffect, useState } from "react";
import type { FilingDeadline, ValidationSummary, CapitalRatios as CapitalRatiosType } from "../types";

interface DashboardProps {
  onNavigate: (page: string) => void;
}

const SAMPLE_DEADLINES: FilingDeadline[] = [
  { report_type: "FFIEC_031", regulator: "FDIC/OCC/Federal Reserve", frequency: "quarterly", deadline: "2027-01-30", days_remaining: 81, is_overdue: false, grace_period_days: 15, penalty_description: "Late filing penalty: up to $1M/day." },
  { report_type: "FR_Y9C", regulator: "Federal Reserve", frequency: "quarterly", deadline: "2027-02-09", days_remaining: 91, is_overdue: false, grace_period_days: 10, penalty_description: "Subject to Federal Reserve enforcement actions." },
  { report_type: "FR_2052A", regulator: "Federal Reserve", frequency: "monthly", deadline: "2026-12-15", days_remaining: 35, is_overdue: false, grace_period_days: 5 },
];

const COMPLETION_DATA = [
  { name: "Call Report Q3", status: "filed", completion: 100 },
  { name: "FR Y-9C Q3", status: "approved", completion: 95 },
  { name: "FR 2052a Nov", status: "validation", completion: 75 },
  { name: "Call Report Q4", status: "data_collection", completion: 30 },
  { name: "CCAR 2027", status: "draft", completion: 10 },
];

export default function ReportDashboard({ onNavigate }: DashboardProps) {
  const statusColor = (status: string) => {
    switch (status) {
      case "filed": case "accepted": return "bg-green-100 text-green-800";
      case "approved": return "bg-blue-100 text-blue-800";
      case "validation": case "review": return "bg-yellow-100 text-yellow-800";
      case "data_collection": return "bg-orange-100 text-orange-800";
      default: return "bg-gray-100 text-gray-800";
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Regulatory Reporting Dashboard</h2>
          <p className="text-gray-500 mt-1">Overview of reports, filings, and compliance status</p>
        </div>
        <button
          onClick={() => onNavigate("builder")}
          className="bg-regulatory-600 text-white px-4 py-2 rounded-lg hover:bg-regulatory-700 transition-colors"
        >
          New Report
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Upcoming Filings</p>
          <p className="text-3xl font-bold text-regulatory-700 mt-1">{SAMPLE_DEADLINES.length}</p>
          <p className="text-xs text-gray-400 mt-2">Next 90 days</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Data Quality Score</p>
          <p className="text-3xl font-bold text-green-600 mt-1">94.2</p>
          <p className="text-xs text-gray-400 mt-2">Across all active reports</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">CET1 Ratio</p>
          <p className="text-3xl font-bold text-regulatory-700 mt-1">12.8%</p>
          <p className="text-xs text-green-500 mt-2">Above 4.5% minimum</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">LCR</p>
          <p className="text-3xl font-bold text-regulatory-700 mt-1">135%</p>
          <p className="text-xs text-green-500 mt-2">Above 100% minimum</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Report Completion */}
        <div className="bg-white rounded-lg shadow">
          <div className="p-4 border-b border-gray-100">
            <h3 className="font-semibold text-gray-900">Report Completion</h3>
          </div>
          <div className="p-4 space-y-4">
            {COMPLETION_DATA.map((report) => (
              <div key={report.name}>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-700">{report.name}</span>
                  <span className={`px-2 py-0.5 rounded-full text-xs ${statusColor(report.status)}`}>
                    {report.status.replace("_", " ")}
                  </span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full transition-all ${
                      report.completion === 100 ? "bg-green-500" : "bg-regulatory-500"
                    }`}
                    style={{ width: `${report.completion}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Upcoming Deadlines */}
        <div className="bg-white rounded-lg shadow">
          <div className="p-4 border-b border-gray-100 flex justify-between items-center">
            <h3 className="font-semibold text-gray-900">Upcoming Deadlines</h3>
            <button
              onClick={() => onNavigate("calendar")}
              className="text-sm text-regulatory-600 hover:text-regulatory-700"
            >
              View All
            </button>
          </div>
          <div className="p-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-500 text-left">
                  <th className="pb-2">Report</th>
                  <th className="pb-2">Deadline</th>
                  <th className="pb-2">Days Left</th>
                </tr>
              </thead>
              <tbody>
                {SAMPLE_DEADLINES.map((d, i) => (
                  <tr key={i} className="border-t border-gray-50">
                    <td className="py-2 font-medium text-gray-700">{d.report_type.replace("_", " ")}</td>
                    <td className="py-2 text-gray-500">{d.deadline}</td>
                    <td className="py-2">
                      <span className={`px-2 py-0.5 rounded-full text-xs ${
                        d.days_remaining <= 14 ? "bg-red-100 text-red-700" :
                        d.days_remaining <= 30 ? "bg-yellow-100 text-yellow-700" :
                        "bg-green-100 text-green-700"
                      }`}>
                        {d.days_remaining} days
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
