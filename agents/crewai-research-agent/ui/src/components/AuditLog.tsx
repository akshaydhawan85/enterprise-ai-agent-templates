import React, { useEffect, useState, useCallback } from "react";
import * as api from "../api";
import type { AuditLogEntry } from "../types";

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({ resource_type: "", action: "" });
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 25;

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { limit: PAGE_SIZE, offset: page * PAGE_SIZE };
      if (filters.resource_type) params.resource_type = filters.resource_type;
      if (filters.action) params.action = filters.action;
      const data = await api.listAuditLogs(params);
      setLogs(data.items);
      setTotal(data.total);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      if (msg.includes("403")) {
        setError("Admin role required to view audit logs.");
      } else {
        setError("Failed to load audit logs.");
      }
    } finally {
      setLoading(false);
    }
  }, [page, filters]);

  useEffect(() => {
    load();
  }, [load]);

  const actionColor = (action: string) => {
    if (action.startsWith("create")) return "text-green-700 bg-green-50";
    if (action.startsWith("delete")) return "text-red-700 bg-red-50";
    if (action.startsWith("kickoff") || action.startsWith("cancel")) return "text-blue-700 bg-blue-50";
    return "text-gray-700 bg-gray-50";
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Audit Log</h1>
      <p className="text-gray-500 text-sm mb-6">
        Complete audit trail of all system actions for compliance and traceability.
      </p>

      {error && <p className="text-red-600 mb-4">{error}</p>}

      {/* Filters */}
      <div className="flex space-x-4 mb-4">
        <div>
          <label className="block text-xs text-gray-500 mb-1">Resource Type</label>
          <select
            value={filters.resource_type}
            onChange={(e) => { setFilters({ ...filters, resource_type: e.target.value }); setPage(0); }}
            className="border rounded px-2 py-1 text-sm"
          >
            <option value="">All</option>
            <option value="project">Project</option>
            <option value="crew_execution">Crew Execution</option>
            <option value="report">Report</option>
            <option value="user">User</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Action</label>
          <select
            value={filters.action}
            onChange={(e) => { setFilters({ ...filters, action: e.target.value }); setPage(0); }}
            className="border rounded px-2 py-1 text-sm"
          >
            <option value="">All</option>
            <option value="create_project">Create Project</option>
            <option value="kickoff_crew">Kickoff Crew</option>
            <option value="cancel_crew">Cancel Crew</option>
            <option value="generate_report">Generate Report</option>
            <option value="view_report">View Report</option>
          </select>
        </div>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <>
          <div className="bg-white rounded-lg shadow overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-left">
                <tr>
                  <th className="px-4 py-3 font-medium text-gray-700">Timestamp</th>
                  <th className="px-4 py-3 font-medium text-gray-700">Action</th>
                  <th className="px-4 py-3 font-medium text-gray-700">Resource</th>
                  <th className="px-4 py-3 font-medium text-gray-700">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-600 whitespace-nowrap">
                      {new Date(log.timestamp).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`text-xs px-2 py-0.5 rounded ${actionColor(log.action)}`}>
                        {log.action}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-600">
                      {log.resource_type}
                      {log.resource_id && (
                        <span className="text-xs text-gray-400 ml-1">({log.resource_id.slice(0, 8)}...)</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-gray-500 text-xs">{log.details || "--"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between mt-4">
            <p className="text-sm text-gray-500">
              Showing {page * PAGE_SIZE + 1}-{Math.min((page + 1) * PAGE_SIZE, total)} of {total}
            </p>
            <div className="flex space-x-2">
              <button
                onClick={() => setPage(Math.max(0, page - 1))}
                disabled={page === 0}
                className="px-3 py-1 border rounded text-sm disabled:opacity-50"
              >
                Previous
              </button>
              <button
                onClick={() => setPage(page + 1)}
                disabled={(page + 1) * PAGE_SIZE >= total}
                className="px-3 py-1 border rounded text-sm disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
