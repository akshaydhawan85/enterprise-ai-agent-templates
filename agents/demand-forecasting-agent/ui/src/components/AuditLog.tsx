import React, { useEffect, useState } from "react";
import { queryAudit } from "../api";
import type { AuditEntry } from "../types";

export default function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [userFilter, setUserFilter] = useState("");
  const [actionFilter, setActionFilter] = useState("");

  const fetchLogs = async () => {
    setLoading(true);
    try {
      const body: Record<string, unknown> = { limit: 100, offset: 0 };
      if (userFilter) body.user = userFilter;
      if (actionFilter) body.action = actionFilter;
      const res = await queryAudit(body);
      setEntries(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Audit Log</h1>

      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex gap-4 mb-4">
          <input className="border rounded px-3 py-1.5 text-sm flex-1" placeholder="Filter by user..." value={userFilter} onChange={(e) => setUserFilter(e.target.value)} />
          <input className="border rounded px-3 py-1.5 text-sm flex-1" placeholder="Filter by action..." value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} />
          <button onClick={fetchLogs} className="bg-brand-600 text-white px-4 py-1.5 rounded text-sm hover:bg-brand-700">Search</button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                {["Timestamp", "User", "Role", "Action", "Resource", "Detail", "Tool"].map((h) => (
                  <th key={h} className="text-left px-3 py-2 font-medium text-gray-600 whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {entries.map((e) => (
                <tr key={e.id} className="hover:bg-gray-50">
                  <td className="px-3 py-2 whitespace-nowrap text-xs">{new Date(e.timestamp).toLocaleString()}</td>
                  <td className="px-3 py-2 text-xs">{e.user}</td>
                  <td className="px-3 py-2 text-xs capitalize">{e.role?.replace("_", " ") ?? "--"}</td>
                  <td className="px-3 py-2"><ActionBadge action={e.action} /></td>
                  <td className="px-3 py-2 text-xs">{e.resource_type}</td>
                  <td className="px-3 py-2 text-xs max-w-xs truncate">{e.detail}</td>
                  <td className="px-3 py-2 text-xs font-mono">{e.tool_name ?? "--"}</td>
                </tr>
              ))}
              {entries.length === 0 && !loading && (
                <tr><td colSpan={7} className="px-3 py-8 text-center text-gray-400">No audit entries found</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function ActionBadge({ action }: { action: string }) {
  const colors: Record<string, string> = {
    create: "bg-green-100 text-green-800",
    update: "bg-blue-100 text-blue-800",
    delete: "bg-red-100 text-red-800",
    generate_forecast: "bg-purple-100 text-purple-800",
    optimize_inventory: "bg-teal-100 text-teal-800",
    chat: "bg-orange-100 text-orange-800",
  };
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[action] || "bg-gray-100 text-gray-700"}`}>
      {action}
    </span>
  );
}
