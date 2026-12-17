import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from "recharts";
import { usePerformance } from "../hooks/usePerformance";

const KPI_COLORS = {
  green: "bg-emerald-50 text-emerald-700 border-emerald-200",
  blue: "bg-blue-50 text-blue-700 border-blue-200",
  amber: "bg-amber-50 text-amber-700 border-amber-200",
  purple: "bg-purple-50 text-purple-700 border-purple-200",
};

const CHART_COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#06b6d4", "#84cc16"];

interface KpiCardProps {
  title: string;
  value: string;
  subtitle: string;
  color: keyof typeof KPI_COLORS;
}

function KpiCard({ title, value, subtitle, color }: KpiCardProps) {
  return (
    <div className={`rounded-lg border p-4 ${KPI_COLORS[color]}`}>
      <p className="text-xs font-medium uppercase tracking-wide opacity-70">{title}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
      <p className="text-xs mt-1 opacity-60">{subtitle}</p>
    </div>
  );
}

export default function CategoryDashboard() {
  const { scorecard, loading, error } = usePerformance();

  // Demo data when no API connected
  const demo = scorecard ?? {
    category_name: "Snacks",
    category_role: "destination",
    total_sales: 1_366_000,
    total_units: 359_100,
    gross_margin_pct: 52.3,
    inventory_turns: 14.2,
    gmroi: 3.8,
    market_share_pct: 22.5,
    penetration_pct: 68.0,
    avg_basket_size: 12.5,
    fair_share_index: 1.15,
    num_skus: 8,
    num_brands: 6,
    top_brands: [
      { brand: "FritoLay", sales: 279000, share_pct: 20.4 },
      { brand: "Takis", sales: 217000, share_pct: 15.9 },
      { brand: "ValueSelect", sales: 295000, share_pct: 21.6 },
      { brand: "Planters", sales: 174000, share_pct: 12.7 },
      { brand: "Sensible Portions", sales: 170000, share_pct: 12.4 },
      { brand: "KettleBrand", sales: 151000, share_pct: 11.1 },
    ],
    trend_direction: "slightly_growing",
  };

  const brandChartData = (demo.top_brands ?? []).map((b) => ({
    name: b.brand,
    sales: b.sales / 1000,
    share: b.share_pct,
  }));

  const roleDistribution = [
    { name: "Destination", value: 35 },
    { name: "Routine", value: 40 },
    { name: "Seasonal", value: 15 },
    { name: "Convenience", value: 10 },
  ];

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Category Performance Dashboard</h2>
        <p className="text-sm text-slate-500 mt-1">
          {demo.category_name} ({demo.category_role}) - Real-time KPIs and analytics
        </p>
      </div>

      {error && (
        <div className="mb-4 p-3 bg-amber-50 border border-amber-200 rounded text-amber-800 text-sm">
          Using demo data. Connect backend for live data.
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <KpiCard
          title="Total Sales"
          value={`$${(demo.total_sales / 1000).toFixed(0)}K`}
          subtitle={`${demo.total_units.toLocaleString()} units`}
          color="blue"
        />
        <KpiCard
          title="Gross Margin"
          value={`${demo.gross_margin_pct.toFixed(1)}%`}
          subtitle={`GMROI: ${demo.gmroi.toFixed(1)}`}
          color="green"
        />
        <KpiCard
          title="Market Share"
          value={`${demo.market_share_pct.toFixed(1)}%`}
          subtitle={`Penetration: ${demo.penetration_pct}%`}
          color="purple"
        />
        <KpiCard
          title="Inventory Turns"
          value={demo.inventory_turns.toFixed(1)}
          subtitle={`Fair share: ${demo.fair_share_index.toFixed(2)}`}
          color="amber"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        {/* Brand Sales Bar Chart */}
        <div className="bg-white rounded-lg border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Sales by Brand ($K)</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={brandChartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: number) => [`$${v.toFixed(0)}K`, "Sales"]} />
              <Bar dataKey="sales" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Category Role Pie Chart */}
        <div className="bg-white rounded-lg border border-slate-200 p-4">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Category Role Distribution</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie
                data={roleDistribution}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={100}
                dataKey="value"
                label={({ name, value }) => `${name}: ${value}%`}
              >
                {roleDistribution.map((_, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Legend />
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Scorecard Table */}
      <div className="bg-white rounded-lg border border-slate-200 p-4">
        <h3 className="text-sm font-semibold text-slate-700 mb-4">Category Scorecard</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="text-left py-2 px-3 font-medium text-slate-600">Metric</th>
                <th className="text-right py-2 px-3 font-medium text-slate-600">Value</th>
                <th className="text-left py-2 px-3 font-medium text-slate-600">Status</th>
              </tr>
            </thead>
            <tbody>
              {[
                { metric: "Total Sales", value: `$${demo.total_sales.toLocaleString()}`, status: "On track" },
                { metric: "Gross Margin %", value: `${demo.gross_margin_pct}%`, status: demo.gross_margin_pct > 45 ? "Above target" : "Below target" },
                { metric: "Inventory Turns", value: demo.inventory_turns.toString(), status: demo.inventory_turns > 12 ? "Healthy" : "Needs attention" },
                { metric: "GMROI", value: demo.gmroi.toFixed(2), status: demo.gmroi > 3 ? "Excellent" : demo.gmroi > 2 ? "Good" : "Needs improvement" },
                { metric: "Market Share", value: `${demo.market_share_pct}%`, status: "Competitive" },
                { metric: "Penetration", value: `${demo.penetration_pct}%`, status: "Strong" },
                { metric: "Avg Basket Size", value: `$${demo.avg_basket_size.toFixed(2)}`, status: "Growing" },
                { metric: "SKU Count", value: demo.num_skus.toString(), status: `${demo.num_brands} brands` },
                { metric: "Fair Share Index", value: demo.fair_share_index.toFixed(2), status: demo.fair_share_index > 1 ? "Over-indexing" : "Under-indexing" },
                { metric: "Trend", value: demo.trend_direction.replace(/_/g, " "), status: "Positive" },
              ].map((row, idx) => (
                <tr key={idx} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="py-2 px-3 text-slate-700">{row.metric}</td>
                  <td className="py-2 px-3 text-right font-mono font-medium">{row.value}</td>
                  <td className="py-2 px-3">
                    <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">
                      {row.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
