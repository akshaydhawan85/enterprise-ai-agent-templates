import { useEffect, useState } from "react";
import type { AuditLogEntry } from "../types";
import { getAuditLogs } from "../api";

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [resourceType, setResourceType] = useState("");

  useEffect(() => {
    const params: Record<string, string> = {};
    if (resourceType) params["resource_type"] = resourceType;
    getAuditLogs(params)
      .then(setLogs)
      .finally(() => setLoading(false));
  }, [resourceType]);

  const resourceTypes = [...new Set(logs.map((l) => l.resource_type))];

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Audit Log</h2>

      {/* Filters */}
      <div className="flex gap-2 mb-6">
        <button
          onClick={() => setResourceType("")}
          className={`px-3 py-1.5 rounded text-xs font-medium border ${
            !resourceType ? "bg-brand-600 text-white" : "bg-white text-gray-600"
          }`}
        >
          All
        </button>
        {resourceTypes.map((rt) => (
          <button
            key={rt}
            onClick={() => setResourceType(rt)}
            className={`px-3 py-1.5 rounded text-xs font-medium border ${
              resourceType === rt ? "bg-brand-600 text-white" : "bg-white text-gray-600"
            }`}
          >
            {rt}
          </button>
        ))}
      </div>

      {loading && <p className="text-gray-400">Loading audit logs...</p>}

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Timestamp</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Action</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Resource</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Resource ID</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">User</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {logs.map((log) => (
              <tr key={log.id} className="hover:bg-gray-50">
                <td className="px-4 py-2 text-sm text-gray-600">
                  {new Date(log.timestamp).toLocaleString()}
                </td>
                <td className="px-4 py-2">
                  <span className="px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-700">
                    {log.action}
                  </span>
                </td>
                <td className="px-4 py-2 text-sm">{log.resource_type}</td>
                <td className="px-4 py-2 text-sm font-mono text-gray-500">
                  {log.resource_id?.slice(0, 8) ?? "--"}
                </td>
                <td className="px-4 py-2 text-sm text-gray-500">{log.user_id?.slice(0, 8) ?? "system"}</td>
                <td className="px-4 py-2 text-sm text-gray-400 max-w-xs truncate">{log.details ?? "--"}</td>
              </tr>
            ))}
            {logs.length === 0 && !loading && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-gray-400">
                  No audit log entries
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
