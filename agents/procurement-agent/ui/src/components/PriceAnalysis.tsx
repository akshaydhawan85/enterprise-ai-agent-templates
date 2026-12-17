import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line, Legend, ReferenceLine } from "recharts";

const BENCHMARK_DATA = [
  { item: "Server Rack", current: 4200, market25: 3800, median: 4100, market75: 4500, shouldCost: 3950 },
  { item: "Network Switch", current: 1850, market25: 1600, median: 1750, market75: 2100, shouldCost: 1700 },
  { item: "SSD Storage", current: 320, market25: 280, median: 310, market75: 350, shouldCost: 290 },
  { item: "UPS System", current: 5800, market25: 5200, median: 5600, market75: 6200, shouldCost: 5400 },
];

const COMMODITY_TRENDS = [
  { month: "Jun", steel: 100, copper: 100, resin: 100 },
  { month: "Jul", steel: 102, copper: 98, resin: 97 },
  { month: "Aug", steel: 105, copper: 103, resin: 94 },
  { month: "Sep", steel: 103, copper: 107, resin: 91 },
  { month: "Oct", steel: 107, copper: 105, resin: 93 },
  { month: "Nov", steel: 108, copper: 110, resin: 90 },
];

const COST_BREAKDOWN = [
  { component: "Raw Materials", pct: 42 },
  { component: "Labor", pct: 22 },
  { component: "Overhead", pct: 15 },
  { component: "SG&A", pct: 8 },
  { component: "Margin", pct: 13 },
];

export default function PriceAnalysis() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Price Analysis</h2>
        <p className="text-sm text-gray-500 mt-1">Market benchmarking, should-cost modeling, and commodity tracking</p>
      </div>

      {/* Benchmark comparison */}
      <div className="bg-white rounded-lg shadow p-5">
        <h3 className="font-semibold text-gray-700 mb-4">Price Benchmarking vs Market</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={BENCHMARK_DATA}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="item" />
            <YAxis tickFormatter={(v) => `$${v}`} />
            <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
            <Legend />
            <Bar dataKey="market25" fill="#93c5fd" name="25th Percentile" />
            <Bar dataKey="median" fill="#3b82f6" name="Market Median" />
            <Bar dataKey="current" fill="#ef4444" name="Current Price" />
            <Bar dataKey="shouldCost" fill="#22c55e" name="Should-Cost" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Commodity trends */}
        <div className="bg-white rounded-lg shadow p-5">
          <h3 className="font-semibold text-gray-700 mb-4">Commodity Price Indices (Base=100)</h3>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={COMMODITY_TRENDS}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" />
              <YAxis domain={[85, 115]} />
              <Tooltip />
              <Legend />
              <ReferenceLine y={100} stroke="#9ca3af" strokeDasharray="3 3" label="Base" />
              <Line type="monotone" dataKey="steel" stroke="#3b82f6" name="Steel" strokeWidth={2} />
              <Line type="monotone" dataKey="copper" stroke="#f59e0b" name="Copper" strokeWidth={2} />
              <Line type="monotone" dataKey="resin" stroke="#22c55e" name="Resin" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Should-cost breakdown */}
        <div className="bg-white rounded-lg shadow p-5">
          <h3 className="font-semibold text-gray-700 mb-4">Should-Cost Breakdown</h3>
          <div className="space-y-3">
            {COST_BREAKDOWN.map((c) => (
              <div key={c.component}>
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-600">{c.component}</span>
                  <span className="font-medium">{c.pct}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-3">
                  <div
                    className="bg-primary-500 h-3 rounded-full transition-all"
                    style={{ width: `${c.pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 p-3 bg-yellow-50 border border-yellow-200 rounded text-sm text-yellow-800">
            Current price is 6.3% above should-cost model. Estimated savings of $250/unit through
            negotiation targeting material cost and margin reduction.
          </div>
        </div>
      </div>
    </div>
  );
}
