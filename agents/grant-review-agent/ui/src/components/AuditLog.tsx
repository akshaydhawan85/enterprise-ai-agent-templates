import { useEffect, useState } from "react";
import { fetchAuditLogs } from "../api";
import type { AuditLogEntry } from "../types";

const ACTION_COLORS: Record<string, string> = {
  create: "text-green-600",
  update: "text-blue-600",
  delete: "text-red-600",
  status_change: "text-purple-600",
  score_submit: "text-indigo-600",
  eligibility_check: "text-yellow-600",
  compliance_check: "text-orange-600",
  coi_declaration: "text-pink-600",
  budget_analysis: "text-teal-600",
  narrative_assessment: "text-cyan-600",
  ranking: "text-violet-600",
  export: "text-gray-600",
};

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [resourceType, setResourceType] = useState("");
  const [limit, setLimit] = useState(100);

  useEffect(() => {
    setLoading(true);
    fetchAuditLogs({
      resource_type: resourceType || undefined,
      limit,
    })
      .then((res) => setLogs(res.data))
      .finally(() => setLoading(false));
  }, [resourceType, limit]);

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Audit Log</h1>

      <div className="flex gap-3 mb-6">
        <select
          className="border rounded-md px-3 py-1.5 text-sm"
          value={resourceType}
          onChange={(e) => setResourceType(e.target.value)}
        >
          <option value="">All Resources</option>
          <option value="program">Programs</option>
          <option value="application">Applications</option>
          <option value="review">Reviews</option>
          <option value="conflict">Conflicts</option>
          <option value="budget">Budgets</option>
        </select>
        <select
          className="border rounded-md px-3 py-1.5 text-sm"
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
        >
          <option value={50}>Last 50</option>
          <option value={100}>Last 100</option>
          <option value={200}>Last 200</option>
          <option value={500}>Last 500</option>
        </select>
      </div>

      {loading ? (
        <div className="text-center py-12 text-gray-500">Loading audit log...</div>
      ) : logs.length === 0 ? (
        <div className="text-center py-12 text-gray-500">No audit entries found.</div>
      ) : (
        <div className="bg-white border rounded-lg overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-gray-50 text-left">
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id} className="border-b last:border-0 hover:bg-gray-50">
                  <td className="px-4 py-2 text-xs text-gray-500 whitespace-nowrap">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-2">
                    <span className={`font-medium ${ACTION_COLORS[log.action] ?? "text-gray-600"}`}>
                      {log.action}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-gray-600">
                    {log.resource_type}/{log.resource_id.slice(0, 8)}
                  </td>
                  <td className="px-4 py-2 text-gray-500">
                    {log.user_id ? log.user_id.slice(0, 8) : "system"}
                  </td>
                  <td className="px-4 py-2 text-xs text-gray-400 max-w-xs truncate">
                    {log.details ? JSON.stringify(log.details) : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
