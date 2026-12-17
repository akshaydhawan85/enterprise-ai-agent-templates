import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, PieChart, Pie, Cell, ResponsiveContainer, LineChart, Line } from "recharts";

const COLORS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#f97316", "#ec4899"];

const DEMO_CATEGORY_DATA = [
  { name: "IT Hardware", spend: 4200000 },
  { name: "Professional Services", spend: 3800000 },
  { name: "Direct Materials", spend: 3200000 },
  { name: "Facilities", spend: 2100000 },
  { name: "Logistics", spend: 1800000 },
  { name: "MRO", spend: 1200000 },
  { name: "IT Software", spend: 980000 },
  { name: "Other", spend: 720000 },
];

const DEMO_TREND = [
  { quarter: "Q1 2025", spend: 4100000, budget: 4500000 },
  { quarter: "Q2 2025", spend: 4600000, budget: 4500000 },
  { quarter: "Q3 2025", spend: 4300000, budget: 4500000 },
  { quarter: "Q4 2025", spend: 5000000, budget: 4800000 },
];

const DEMO_COMPLIANCE = [
  { name: "Contracted", value: 62 },
  { name: "Preferred", value: 18 },
  { name: "Maverick", value: 20 },
];

export default function SpendDashboard() {
  const totalSpend = DEMO_CATEGORY_DATA.reduce((s, d) => s + d.spend, 0);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Spend Dashboard</h2>
        <p className="text-sm text-gray-500 mt-1">Enterprise procurement spend analytics and compliance tracking</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-4 gap-4">
        {[
          { label: "Total Spend", value: `$${(totalSpend / 1e6).toFixed(1)}M`, sub: "YTD 2025", color: "primary" },
          { label: "Spend Under Mgmt", value: "80%", sub: "$14.4M managed", color: "success" },
          { label: "Maverick Spend", value: "20%", sub: "$3.6M non-compliant", color: "danger" },
          { label: "Savings Pipeline", value: "$1.8M", sub: "12 opportunities", color: "warning" },
        ].map((kpi) => (
          <div key={kpi.label} className="bg-white rounded-lg shadow p-5">
            <p className="text-sm font-medium text-gray-500">{kpi.label}</p>
            <p className="text-2xl font-bold mt-1">{kpi.value}</p>
            <p className="text-xs text-gray-400 mt-1">{kpi.sub}</p>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Spend by Category</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={DEMO_CATEGORY_DATA} layout="vertical" margin={{ left: 100 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(v) => `$${(v / 1e6).toFixed(1)}M`} />
              <YAxis type="category" dataKey="name" width={95} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(v: number) => `$${(v / 1e6).toFixed(2)}M`} />
              <Bar dataKey="spend" fill="#3b82f6" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-lg shadow p-5">
          <h3 className="text-sm font-semibold text-gray-700 mb-4">Spend Compliance</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie data={DEMO_COMPLIANCE} cx="50%" cy="50%" outerRadius={100} dataKey="value" label={({ name, value }) => `${name}: ${value}%`}>
                {DEMO_COMPLIANCE.map((_, i) => (
                  <Cell key={i} fill={COLORS[i]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Trend chart */}
      <div className="bg-white rounded-lg shadow p-5">
        <h3 className="text-sm font-semibold text-gray-700 mb-4">Quarterly Spend vs Budget</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={DEMO_TREND}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="quarter" />
            <YAxis tickFormatter={(v) => `$${(v / 1e6).toFixed(1)}M`} />
            <Tooltip formatter={(v: number) => `$${(v / 1e6).toFixed(2)}M`} />
            <Legend />
            <Line type="monotone" dataKey="spend" stroke="#3b82f6" strokeWidth={2} name="Actual Spend" />
            <Line type="monotone" dataKey="budget" stroke="#f59e0b" strokeWidth={2} strokeDasharray="5 5" name="Budget" />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
