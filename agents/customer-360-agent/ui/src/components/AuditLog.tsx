import React, { useEffect, useState } from "react";
import { getAuditLogs } from "../api";
import type { AuditLogEntry, PaginatedResponse } from "../types";

export default function AuditLog() {
  const [logs, setLogs] = useState<PaginatedResponse<AuditLogEntry> | null>(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [actionFilter, setActionFilter] = useState("");
  const [resourceFilter, setResourceFilter] = useState("");

  useEffect(() => {
    loadLogs();
  }, [page, actionFilter, resourceFilter]);

  async function loadLogs() {
    setLoading(true);
    try {
      const filters: Record<string, string> = {};
      if (actionFilter) filters.action = actionFilter;
      if (resourceFilter) filters.resource_type = resourceFilter;
      const data = await getAuditLogs(page, 30, filters);
      setLogs(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  const actionStyles: Record<string, string> = {
    create: "bg-green-100 text-green-700",
    update: "bg-blue-100 text-blue-700",
    delete: "bg-red-100 text-red-700",
    predict: "bg-purple-100 text-purple-700",
    segment: "bg-indigo-100 text-indigo-700",
    campaign_launch: "bg-emerald-100 text-emerald-700",
    campaign_pause: "bg-yellow-100 text-yellow-700",
    agent_query: "bg-cyan-100 text-cyan-700",
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Audit Log</h2>

      {/* Filters */}
      <div className="flex gap-4 mb-4">
        <select
          value={actionFilter}
          onChange={(e) => { setActionFilter(e.target.value); setPage(1); }}
          className="border rounded-lg px-3 py-2 text-sm"
        >
          <option value="">All Actions</option>
          <option value="create">Create</option>
          <option value="update">Update</option>
          <option value="delete">Delete</option>
          <option value="predict">Predict</option>
          <option value="segment">Segment</option>
          <option value="campaign_launch">Campaign Launch</option>
          <option value="agent_query">Agent Query</option>
        </select>
        <select
          value={resourceFilter}
          onChange={(e) => { setResourceFilter(e.target.value); setPage(1); }}
          className="border rounded-lg px-3 py-2 text-sm"
        >
          <option value="">All Resources</option>
          <option value="customer">Customer</option>
          <option value="segment">Segment</option>
          <option value="campaign">Campaign</option>
          <option value="clv_prediction">CLV Prediction</option>
          <option value="churn_prediction">Churn Prediction</option>
          <option value="agent">Agent</option>
        </select>
      </div>

      {/* Log Table */}
      {loading ? (
        <div className="text-center py-8 text-gray-400">Loading audit logs...</div>
      ) : (
        <div className="bg-white rounded-xl shadow">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-600 uppercase text-xs">
              <tr>
                <th className="px-4 py-3 text-left">Timestamp</th>
                <th className="px-4 py-3 text-center">Action</th>
                <th className="px-4 py-3 text-left">Resource</th>
                <th className="px-4 py-3 text-left">Resource ID</th>
                <th className="px-4 py-3 text-left">User</th>
                <th className="px-4 py-3 text-left">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {logs?.items.map((log) => (
                <tr key={log.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-gray-500 whitespace-nowrap">
                    {new Date(log.occurred_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-center">
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${actionStyles[log.action] || "bg-gray-100 text-gray-600"}`}>
                      {log.action}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{log.resource_type}</td>
                  <td className="px-4 py-3 text-gray-500 font-mono text-xs">
                    {log.resource_id ? `${log.resource_id.slice(0, 12)}...` : "--"}
                  </td>
                  <td className="px-4 py-3 text-gray-500 font-mono text-xs">
                    {log.user_id ? `${log.user_id.slice(0, 12)}...` : "system"}
                  </td>
                  <td className="px-4 py-3 text-gray-400 text-xs max-w-xs truncate">
                    {log.details ? JSON.stringify(log.details).slice(0, 80) : "--"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {logs && logs.total_pages > 1 && (
            <div className="p-4 border-t flex items-center justify-between text-sm">
              <span className="text-gray-500">
                Page {page} of {logs.total_pages} ({logs.total} total)
              </span>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage(Math.max(1, page - 1))}
                  disabled={page === 1}
                  className="px-3 py-1 border rounded hover:bg-gray-50 disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage(Math.min(logs.total_pages, page + 1))}
                  disabled={page === logs.total_pages}
                  className="px-3 py-1 border rounded hover:bg-gray-50 disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}

          {logs?.items.length === 0 && (
            <p className="p-8 text-center text-gray-400">No audit logs found.</p>
          )}
        </div>
      )}
    </div>
  );
}
