import { useState, useEffect } from "react";
import { getRecentAudit } from "../api";
import type { AuditEntry } from "../types";

const actionColors: Record<string, string> = {
  create: "bg-green-100 text-green-700",
  update: "bg-blue-100 text-blue-700",
  delete: "bg-red-100 text-red-700",
  status_change: "bg-purple-100 text-purple-700",
  review_decision: "bg-indigo-100 text-indigo-700",
  inspection_result: "bg-orange-100 text-orange-700",
  fee_calculation: "bg-yellow-100 text-yellow-700",
  payment: "bg-emerald-100 text-emerald-700",
  ai_analysis: "bg-cyan-100 text-cyan-700",
};

export default function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getRecentAudit(100)
      .then(({ data }) => setEntries(data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h2 className="text-2xl font-bold text-gov-900 mb-6">Audit Log</h2>

      {loading ? (
        <p className="text-gray-400">Loading audit entries...</p>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gov-50 text-gov-700">
              <tr>
                <th className="px-4 py-3 text-left">Timestamp</th>
                <th className="px-4 py-3 text-left">Action</th>
                <th className="px-4 py-3 text-left">Entity</th>
                <th className="px-4 py-3 text-left">User</th>
                <th className="px-4 py-3 text-left">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {entries.map((entry) => (
                <tr key={entry.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-gray-500 text-xs font-mono">{new Date(entry.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${actionColors[entry.action] || "bg-gray-100"}`}>
                      {entry.action}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <span className="font-medium">{entry.entity_type}</span>
                    <span className="text-gray-400 ml-1">{entry.entity_id.slice(0, 8)}</span>
                  </td>
                  <td className="px-4 py-3 text-xs text-gray-600">{entry.user_email || "-"}</td>
                  <td className="px-4 py-3 text-xs text-gray-500 max-w-xs truncate">{entry.details ? JSON.stringify(entry.details) : "-"}</td>
                </tr>
              ))}
              {entries.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No audit entries found</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
