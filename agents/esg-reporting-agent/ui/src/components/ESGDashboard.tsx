import { useState } from "react";
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from "recharts";

const SCORE_DATA = { overall: 72, environmental: 68, social: 78, governance: 71, grade: "B" };

const EMISSIONS_TREND = [
  { year: 2020, scope1: 15200, scope2: 8400, scope3: 42000 },
  { year: 2021, scope1: 14100, scope2: 7800, scope3: 40500 },
  { year: 2022, scope1: 12800, scope2: 6900, scope3: 38200 },
  { year: 2023, scope1: 11500, scope2: 5800, scope3: 35800 },
  { year: 2024, scope1: 10200, scope2: 4600, scope3: 33100 },
];

const TARGET_STATUS = [
  { name: "On Track", value: 4, color: "#10b981" },
  { name: "At Risk", value: 2, color: "#f59e0b" },
  { name: "Off Track", value: 1, color: "#ef4444" },
  { name: "Achieved", value: 1, color: "#3b82f6" },
];

const FRAMEWORK_COVERAGE = [
  { name: "GRI", coverage: 72 },
  { name: "SASB", coverage: 58 },
  { name: "TCFD", coverage: 82 },
  { name: "CDP", coverage: 65 },
  { name: "CSRD", coverage: 45 },
];

function ScoreCard({ label, score, color }: { label: string; score: number; color: string }) {
  return (
    <div className="bg-white rounded-xl shadow-sm border p-6 flex flex-col items-center">
      <div className="text-sm text-gray-500 mb-2">{label}</div>
      <div className="relative w-20 h-20">
        <svg className="w-20 h-20 -rotate-90" viewBox="0 0 36 36">
          <path
            d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
            fill="none" stroke="#e5e7eb" strokeWidth="3"
          />
          <path
            d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
            fill="none" stroke={color} strokeWidth="3"
            strokeDasharray={`${score}, 100`}
          />
        </svg>
        <span className="absolute inset-0 flex items-center justify-center text-lg font-bold">{score}</span>
      </div>
    </div>
  );
}

export default function ESGDashboard() {
  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">ESG Dashboard</h2>
        <p className="text-gray-500 mt-1">Reporting year 2024 overview</p>
      </div>

      {/* Score cards */}
      <div className="grid grid-cols-4 gap-6">
        <div className="bg-white rounded-xl shadow-sm border p-6 flex flex-col items-center">
          <div className="text-sm text-gray-500 mb-2">Overall Score</div>
          <div className="text-4xl font-bold text-gray-900">{SCORE_DATA.overall}</div>
          <div className="text-2xl font-semibold text-emerald-600 mt-1">{SCORE_DATA.grade}</div>
        </div>
        <ScoreCard label="Environmental" score={SCORE_DATA.environmental} color="#10b981" />
        <ScoreCard label="Social" score={SCORE_DATA.social} color="#6366f1" />
        <ScoreCard label="Governance" score={SCORE_DATA.governance} color="#f59e0b" />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-6">
        {/* Emissions trend */}
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold mb-4">Emissions Trend (tCO2e)</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={EMISSIONS_TREND}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="year" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="scope1" name="Scope 1" fill="#ef4444" stackId="a" />
              <Bar dataKey="scope2" name="Scope 2" fill="#f59e0b" stackId="a" />
              <Bar dataKey="scope3" name="Scope 3" fill="#6366f1" stackId="a" />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Target status */}
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h3 className="text-lg font-semibold mb-4">Target Status</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie data={TARGET_STATUS} cx="50%" cy="50%" outerRadius={100} dataKey="value" label={({ name, value }) => `${name}: ${value}`}>
                {TARGET_STATUS.map((entry, i) => <Cell key={i} fill={entry.color} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Framework coverage */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        <h3 className="text-lg font-semibold mb-4">Framework Coverage (%)</h3>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={FRAMEWORK_COVERAGE} layout="vertical">
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" domain={[0, 100]} />
            <YAxis dataKey="name" type="category" width={60} />
            <Tooltip />
            <Bar dataKey="coverage" fill="#10b981" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
