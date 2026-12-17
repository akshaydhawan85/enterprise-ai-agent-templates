import React, { useState } from "react";

const DEMO_LOGS = [
  { id: "1", action: "evaluate", resource: "vendor", resourceId: "v-001", user: "sarah.chen@corp.com", timestamp: "2026-11-10 14:32:05", details: "Composite score: 88.5, Classification: Strategic" },
  { id: "2", action: "create", resource: "rfp", resourceId: "rfp-012", user: "mark.johnson@corp.com", timestamp: "2026-11-10 13:45:22", details: "Enterprise Server Infrastructure 2026" },
  { id: "3", action: "approve", resource: "purchase_order", resourceId: "po-A8F3", user: "lisa.park@corp.com", timestamp: "2026-11-10 12:18:40", details: "PO-A8F3D2E1, Total: $142,000" },
  { id: "4", action: "submit_proposal", resource: "proposal", resourceId: "prop-089", user: "vendor@techserve.com", timestamp: "2026-11-10 11:05:33", details: "RFP rfp-012, Vendor: TechServe Pro" },
  { id: "5", action: "analyze_spend", resource: "analytics", resourceId: null, user: "sarah.chen@corp.com", timestamp: "2026-11-10 10:22:15", details: "2,847 records, Total: $18.02M" },
  { id: "6", action: "publish", resource: "rfp", resourceId: "rfp-011", user: "mark.johnson@corp.com", timestamp: "2026-11-10 09:15:08", details: "Raw Steel Supply Agreement" },
  { id: "7", action: "create", resource: "vendor", resourceId: "v-052", user: "david.wong@corp.com", timestamp: "2026-11-09 16:45:00", details: "BudgetSupply Co" },
  { id: "8", action: "cancel", resource: "purchase_order", resourceId: "po-B2C1", user: "lisa.park@corp.com", timestamp: "2026-11-09 15:30:22", details: "PO-B2C1E4F5, Reason: vendor unable to deliver" },
  { id: "9", action: "evaluate", resource: "vendor", resourceId: "v-023", user: "sarah.chen@corp.com", timestamp: "2026-11-09 14:12:55", details: "Composite score: 45.8, Classification: Conditional" },
  { id: "10", action: "send", resource: "purchase_order", resourceId: "po-D4E5", user: "mark.johnson@corp.com", timestamp: "2026-11-09 11:08:44", details: "PO-D4E5F6G7 sent to SteelCorp" },
];

const ACTION_COLORS: Record<string, string> = {
  create: "bg-blue-100 text-blue-700",
  evaluate: "bg-purple-100 text-purple-700",
  approve: "bg-green-100 text-green-700",
  publish: "bg-cyan-100 text-cyan-700",
  submit_proposal: "bg-yellow-100 text-yellow-700",
  analyze_spend: "bg-indigo-100 text-indigo-700",
  cancel: "bg-red-100 text-red-700",
  send: "bg-teal-100 text-teal-700",
  deactivate: "bg-red-100 text-red-700",
};

export default function AuditLog() {
  const [filter, setFilter] = useState("");

  const filtered = filter
    ? DEMO_LOGS.filter((l) => l.action === filter || l.resource === filter)
    : DEMO_LOGS;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Audit Log</h2>
        <p className="text-sm text-gray-500 mt-1">Complete activity trail for compliance and governance</p>
      </div>

      {/* Filters */}
      <div className="flex gap-2 flex-wrap">
        <button onClick={() => setFilter("")} className={`px-3 py-1 rounded-full text-xs font-medium ${!filter ? "bg-primary-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"}`}>All</button>
        {["create", "evaluate", "approve", "publish", "cancel", "analyze_spend"].map((a) => (
          <button key={a} onClick={() => setFilter(a)} className={`px-3 py-1 rounded-full text-xs font-medium ${filter === a ? "bg-primary-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"}`}>
            {a.replace("_", " ")}
          </button>
        ))}
      </div>

      {/* Log table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Timestamp</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Action</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Resource</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">User</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {filtered.map((log) => (
              <tr key={log.id} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-xs text-gray-500 font-mono">{log.timestamp}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${ACTION_COLORS[log.action] || "bg-gray-100 text-gray-700"}`}>
                    {log.action}
                  </span>
                </td>
                <td className="px-4 py-3 text-sm text-gray-700">
                  {log.resource}{log.resourceId ? ` / ${log.resourceId}` : ""}
                </td>
                <td className="px-4 py-3 text-sm text-gray-600">{log.user}</td>
                <td className="px-4 py-3 text-sm text-gray-500 max-w-xs truncate">{log.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
