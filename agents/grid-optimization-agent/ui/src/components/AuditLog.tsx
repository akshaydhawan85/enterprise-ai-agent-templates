import React from "react";

const SAMPLE_AUDIT = [
  { id: "1", action: "create", resource_type: "dispatch_plan", resource_id: "DP-2024-08-15-001", user: "dispatcher", timestamp: "2024-08-15T14:00:00Z" },
  { id: "2", action: "approve", resource_type: "dispatch_plan", resource_id: "DP-2024-08-15-001", user: "operator", timestamp: "2024-08-15T14:05:00Z" },
  { id: "3", action: "create", resource_type: "dr_event", resource_id: "DRE-001", user: "dispatcher", timestamp: "2024-08-15T14:10:00Z" },
  { id: "4", action: "activate", resource_type: "dr_event", resource_id: "DRE-001", user: "operator", timestamp: "2024-08-15T14:30:00Z" },
  { id: "5", action: "update", resource_type: "generator", resource_id: "GEN-CT-001", user: "engineer", timestamp: "2024-08-15T15:00:00Z" },
  { id: "6", action: "create", resource_type: "forecast", resource_id: "FC-2024-08-16", user: "analyst", timestamp: "2024-08-15T16:00:00Z" },
  { id: "7", action: "settle", resource_type: "dr_event", resource_id: "DRE-001", user: "dispatcher", timestamp: "2024-08-15T19:00:00Z" },
  { id: "8", action: "create", resource_type: "dispatch_plan", resource_id: "DP-2024-08-16-001", user: "dispatcher", timestamp: "2024-08-16T06:00:00Z" },
];

const ACTION_COLORS: Record<string, string> = {
  create: "text-green-400",
  approve: "text-blue-400",
  update: "text-yellow-400",
  activate: "text-orange-400",
  settle: "text-purple-400",
  reject: "text-red-400",
};

export default function AuditLog() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Audit Log</h2>

      <div className="bg-gray-900 border border-gray-800 rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-left text-gray-500">
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Resource Type</th>
              <th className="px-4 py-3">Resource ID</th>
              <th className="px-4 py-3">User</th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE_AUDIT.map((entry) => (
              <tr key={entry.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="px-4 py-3 text-xs text-gray-400 font-mono">
                  {new Date(entry.timestamp).toLocaleString()}
                </td>
                <td className={`px-4 py-3 font-medium ${ACTION_COLORS[entry.action] || "text-gray-300"}`}>
                  {entry.action}
                </td>
                <td className="px-4 py-3 text-gray-400">{entry.resource_type}</td>
                <td className="px-4 py-3 font-mono text-xs">{entry.resource_id}</td>
                <td className="px-4 py-3">{entry.user}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
