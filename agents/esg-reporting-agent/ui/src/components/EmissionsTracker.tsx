import { useState } from "react";
import {
  BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from "recharts";

const SCOPE_DATA = [
  { scope: "Scope 1", value: 10200, pct: 21.2, color: "#ef4444" },
  { scope: "Scope 2", value: 4600, pct: 9.6, color: "#f59e0b" },
  { scope: "Scope 3", value: 33100, pct: 69.2, color: "#6366f1" },
];

const SCOPE1_BREAKDOWN = [
  { source: "Stationary Combustion", value: 5800 },
  { source: "Mobile Combustion", value: 2400 },
  { source: "Fugitive Emissions", value: 1200 },
  { source: "Process Emissions", value: 800 },
];

const SCOPE3_CATEGORIES = [
  { category: "Cat 1: Purchased Goods", value: 12500 },
  { category: "Cat 4: Transport (Up)", value: 4200 },
  { category: "Cat 6: Business Travel", value: 2800 },
  { category: "Cat 7: Commuting", value: 1900 },
  { category: "Cat 11: Use of Products", value: 6400 },
  { category: "Cat 15: Investments", value: 5300 },
];

type ScopeTab = "overview" | "scope1" | "scope2" | "scope3";

export default function EmissionsTracker() {
  const [tab, setTab] = useState<ScopeTab>("overview");
  const total = SCOPE_DATA.reduce((s, d) => s + d.value, 0);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Emissions Tracker</h2>
        <p className="text-gray-500 mt-1">GHG Protocol Scope 1, 2, and 3 emissions</p>
      </div>

      {/* Total emissions highlight */}
      <div className="bg-white rounded-xl shadow-sm border p-6 flex items-center justify-between">
        <div>
          <div className="text-sm text-gray-500">Total Emissions (2024)</div>
          <div className="text-3xl font-bold">{total.toLocaleString()} tCO2e</div>
        </div>
        <div className="flex gap-6">
          {SCOPE_DATA.map((s) => (
            <div key={s.scope} className="text-center">
              <div className="text-sm text-gray-500">{s.scope}</div>
              <div className="text-xl font-semibold">{s.value.toLocaleString()}</div>
              <div className="text-xs" style={{ color: s.color }}>{s.pct}%</div>
            </div>
          ))}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2">
        {(["overview", "scope1", "scope2", "scope3"] as ScopeTab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
              tab === t ? "bg-emerald-600 text-white" : "bg-white border text-gray-600 hover:bg-gray-50"
            }`}
          >
            {t === "overview" ? "Overview" : t.replace("scope", "Scope ")}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="bg-white rounded-xl shadow-sm border p-6">
        {tab === "overview" && (
          <div className="grid grid-cols-2 gap-8">
            <div>
              <h3 className="text-lg font-semibold mb-4">Emissions by Scope</h3>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie data={SCOPE_DATA} cx="50%" cy="50%" outerRadius={110} dataKey="value" nameKey="scope" label={({ scope, pct }) => `${scope}: ${pct}%`}>
                    {SCOPE_DATA.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div>
              <h3 className="text-lg font-semibold mb-4">Scope 3 Categories</h3>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={SCOPE3_CATEGORIES} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" />
                  <YAxis dataKey="category" type="category" width={180} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="value" fill="#6366f1" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {tab === "scope1" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Scope 1 Breakdown</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={SCOPE1_BREAKDOWN}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="source" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {tab === "scope2" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Scope 2: Location vs Market-Based</h3>
            <div className="grid grid-cols-2 gap-6">
              <div className="p-4 border rounded-lg">
                <div className="text-sm text-gray-500">Location-Based</div>
                <div className="text-2xl font-bold mt-1">4,600 tCO2e</div>
                <div className="text-sm text-gray-400 mt-1">Grid average EF applied</div>
              </div>
              <div className="p-4 border rounded-lg">
                <div className="text-sm text-gray-500">Market-Based</div>
                <div className="text-2xl font-bold mt-1">3,200 tCO2e</div>
                <div className="text-sm text-emerald-600 mt-1">30% reduction via RECs</div>
              </div>
            </div>
          </div>
        )}

        {tab === "scope3" && (
          <div>
            <h3 className="text-lg font-semibold mb-4">Scope 3: Value Chain Emissions</h3>
            <ResponsiveContainer width="100%" height={400}>
              <BarChart data={SCOPE3_CATEGORIES}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="category" tick={{ fontSize: 11 }} angle={-20} textAnchor="end" height={80} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
