import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";

const PIPELINE = [
  { stage: "Identified", amount: 1800000, count: 12 },
  { stage: "In Progress", amount: 1200000, count: 8 },
  { stage: "Negotiated", amount: 750000, count: 5 },
  { stage: "Implemented", amount: 480000, count: 3 },
  { stage: "Realized", amount: 320000, count: 2 },
];

const BY_CATEGORY = [
  { category: "IT Hardware", identified: 450000, negotiated: 280000, realized: 120000 },
  { category: "Direct Materials", identified: 380000, negotiated: 200000, realized: 95000 },
  { category: "Professional Services", identified: 320000, negotiated: 150000, realized: 60000 },
  { category: "MRO", identified: 280000, negotiated: 120000, realized: 45000 },
  { category: "Logistics", identified: 200000, negotiated: 0, realized: 0 },
];

const INITIATIVES = [
  { name: "Server vendor renegotiation", category: "IT Hardware", savings: 280000, stage: "Negotiated", owner: "Sarah Chen", eta: "2026-Q1" },
  { name: "Steel dual-source strategy", category: "Direct Materials", savings: 200000, stage: "In Progress", owner: "Mark Johnson", eta: "2026-Q2" },
  { name: "MRO vendor consolidation (500->50)", category: "MRO", savings: 180000, stage: "Identified", owner: "Lisa Park", eta: "2026-Q3" },
  { name: "Consulting rate card standardization", category: "Professional Services", savings: 150000, stage: "Negotiated", owner: "David Wong", eta: "2026-Q1" },
  { name: "Freight FTL optimization", category: "Logistics", savings: 120000, stage: "In Progress", owner: "Sarah Chen", eta: "2026-Q2" },
  { name: "Early payment discount capture", category: "Cross-category", savings: 69000, stage: "Implemented", owner: "Mark Johnson", eta: "2026-Q1" },
];

const STAGE_COLORS: Record<string, string> = {
  Identified: "bg-gray-100 text-gray-700",
  "In Progress": "bg-blue-100 text-blue-700",
  Negotiated: "bg-yellow-100 text-yellow-700",
  Implemented: "bg-green-100 text-green-700",
  Realized: "bg-green-200 text-green-800",
};

export default function SavingsTracker() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Savings Tracker</h2>
        <p className="text-sm text-gray-500 mt-1">Savings pipeline from identification through realization</p>
      </div>

      {/* Pipeline funnel KPIs */}
      <div className="grid grid-cols-5 gap-3">
        {PIPELINE.map((p) => (
          <div key={p.stage} className="bg-white rounded-lg shadow p-4 text-center">
            <p className="text-xs text-gray-500 font-medium">{p.stage}</p>
            <p className="text-xl font-bold text-primary-700 mt-1">${(p.amount / 1e6).toFixed(2)}M</p>
            <p className="text-xs text-gray-400">{p.count} initiatives</p>
          </div>
        ))}
      </div>

      {/* Savings by category */}
      <div className="bg-white rounded-lg shadow p-5">
        <h3 className="font-semibold text-gray-700 mb-4">Savings by Category</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={BY_CATEGORY}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="category" tick={{ fontSize: 11 }} />
            <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}K`} />
            <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
            <Legend />
            <Bar dataKey="identified" fill="#93c5fd" name="Identified" />
            <Bar dataKey="negotiated" fill="#fbbf24" name="Negotiated" />
            <Bar dataKey="realized" fill="#22c55e" name="Realized" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Initiatives table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="p-4 border-b">
          <h3 className="font-semibold text-gray-700">Active Savings Initiatives</h3>
        </div>
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Initiative</th>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Category</th>
              <th className="text-right px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Est. Savings</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Stage</th>
              <th className="text-left px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Owner</th>
              <th className="text-center px-4 py-2 text-xs font-semibold text-gray-500 uppercase">Target</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {INITIATIVES.map((init, i) => (
              <tr key={i} className="hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium">{init.name}</td>
                <td className="px-4 py-3 text-sm text-gray-600">{init.category}</td>
                <td className="px-4 py-3 text-right text-sm font-medium">${init.savings.toLocaleString()}</td>
                <td className="px-4 py-3 text-center">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${STAGE_COLORS[init.stage]}`}>
                    {init.stage}
                  </span>
                </td>
                <td className="px-4 py-3 text-sm text-gray-600">{init.owner}</td>
                <td className="px-4 py-3 text-center text-sm text-gray-600">{init.eta}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
