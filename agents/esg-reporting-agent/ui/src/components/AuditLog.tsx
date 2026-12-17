import { useState } from "react";

const AUDIT_ENTRIES = [
  { id: "1", action: "create", resource_type: "metric", details: "Created Scope 1 Emissions metric", user: "jane.doe@company.com", timestamp: "2024-12-01T10:30:00Z" },
  { id: "2", action: "create", resource_type: "data_point", details: "Added 2024 Scope 1 data: 10,200 tCO2e", user: "jane.doe@company.com", timestamp: "2024-12-01T10:35:00Z" },
  { id: "3", action: "generate", resource_type: "report", details: "Generated GRI 2024 report", user: "john.smith@company.com", timestamp: "2024-12-02T14:20:00Z" },
  { id: "4", action: "update", resource_type: "target", details: "Updated Scope 1+2 target progress to 93.2%", user: "jane.doe@company.com", timestamp: "2024-12-03T09:15:00Z" },
  { id: "5", action: "approve", resource_type: "report", details: "Approved GRI 2024 report for publication", user: "cso@company.com", timestamp: "2024-12-04T16:00:00Z" },
  { id: "6", action: "create", resource_type: "metric", details: "Created Water Withdrawal metric", user: "data.steward@company.com", timestamp: "2024-12-05T11:00:00Z" },
  { id: "7", action: "update", resource_type: "data_point", details: "Verified Scope 2 emissions data by external auditor", user: "data.steward@company.com", timestamp: "2024-12-06T13:45:00Z" },
  { id: "8", action: "generate", resource_type: "report", details: "Generated TCFD 2024 report with scenario analysis", user: "john.smith@company.com", timestamp: "2024-12-07T10:30:00Z" },
  { id: "9", action: "publish", resource_type: "report", details: "Published GRI 2024 sustainability report", user: "cso@company.com", timestamp: "2024-12-08T09:00:00Z" },
  { id: "10", action: "delete", resource_type: "data_point", details: "Removed duplicate energy data entry", user: "data.steward@company.com", timestamp: "2024-12-09T14:20:00Z" },
];

const ACTION_STYLES: Record<string, string> = {
  create: "bg-blue-100 text-blue-700",
  update: "bg-yellow-100 text-yellow-700",
  delete: "bg-red-100 text-red-700",
  generate: "bg-purple-100 text-purple-700",
  approve: "bg-emerald-100 text-emerald-700",
  publish: "bg-green-100 text-green-700",
};

export default function AuditLog() {
  const [filter, setFilter] = useState<string>("all");

  const filtered = filter === "all" ? AUDIT_ENTRIES : AUDIT_ENTRIES.filter(e => e.action === filter);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Audit Log</h2>
        <p className="text-gray-500 mt-1">Complete trail of ESG reporting activities</p>
      </div>

      <div className="flex gap-2">
        {["all", "create", "update", "generate", "approve", "publish", "delete"].map(a => (
          <button key={a} onClick={() => setFilter(a)}
            className={`px-3 py-1.5 rounded-lg text-sm capitalize ${filter === a ? "bg-gray-900 text-white" : "bg-white border text-gray-600"}`}>
            {a}
          </button>
        ))}
      </div>

      <div className="bg-white rounded-xl shadow-sm border">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-gray-500">
              <th className="p-4">Timestamp</th>
              <th className="p-4">Action</th>
              <th className="p-4">Resource</th>
              <th className="p-4">Details</th>
              <th className="p-4">User</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(entry => (
              <tr key={entry.id} className="border-b last:border-0 hover:bg-gray-50">
                <td className="p-4 text-gray-500 whitespace-nowrap">
                  {new Date(entry.timestamp).toLocaleString()}
                </td>
                <td className="p-4">
                  <span className={`px-2 py-1 rounded text-xs font-medium capitalize ${ACTION_STYLES[entry.action]}`}>
                    {entry.action}
                  </span>
                </td>
                <td className="p-4 capitalize">{entry.resource_type.replace("_", " ")}</td>
                <td className="p-4">{entry.details}</td>
                <td className="p-4 text-gray-500">{entry.user}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
