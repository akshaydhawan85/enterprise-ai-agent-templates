import React from "react";
import { useQuery } from "@tanstack/react-query";
import { listMyAuditEntries } from "../api";
import type { AuditEntry } from "../types";

const ACTION_COLORS: Record<string, string> = {
  "search.created": "bg-blue-100 text-blue-700",
  "search.deleted": "bg-red-100 text-red-700",
  "analysis.created": "bg-purple-100 text-purple-700",
  "analysis.deleted": "bg-red-100 text-red-700",
  "landscape.created": "bg-green-100 text-green-700",
  "monitor.created": "bg-indigo-100 text-indigo-700",
};

export default function AuditLog() {
  const { data, isLoading } = useQuery({ queryKey: ["audit"], queryFn: () => listMyAuditEntries() });

  return (
    <div>
      <h1 className="mb-6 text-2xl font-bold">Audit Log</h1>

      {isLoading ? (
        <p>Loading audit entries...</p>
      ) : (
        <div className="rounded-lg bg-white shadow">
          <table className="w-full">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left text-sm font-semibold">Time</th>
                <th className="px-4 py-3 text-left text-sm font-semibold">Action</th>
                <th className="px-4 py-3 text-left text-sm font-semibold">Resource</th>
                <th className="px-4 py-3 text-left text-sm font-semibold">Details</th>
              </tr>
            </thead>
            <tbody>
              {(data?.entries || []).map((e: AuditEntry) => (
                <tr key={e.id} className="border-t hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm text-gray-500">{new Date(e.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded px-2 py-0.5 text-xs font-medium ${ACTION_COLORS[e.action] || "bg-gray-100"}`}>
                      {e.action}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm">
                    <span className="text-gray-500">{e.resource_type}</span>
                    {e.resource_id && <span className="ml-1 font-mono text-xs text-gray-400">{e.resource_id.slice(0, 8)}...</span>}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-400">
                    {e.detail ? JSON.stringify(e.detail).slice(0, 80) : "---"}
                  </td>
                </tr>
              ))}
              {(!data?.entries || data.entries.length === 0) && (
                <tr><td colSpan={4} className="px-4 py-8 text-center text-gray-400">No audit entries found</td></tr>
              )}
            </tbody>
          </table>
          {data && <div className="border-t px-4 py-3 text-sm text-gray-400">Total: {data.total} entries</div>}
        </div>
      )}
    </div>
  );
}
