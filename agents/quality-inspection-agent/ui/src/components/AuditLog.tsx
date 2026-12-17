import React, { useEffect, useState } from "react";
import { listAuditLogs } from "../api";
import type { AuditLogEntry } from "../types";

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState({ entity_type: "", action: "" });

  useEffect(() => {
    const params: Record<string, string> = {};
    if (filter.entity_type) params.entity_type = filter.entity_type;
    if (filter.action) params.action = filter.action;
    listAuditLogs(params).then(setLogs).catch((e) => setError(e.message));
  }, [filter]);

  const actionColor = (action: string) =>
    ({ create: "text-green-700 bg-green-50", update: "text-blue-700 bg-blue-50", delete: "text-red-700 bg-red-50" }[action] || "text-gray-700 bg-gray-50");

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Audit Log</h2>

      <div className="bg-white rounded-lg shadow p-4 mb-6 flex gap-4">
        <select value={filter.entity_type} onChange={(e) => setFilter({ ...filter, entity_type: e.target.value })} className="border rounded-lg p-2 text-sm">
          <option value="">All Entity Types</option>
          {["inspection", "defect", "capa", "supplier", "spc_chart"].map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <select value={filter.action} onChange={(e) => setFilter({ ...filter, action: e.target.value })} className="border rounded-lg p-2 text-sm">
          <option value="">All Actions</option>
          {["create", "update", "delete", "recalculate_score"].map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium text-gray-500">Timestamp</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500">Action</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500">Entity</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500">User</th>
              <th className="text-left px-4 py-3 font-medium text-gray-500">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {logs.map((log) => (
              <tr key={log.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-gray-600 whitespace-nowrap">{new Date(log.timestamp).toLocaleString()}</td>
                <td className="px-4 py-3"><span className={`px-2 py-1 rounded text-xs font-medium ${actionColor(log.action)}`}>{log.action}</span></td>
                <td className="px-4 py-3 text-gray-700">{log.entity_type} <span className="text-gray-400 text-xs">{log.entity_id?.slice(0, 8)}</span></td>
                <td className="px-4 py-3 text-gray-600">{log.user_id?.slice(0, 8) || "system"}</td>
                <td className="px-4 py-3 text-gray-500 text-xs">{log.details ? JSON.stringify(log.details).slice(0, 60) : "-"}</td>
              </tr>
            ))}
            {logs.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">No audit log entries found</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
