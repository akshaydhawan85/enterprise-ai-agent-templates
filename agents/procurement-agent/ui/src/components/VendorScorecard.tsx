import React, { useState } from "react";
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";

const DEMO_VENDORS = [
  { id: "1", name: "SteelCorp International", classification: "strategic", composite: 88.5, quality: 92, cost: 78, delivery: 91, risk: 85, esg: 90 },
  { id: "2", name: "Pacific Components Ltd", classification: "preferred", composite: 76.2, quality: 80, cost: 85, delivery: 72, risk: 68, esg: 65 },
  { id: "3", name: "Global FastParts Inc", classification: "approved", composite: 62.1, quality: 65, cost: 70, delivery: 68, risk: 55, esg: 42 },
  { id: "4", name: "BudgetSupply Co", classification: "conditional", composite: 45.8, quality: 40, cost: 90, delivery: 38, risk: 30, esg: 25 },
];

const CLASS_COLORS: Record<string, string> = {
  strategic: "bg-primary-100 text-primary-800",
  preferred: "bg-green-100 text-green-800",
  approved: "bg-yellow-100 text-yellow-800",
  conditional: "bg-orange-100 text-orange-800",
  not_approved: "bg-red-100 text-red-800",
};

export default function VendorScorecard() {
  const [selected, setSelected] = useState(DEMO_VENDORS[0]);

  const radarData = [
    { dimension: "Quality", score: selected.quality, fullMark: 100 },
    { dimension: "Cost", score: selected.cost, fullMark: 100 },
    { dimension: "Delivery", score: selected.delivery, fullMark: 100 },
    { dimension: "Risk", score: selected.risk, fullMark: 100 },
    { dimension: "ESG", score: selected.esg, fullMark: 100 },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Vendor Scorecard</h2>
        <p className="text-sm text-gray-500 mt-1">Multi-criteria vendor evaluation and classification</p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Vendor list */}
        <div className="bg-white rounded-lg shadow">
          <div className="p-4 border-b">
            <h3 className="font-semibold text-gray-700">Vendors</h3>
          </div>
          <div className="divide-y">
            {DEMO_VENDORS.map((v) => (
              <button
                key={v.id}
                onClick={() => setSelected(v)}
                className={`w-full text-left p-4 hover:bg-gray-50 transition-colors ${selected.id === v.id ? "bg-primary-50" : ""}`}
              >
                <div className="flex justify-between items-start">
                  <div>
                    <p className="font-medium text-sm">{v.name}</p>
                    <span className={`inline-block mt-1 text-xs px-2 py-0.5 rounded-full ${CLASS_COLORS[v.classification]}`}>
                      {v.classification}
                    </span>
                  </div>
                  <span className="text-lg font-bold text-primary-600">{v.composite}</span>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Radar chart */}
        <div className="bg-white rounded-lg shadow p-5 col-span-2">
          <h3 className="font-semibold text-gray-700 mb-2">{selected.name} - Performance Radar</h3>
          <ResponsiveContainer width="100%" height={350}>
            <RadarChart data={radarData}>
              <PolarGrid />
              <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 12 }} />
              <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fontSize: 10 }} />
              <Radar name={selected.name} dataKey="score" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.3} strokeWidth={2} />
            </RadarChart>
          </ResponsiveContainer>

          {/* Score breakdown */}
          <div className="grid grid-cols-5 gap-3 mt-4">
            {[
              { label: "Quality (30%)", score: selected.quality, color: "#3b82f6" },
              { label: "Cost (25%)", score: selected.cost, color: "#22c55e" },
              { label: "Delivery (20%)", score: selected.delivery, color: "#f59e0b" },
              { label: "Risk (15%)", score: selected.risk, color: "#8b5cf6" },
              { label: "ESG (10%)", score: selected.esg, color: "#06b6d4" },
            ].map((d) => (
              <div key={d.label} className="text-center">
                <p className="text-xs text-gray-500">{d.label}</p>
                <p className="text-xl font-bold" style={{ color: d.color }}>{d.score}</p>
                <div className="w-full bg-gray-200 rounded-full h-1.5 mt-1">
                  <div className="h-1.5 rounded-full" style={{ width: `${d.score}%`, backgroundColor: d.color }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Comparison bar chart */}
      <div className="bg-white rounded-lg shadow p-5">
        <h3 className="font-semibold text-gray-700 mb-4">Vendor Comparison - Composite Scores</h3>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={DEMO_VENDORS}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" tick={{ fontSize: 11 }} />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Bar dataKey="composite" fill="#3b82f6" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
