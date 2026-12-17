import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";

const DEMO_PROPOSALS = [
  { vendor: "TechServe Pro", technical: 88, commercial: 72, compliance: 95, qualification: 85, overall: 83.6, tag: "best_value", price: "$2.85M" },
  { vendor: "CloudFirst Inc", technical: 82, commercial: 90, compliance: 85, qualification: 70, overall: 83.1, tag: "lowest_cost", price: "$2.45M" },
  { vendor: "EnterpriseSys Ltd", technical: 75, commercial: 68, compliance: 92, qualification: 90, overall: 77.2, tag: "most_compliant", price: "$3.10M" },
  { vendor: "DataCore Solutions", technical: 70, commercial: 65, compliance: 70, qualification: 60, overall: 67.5, tag: "", price: "$3.25M" },
];

const TAG_LABELS: Record<string, { label: string; color: string }> = {
  best_value: { label: "BEST VALUE", color: "bg-green-100 text-green-700" },
  lowest_cost: { label: "LOWEST COST", color: "bg-blue-100 text-blue-700" },
  most_compliant: { label: "MOST COMPLIANT", color: "bg-purple-100 text-purple-700" },
};

export default function ProposalComparison() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Proposal Comparison</h2>
        <p className="text-sm text-gray-500 mt-1">Side-by-side RFP response evaluation and scoring</p>
        <p className="text-xs text-gray-400 mt-0.5">RFP: Enterprise Server Infrastructure 2026</p>
      </div>

      {/* Comparison chart */}
      <div className="bg-white rounded-lg shadow p-5">
        <h3 className="font-semibold text-gray-700 mb-4">Score Comparison</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={DEMO_PROPOSALS}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="vendor" tick={{ fontSize: 11 }} />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Legend />
            <Bar dataKey="technical" fill="#3b82f6" name="Technical" />
            <Bar dataKey="commercial" fill="#22c55e" name="Commercial" />
            <Bar dataKey="compliance" fill="#f59e0b" name="Compliance" />
            <Bar dataKey="qualification" fill="#8b5cf6" name="Qualification" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Comparison table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Rank</th>
              <th className="text-left px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Vendor</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Technical</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Commercial</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Compliance</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Overall</th>
              <th className="text-right px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Price</th>
              <th className="text-center px-4 py-3 text-xs font-semibold text-gray-500 uppercase">Tag</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {DEMO_PROPOSALS.map((p, i) => (
              <tr key={p.vendor} className={i === 0 ? "bg-green-50" : "hover:bg-gray-50"}>
                <td className="px-4 py-3 font-bold text-gray-700">#{i + 1}</td>
                <td className="px-4 py-3 text-sm font-medium">{p.vendor}</td>
                <td className="px-4 py-3 text-center text-sm">{p.technical}</td>
                <td className="px-4 py-3 text-center text-sm">{p.commercial}</td>
                <td className="px-4 py-3 text-center text-sm">{p.compliance}</td>
                <td className="px-4 py-3 text-center font-bold text-primary-600">{p.overall}</td>
                <td className="px-4 py-3 text-right text-sm">{p.price}</td>
                <td className="px-4 py-3 text-center">
                  {p.tag && TAG_LABELS[p.tag] && (
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${TAG_LABELS[p.tag].color}`}>
                      {TAG_LABELS[p.tag].label}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Recommendation */}
      <div className="bg-green-50 border border-green-200 rounded-lg p-5">
        <h3 className="font-semibold text-green-800">AI Recommendation</h3>
        <p className="text-sm text-green-700 mt-2">
          <strong>Award to TechServe Pro</strong> (Rank #1, Score: 83.6). TechServe Pro achieves the highest overall
          score with exceptional technical capability (88/100) and full compliance (95/100). Their price of $2.85M is
          within budget. However, CloudFirst Inc is very close (score gap: 0.5). Consider conducting final negotiations
          with both vendors to optimize commercial terms.
        </p>
      </div>
    </div>
  );
}
