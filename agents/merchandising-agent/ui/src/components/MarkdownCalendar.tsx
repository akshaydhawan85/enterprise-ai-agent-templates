import React from "react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar, Cell } from "recharts";
import type { MarkdownScheduleEntry } from "../types";

const DEMO_SCHEDULE: MarkdownScheduleEntry[] = [
  { week: 1, price: 29.99, markdown_pct: 0, projected_units: 25, cumulative_sold: 25, remaining_inventory: 475, sell_through_pct: 5, phase: "Regular price" },
  { week: 2, price: 29.99, markdown_pct: 0, projected_units: 25, cumulative_sold: 50, remaining_inventory: 450, sell_through_pct: 10, phase: "Regular price" },
  { week: 3, price: 29.99, markdown_pct: 0, projected_units: 25, cumulative_sold: 75, remaining_inventory: 425, sell_through_pct: 15, phase: "Regular price" },
  { week: 4, price: 23.99, markdown_pct: 20, projected_units: 38, cumulative_sold: 113, remaining_inventory: 387, sell_through_pct: 22.6, phase: "Initial markdown" },
  { week: 5, price: 23.99, markdown_pct: 20, projected_units: 38, cumulative_sold: 151, remaining_inventory: 349, sell_through_pct: 30.2, phase: "Initial markdown" },
  { week: 6, price: 23.99, markdown_pct: 20, projected_units: 38, cumulative_sold: 189, remaining_inventory: 311, sell_through_pct: 37.8, phase: "Initial markdown" },
  { week: 7, price: 19.49, markdown_pct: 35, projected_units: 52, cumulative_sold: 241, remaining_inventory: 259, sell_through_pct: 48.2, phase: "Second markdown" },
  { week: 8, price: 19.49, markdown_pct: 35, projected_units: 52, cumulative_sold: 293, remaining_inventory: 207, sell_through_pct: 58.6, phase: "Second markdown" },
  { week: 9, price: 19.49, markdown_pct: 35, projected_units: 52, cumulative_sold: 345, remaining_inventory: 155, sell_through_pct: 69, phase: "Second markdown" },
  { week: 10, price: 14.99, markdown_pct: 50, projected_units: 65, cumulative_sold: 410, remaining_inventory: 90, sell_through_pct: 82, phase: "Clearance" },
  { week: 11, price: 14.99, markdown_pct: 50, projected_units: 55, cumulative_sold: 465, remaining_inventory: 35, sell_through_pct: 93, phase: "Clearance" },
  { week: 12, price: 14.99, markdown_pct: 50, projected_units: 35, cumulative_sold: 500, remaining_inventory: 0, sell_through_pct: 100, phase: "Clearance" },
];

const PHASE_COLORS: Record<string, string> = {
  "Regular price": "#3b82f6",
  "Initial markdown": "#f59e0b",
  "Second markdown": "#ef4444",
  "Clearance": "#7c3aed",
};

const AGING_DATA = [
  { bucket: "0-30 days", pct: 35, color: "#10b981" },
  { bucket: "31-60 days", pct: 30, color: "#3b82f6" },
  { bucket: "61-90 days", pct: 20, color: "#f59e0b" },
  { bucket: "90+ days", pct: 15, color: "#ef4444" },
];

export default function MarkdownCalendar() {
  const schedule = DEMO_SCHEDULE;
  const finalSellThrough = schedule[schedule.length - 1]?.sell_through_pct ?? 0;
  const totalRevenue = schedule.reduce((sum, w) => sum + w.projected_units * w.price, 0);
  const originalRevenue = schedule.reduce((sum, w) => sum + w.projected_units * 29.99, 0);
  const markdownCost = originalRevenue - totalRevenue;

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Markdown Management</h2>
        <p className="text-sm text-slate-500 mt-1">
          Optimized markdown cadence with sell-through projections and aging analysis
        </p>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
        {[
          { label: "Sell-Through", value: `${finalSellThrough}%`, good: finalSellThrough >= 80 },
          { label: "Total Revenue", value: `$${(totalRevenue / 1000).toFixed(1)}K`, good: true },
          { label: "Markdown Cost", value: `$${(markdownCost / 1000).toFixed(1)}K`, good: false },
          { label: "GMROI", value: "2.8", good: true },
          { label: "Weeks Remaining", value: "0", good: true },
        ].map((c) => (
          <div key={c.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <p className="text-xs text-slate-500 uppercase">{c.label}</p>
            <p className={`text-xl font-bold mt-1 ${c.good ? "text-emerald-700" : "text-red-600"}`}>{c.value}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Sell-through Curve */}
        <div className="lg:col-span-2 bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Sell-Through Projection by Week</h3>
          <ResponsiveContainer width="100%" height={320}>
            <AreaChart data={schedule}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="week" tick={{ fontSize: 11 }} label={{ value: "Week", position: "insideBottom", offset: -5 }} />
              <YAxis tick={{ fontSize: 11 }} domain={[0, 100]} label={{ value: "Sell-Through %", angle: -90, position: "insideLeft" }} />
              <Tooltip
                formatter={(value: number, name: string) => {
                  if (name === "sell_through_pct") return [`${value}%`, "Sell-Through"];
                  return [value, name];
                }}
                labelFormatter={(w) => `Week ${w}`}
              />
              <Area type="monotone" dataKey="sell_through_pct" stroke="#3b82f6" fill="#dbeafe" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
          <div className="mt-2 flex items-center justify-center">
            <div className="h-px bg-red-400 w-16 mr-2" style={{ borderTop: "2px dashed #ef4444" }} />
            <span className="text-xs text-red-500">Target: 80% sell-through</span>
          </div>
        </div>

        {/* Aging Analysis */}
        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Inventory Aging</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={AGING_DATA} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" domain={[0, 50]} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="bucket" tick={{ fontSize: 10 }} width={80} />
              <Tooltip formatter={(v: number) => [`${v}%`, "Inventory"]} />
              <Bar dataKey="pct" radius={[0, 4, 4, 0]}>
                {AGING_DATA.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div className="mt-4 px-3 py-2 bg-amber-50 border border-amber-200 rounded text-xs text-amber-800">
            Risk Level: <strong>Moderate</strong> - 35% of inventory over 60 days old
          </div>
        </div>
      </div>

      {/* Schedule Table */}
      <div className="mt-6 bg-white rounded-lg border border-slate-200 overflow-hidden">
        <h3 className="text-sm font-semibold text-slate-700 p-4 border-b border-slate-200">Week-by-Week Markdown Schedule</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="py-2.5 px-3 text-left font-medium text-slate-600">Week</th>
                <th className="py-2.5 px-3 text-left font-medium text-slate-600">Phase</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">Price</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">MD %</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">Units</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">Cumulative</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">Remaining</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">ST %</th>
              </tr>
            </thead>
            <tbody>
              {schedule.map((w) => (
                <tr key={w.week} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="py-2 px-3 font-mono">{w.week}</td>
                  <td className="py-2 px-3">
                    <span className="inline-flex items-center gap-1">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: PHASE_COLORS[w.phase] ?? "#94a3b8" }} />
                      {w.phase}
                    </span>
                  </td>
                  <td className="py-2 px-3 text-right font-mono">${w.price.toFixed(2)}</td>
                  <td className="py-2 px-3 text-right font-mono">{w.markdown_pct}%</td>
                  <td className="py-2 px-3 text-right font-mono">{w.projected_units}</td>
                  <td className="py-2 px-3 text-right font-mono">{w.cumulative_sold}</td>
                  <td className="py-2 px-3 text-right font-mono">{w.remaining_inventory}</td>
                  <td className="py-2 px-3 text-right font-mono font-medium">{w.sell_through_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
