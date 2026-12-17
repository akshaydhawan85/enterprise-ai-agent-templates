import React, { useState } from "react";

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-100 text-gray-700",
  published: "bg-blue-100 text-blue-700",
  responses_received: "bg-yellow-100 text-yellow-700",
  evaluation: "bg-purple-100 text-purple-700",
  awarded: "bg-green-100 text-green-700",
  closed: "bg-gray-200 text-gray-600",
};

const DEMO_RFPS = [
  { id: "1", title: "Enterprise Server Infrastructure 2026", category: "IT Hardware", status: "evaluation", proposals: 4, budget: "$2.5M - $3.5M", deadline: "2026-01-15" },
  { id: "2", title: "Management Consulting Services", category: "Professional Services", status: "responses_received", proposals: 6, budget: "$500K - $1M", deadline: "2026-02-01" },
  { id: "3", title: "Raw Steel Supply Agreement", category: "Direct Materials", status: "published", proposals: 0, budget: "$5M - $8M", deadline: "2026-03-15" },
  { id: "4", title: "Office Furniture Replacement", category: "Facilities", status: "draft", proposals: 0, budget: "$200K - $350K", deadline: "" },
  { id: "5", title: "Cloud Hosting Migration", category: "IT Software", status: "awarded", proposals: 3, budget: "$1M - $2M", deadline: "2025-12-01" },
];

export default function RFPWorkbench() {
  const [filter, setFilter] = useState("all");

  const filtered = filter === "all" ? DEMO_RFPS : DEMO_RFPS.filter((r) => r.status === filter);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">RFP Workbench</h2>
          <p className="text-sm text-gray-500 mt-1">Create, distribute, and manage Requests for Proposal</p>
        </div>
        <button className="px-4 py-2 bg-primary-600 text-white rounded-lg text-sm hover:bg-primary-700 transition-colors">
          + Create RFP
        </button>
      </div>

      {/* Status filters */}
      <div className="flex gap-2">
        {["all", "draft", "published", "responses_received", "evaluation", "awarded"].map((s) => (
          <button
            key={s}
            onClick={() => setFilter(s)}
            className={`px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
              filter === s ? "bg-primary-600 text-white" : "bg-gray-100 text-gray-600 hover:bg-gray-200"
            }`}
          >
            {s === "all" ? "All" : s.replace("_", " ")}
          </button>
        ))}
      </div>

      {/* RFP table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Title</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Category</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Status</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Proposals</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Budget</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Deadline</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {filtered.map((rfp) => (
              <tr key={rfp.id} className="hover:bg-gray-50 cursor-pointer">
                <td className="px-4 py-3 text-sm font-medium text-gray-900">{rfp.title}</td>
                <td className="px-4 py-3 text-sm text-gray-600">{rfp.category}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-1 rounded-full font-medium ${STATUS_COLORS[rfp.status]}`}>
                    {rfp.status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-3 text-center text-sm">{rfp.proposals}</td>
                <td className="px-4 py-3 text-sm text-gray-600">{rfp.budget}</td>
                <td className="px-4 py-3 text-sm text-gray-600">{rfp.deadline || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
