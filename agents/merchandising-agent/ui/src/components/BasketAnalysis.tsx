import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ScatterChart, Scatter, ZAxis } from "recharts";

const BASKET_RULES = [
  { category_b: "Dips & Salsas", lift: 2.30, support: 0.15, confidence: 0.50, interpretation: "strong_positive" },
  { category_b: "Beverages", lift: 1.85, support: 0.21, confidence: 0.70, interpretation: "moderate_positive" },
  { category_b: "Dairy", lift: 1.42, support: 0.12, confidence: 0.40, interpretation: "moderate_positive" },
  { category_b: "Bakery", lift: 1.15, support: 0.08, confidence: 0.25, interpretation: "moderate_positive" },
  { category_b: "Frozen", lift: 0.95, support: 0.09, confidence: 0.30, interpretation: "independent" },
  { category_b: "Pet Care", lift: 0.72, support: 0.04, confidence: 0.13, interpretation: "moderate_negative" },
];

const CROSS_SHOP = {
  our_share_pct: 22.5,
  competitors: [
    { competitor: "Walmart", share_pct: 28.0, color: "#3b82f6" },
    { competitor: "Kroger", share_pct: 15.0, color: "#10b981" },
    { competitor: "Target", share_pct: 10.0, color: "#ef4444" },
    { competitor: "Costco", share_pct: 8.0, color: "#f59e0b" },
    { competitor: "Other", share_pct: 16.5, color: "#94a3b8" },
  ],
};

const LIFT_COLORS = (lift: number) => {
  if (lift >= 2.0) return "#10b981";
  if (lift >= 1.5) return "#3b82f6";
  if (lift >= 1.0) return "#f59e0b";
  return "#ef4444";
};

const INTERPRETATION_LABELS: Record<string, string> = {
  strong_positive: "Strongly associated",
  moderate_positive: "Moderately associated",
  independent: "Independent",
  moderate_negative: "Negative association",
};

export default function BasketAnalysis() {
  const liftChartData = BASKET_RULES.map((r) => ({
    name: r.category_b,
    lift: r.lift,
    support: r.support,
    confidence: r.confidence,
  }));

  const shareData = [
    { name: "Our Store", value: CROSS_SHOP.our_share_pct, color: "#7c3aed" },
    ...CROSS_SHOP.competitors.map((c) => ({ name: c.competitor, value: c.share_pct, color: c.color })),
  ];

  const scatterData = BASKET_RULES.map((r) => ({
    name: r.category_b,
    x: r.support * 100,
    y: r.confidence * 100,
    z: r.lift * 100,
  }));

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Market Basket Analysis</h2>
        <p className="text-sm text-slate-500 mt-1">
          Cross-category purchase patterns, association rules, and competitive cross-shop insights
        </p>
      </div>

      {/* Association Rules Lift Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-1">Association Lift (with Snacks)</h3>
          <p className="text-xs text-slate-400 mb-4">Lift &gt; 1 = bought together more often than expected</p>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={liftChartData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" domain={[0, 3]} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 11 }} width={100} />
              <Tooltip
                formatter={(v: number, name: string) => {
                  if (name === "lift") return [v.toFixed(2), "Lift"];
                  return [v, name];
                }}
              />
              <Bar dataKey="lift" radius={[0, 4, 4, 0]}>
                {liftChartData.map((entry, i) => (
                  <Cell key={i} fill={LIFT_COLORS(entry.lift)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Support vs Confidence Scatter */}
        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-1">Support vs Confidence</h3>
          <p className="text-xs text-slate-400 mb-4">Bubble size = lift strength</p>
          <ResponsiveContainer width="100%" height={280}>
            <ScatterChart>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" dataKey="x" name="Support %" tick={{ fontSize: 11 }} label={{ value: "Support %", position: "insideBottom", offset: -5 }} />
              <YAxis type="number" dataKey="y" name="Confidence %" tick={{ fontSize: 11 }} label={{ value: "Confidence %", angle: -90, position: "insideLeft" }} />
              <ZAxis type="number" dataKey="z" range={[50, 400]} />
              <Tooltip
                formatter={(v: number, name: string) => [`${v.toFixed(1)}%`, name]}
                labelFormatter={() => ""}
              />
              <Scatter data={scatterData} fill="#3b82f6" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Cross-Shop Analysis */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Competitive Share of Category Spend</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={shareData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: number) => [`${v}%`, "Share"]} />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {shareData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Cross-Shop Insights</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between p-3 bg-purple-50 rounded-lg">
              <div>
                <p className="text-sm font-medium text-purple-800">Our Share</p>
                <p className="text-xs text-purple-600">Category penetration</p>
              </div>
              <span className="text-2xl font-bold text-purple-700">{CROSS_SHOP.our_share_pct}%</span>
            </div>
            <div className="flex items-center justify-between p-3 bg-red-50 rounded-lg">
              <div>
                <p className="text-sm font-medium text-red-800">Leakage</p>
                <p className="text-xs text-red-600">Spend going to competitors</p>
              </div>
              <span className="text-2xl font-bold text-red-700">{(100 - CROSS_SHOP.our_share_pct).toFixed(1)}%</span>
            </div>
            <div className="flex items-center justify-between p-3 bg-emerald-50 rounded-lg">
              <div>
                <p className="text-sm font-medium text-emerald-800">Opportunity</p>
                <p className="text-xs text-emerald-600">Capturable revenue</p>
              </div>
              <span className="text-2xl font-bold text-emerald-700">$1.06M</span>
            </div>
            <p className="text-xs text-slate-500 italic">
              Primary leakage to Walmart (28%) and Kroger (15%). Focus KVI competitive pricing and assortment depth in high-leakage segments.
            </p>
          </div>
        </div>
      </div>

      {/* Association Rules Table */}
      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <h3 className="text-sm font-semibold text-slate-700 p-4 border-b border-slate-200">Association Rule Details</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="py-2.5 px-4 text-left font-medium text-slate-600">Category</th>
                <th className="py-2.5 px-4 text-right font-medium text-slate-600">Lift</th>
                <th className="py-2.5 px-4 text-right font-medium text-slate-600">Support</th>
                <th className="py-2.5 px-4 text-right font-medium text-slate-600">Confidence</th>
                <th className="py-2.5 px-4 text-left font-medium text-slate-600">Interpretation</th>
              </tr>
            </thead>
            <tbody>
              {BASKET_RULES.map((r) => (
                <tr key={r.category_b} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="py-2 px-4 font-medium text-slate-800">{r.category_b}</td>
                  <td className="py-2 px-4 text-right font-mono" style={{ color: LIFT_COLORS(r.lift) }}>{r.lift.toFixed(2)}</td>
                  <td className="py-2 px-4 text-right font-mono">{(r.support * 100).toFixed(1)}%</td>
                  <td className="py-2 px-4 text-right font-mono">{(r.confidence * 100).toFixed(1)}%</td>
                  <td className="py-2 px-4 text-xs text-slate-600">{INTERPRETATION_LABELS[r.interpretation] ?? r.interpretation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
