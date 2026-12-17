import React, { useEffect, useState } from "react";
import { fetchAuditLogs } from "../api";
import type { AuditLogEntry } from "../types";

interface Props {
  storeId: string;
}

const ACTION_BADGES: Record<string, string> = {
  create: "bg-green-100 text-green-800",
  update: "bg-blue-100 text-blue-800",
  delete: "bg-red-100 text-red-800",
  schedule_generated: "bg-purple-100 text-purple-800",
  inventory_count: "bg-teal-100 text-teal-800",
  shrinkage_recorded: "bg-orange-100 text-orange-800",
  task_completed: "bg-emerald-100 text-emerald-800",
  scorecard_calculated: "bg-indigo-100 text-indigo-800",
  agent_invocation: "bg-yellow-100 text-yellow-800",
};

export function AuditLog({ storeId }: Props) {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchAuditLogs(storeId)
      .then(setLogs)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [storeId]);

  if (loading) return <p className="text-gray-400 p-4">Loading audit log...</p>;

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900">Audit Log</h2>

      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-2 text-left text-gray-500">Timestamp</th>
                <th className="px-4 py-2 text-left text-gray-500">Action</th>
                <th className="px-4 py-2 text-left text-gray-500">Entity</th>
                <th className="px-4 py-2 text-left text-gray-500">Detail</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id} className="border-t border-gray-100 hover:bg-gray-50">
                  <td className="px-4 py-2 text-xs text-gray-500 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2">
                    <span
                      className={`text-xs px-2 py-0.5 rounded ${
                        ACTION_BADGES[log.action] || "bg-gray-100 text-gray-600"
                      }`}
                    >
                      {log.action.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-gray-700">
                    {log.entity_type}
                    {log.entity_id && <span className="text-gray-400 text-xs ml-1">({log.entity_id.slice(0, 8)})</span>}
                  </td>
                  <td className="px-4 py-2 text-gray-600 max-w-md truncate">{log.detail}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-gray-400">
                    No audit log entries found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
