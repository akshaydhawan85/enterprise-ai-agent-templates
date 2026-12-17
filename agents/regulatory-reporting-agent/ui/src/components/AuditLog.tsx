import React, { useState } from "react";
import type { AuditEntry } from "../types";

const SAMPLE_ENTRIES: AuditEntry[] = [
  { id: "1", user_id: "analyst-1", action: "generate", resource_type: "report", resource_id: "rpt-001", details: { report_type: "FFIEC_031", quality_score: 94.2 }, timestamp: "2026-11-10T14:30:00Z" },
  { id: "2", user_id: "analyst-1", action: "validate", resource_type: "report", resource_id: "rpt-001", details: { rules_run: 25, passed: 22, failed: 3 }, timestamp: "2026-11-10T14:32:00Z" },
  { id: "3", user_id: "reviewer-1", action: "approve", resource_type: "report", resource_id: "rpt-001", details: { approved_by: "Jane Smith" }, timestamp: "2026-11-10T15:00:00Z" },
  { id: "4", user_id: "analyst-1", action: "create", resource_type: "filing", resource_id: "fil-001", details: { filing_type: "XBRL" }, timestamp: "2026-11-10T15:05:00Z" },
  { id: "5", user_id: "analyst-1", action: "export", resource_type: "filing", resource_id: "fil-001", details: { format: "XBRL", size_bytes: 245000 }, timestamp: "2026-11-10T15:10:00Z" },
  { id: "6", user_id: "compliance-1", action: "submit", resource_type: "filing", resource_id: "fil-001", details: { submission_id: "SUB-20261110-001" }, timestamp: "2026-11-10T16:00:00Z" },
  { id: "7", user_id: "system", action: "stress_test", resource_type: "report", resource_id: "rpt-002", details: { scenario: "severely_adverse", passes: true }, timestamp: "2026-11-09T10:00:00Z" },
  { id: "8", user_id: "analyst-2", action: "update", resource_type: "report", resource_id: "rpt-003", details: { fields_changed: ["total_assets", "securities"] }, timestamp: "2026-11-09T09:30:00Z" },
  { id: "9", user_id: "reviewer-1", action: "reject", resource_type: "report", resource_id: "rpt-003", details: { reason: "Data quality issues in RC-C schedule" }, timestamp: "2026-11-09T11:00:00Z" },
  { id: "10", user_id: "analyst-2", action: "amend", resource_type: "filing", resource_id: "fil-002", details: { amendment_number: 1, reason: "Corrected loan classification" }, timestamp: "2026-11-08T14:00:00Z" },
];

const actionColor = (action: string) => {
  switch (action) {
    case "create": case "generate": return "bg-blue-100 text-blue-700";
    case "approve": return "bg-green-100 text-green-700";
    case "reject": return "bg-red-100 text-red-700";
    case "submit": return "bg-purple-100 text-purple-700";
    case "validate": return "bg-cyan-100 text-cyan-700";
    case "update": case "amend": return "bg-yellow-100 text-yellow-700";
    case "export": return "bg-gray-100 text-gray-700";
    case "stress_test": return "bg-orange-100 text-orange-700";
    default: return "bg-gray-100 text-gray-700";
  }
};

export default function AuditLog() {
  const [filter, setFilter] = useState<string>("all");

  const filtered = filter === "all" ? SAMPLE_ENTRIES : SAMPLE_ENTRIES.filter((e) => e.resource_type === filter);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-900 mb-2">Audit Log</h2>
      <p className="text-gray-500 mb-6">SOX-compliant audit trail for all regulatory actions</p>

      {/* Filters */}
      <div className="flex gap-2 mb-4">
        {["all", "report", "filing"].map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`px-4 py-1.5 rounded-full text-sm ${
              filter === f ? "bg-regulatory-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            }`}
          >
            {f === "all" ? "All" : f.charAt(0).toUpperCase() + f.slice(1) + "s"}
          </button>
        ))}
      </div>

      {/* Log entries */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 text-gray-500">Timestamp</th>
              <th className="text-left px-4 py-3 text-gray-500">User</th>
              <th className="text-left px-4 py-3 text-gray-500">Action</th>
              <th className="text-left px-4 py-3 text-gray-500">Resource</th>
              <th className="text-left px-4 py-3 text-gray-500">Details</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((entry) => (
              <tr key={entry.id} className="border-t border-gray-50 hover:bg-gray-50">
                <td className="px-4 py-2 text-gray-500 font-mono text-xs">
                  {new Date(entry.timestamp).toLocaleString()}
                </td>
                <td className="px-4 py-2 font-medium">{entry.user_id}</td>
                <td className="px-4 py-2">
                  <span className={`px-2 py-0.5 rounded text-xs ${actionColor(entry.action)}`}>
                    {entry.action}
                  </span>
                </td>
                <td className="px-4 py-2">
                  <span className="text-gray-500">{entry.resource_type}</span>
                  {entry.resource_id && <span className="ml-1 font-mono text-xs text-gray-400">{entry.resource_id}</span>}
                </td>
                <td className="px-4 py-2 text-gray-500 text-xs max-w-xs truncate">
                  {entry.details ? JSON.stringify(entry.details) : "-"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
