import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { clsx } from "clsx";

const DEMO_TRENDS = [
  { attribute: "Plant-based", growth_rate_pct: 78, trend_score: 145, momentum: "strong", current_sales: 320000, num_skus: 8, color: "#10b981" },
  { attribute: "Organic", growth_rate_pct: 32, trend_score: 110, momentum: "strong", current_sales: 500000, num_skus: 15, color: "#3b82f6" },
  { attribute: "Sugar-free", growth_rate_pct: 27, trend_score: 75, momentum: "moderate", current_sales: 280000, num_skus: 12, color: "#f59e0b" },
  { attribute: "Locally-sourced", growth_rate_pct: 50, trend_score: 68, momentum: "moderate", current_sales: 150000, num_skus: 6, color: "#8b5cf6" },
  { attribute: "Premium-artisan", growth_rate_pct: 25, trend_score: 52, momentum: "emerging", current_sales: 200000, num_skus: 10, color: "#ec4899" },
];

const LIFECYCLE_UPDATES = [
  { sku: "SNK-005", name: "Plant-Based Protein Crisps", current_stage: "introduction", recommended_stage: "growth", confidence: 0.75 },
  { sku: "SNK-008", name: "Spicy Lime Chips", current_stage: "growth", recommended_stage: "maturity", confidence: 0.70 },
  { sku: "SNK-004", name: "Artisan Kettle Chips", current_stage: "maturity", recommended_stage: "maturity", confidence: 0.85 },
];

const CANNIBALIZATION_ALERTS = [
  {
    new_sku: "SNK-005", new_name: "Plant-Based Protein Crisps",
    existing_sku: "SNK-002", existing_name: "Organic Veggie Straws",
    overlap_score: 0.55, risk_level: "medium",
    reasons: ["Same segment", "Similar price point ($4.99 vs $3.99)"],
    estimated_impact: 8.5,
  },
];

const MOMENTUM_BADGES: Record<string, string> = {
  accelerating: "bg-emerald-100 text-emerald-800",
  strong: "bg-blue-100 text-blue-800",
  moderate: "bg-amber-100 text-amber-800",
  emerging: "bg-purple-100 text-purple-800",
};

const LIFECYCLE_COLORS: Record<string, string> = {
  introduction: "text-purple-600",
  growth: "text-emerald-600",
  maturity: "text-blue-600",
  decline: "text-red-600",
};

export default function TrendRadar() {
  const chartData = DEMO_TRENDS.map((t) => ({
    name: t.attribute,
    growth: t.growth_rate_pct,
    score: t.trend_score,
    fill: t.color,
  }));

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Trend Radar</h2>
        <p className="text-sm text-slate-500 mt-1">
          Emerging product trends, lifecycle indicators, and cannibalization alerts
        </p>
      </div>

      {/* Trend Growth Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div className="bg-white rounded-lg border border-slate-200 p-5">
          <h3 className="text-sm font-semibold text-slate-700 mb-4">Attribute Growth Rate (% YoY)</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={chartData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 11 }} width={100} />
              <Tooltip formatter={(v: number) => [`${v}%`, "YoY Growth"]} />
              <Bar dataKey="growth" radius={[0, 4, 4, 0]}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Trend Cards */}
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-slate-700">Emerging Trends</h3>
          {DEMO_TRENDS.map((t) => (
            <div key={t.attribute} className="bg-white rounded-lg border border-slate-200 p-4">
              <div className="flex items-center justify-between mb-2">
                <h4 className="font-medium text-slate-800">{t.attribute}</h4>
                <span className={clsx("px-2 py-0.5 rounded-full text-xs font-medium", MOMENTUM_BADGES[t.momentum])}>
                  {t.momentum}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div>
                  <span className="text-slate-500">Growth</span>
                  <p className="font-bold text-emerald-600">+{t.growth_rate_pct}%</p>
                </div>
                <div>
                  <span className="text-slate-500">Sales</span>
                  <p className="font-bold">${(t.current_sales / 1000).toFixed(0)}K</p>
                </div>
                <div>
                  <span className="text-slate-500">SKUs</span>
                  <p className="font-bold">{t.num_skus}</p>
                </div>
              </div>
              <div className="mt-2 w-full bg-slate-100 rounded-full h-1.5">
                <div className="h-1.5 rounded-full" style={{ width: `${Math.min(t.trend_score / 2, 100)}%`, backgroundColor: t.color }} />
              </div>
              <p className="text-[10px] text-slate-400 mt-1">Trend Score: {t.trend_score}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Lifecycle Updates */}
      <div className="bg-white rounded-lg border border-slate-200 p-5 mb-6">
        <h3 className="text-sm font-semibold text-slate-700 mb-4">Lifecycle Stage Transitions</h3>
        <div className="space-y-3">
          {LIFECYCLE_UPDATES.map((u) => (
            <div key={u.sku} className="flex items-center gap-4 p-3 bg-slate-50 rounded-lg">
              <div className="flex-1">
                <p className="text-sm font-medium text-slate-800">{u.name}</p>
                <p className="text-xs text-slate-500">{u.sku}</p>
              </div>
              <div className="flex items-center gap-2 text-sm">
                <span className={clsx("font-medium capitalize", LIFECYCLE_COLORS[u.current_stage])}>{u.current_stage}</span>
                <span className="text-slate-400">&rarr;</span>
                <span className={clsx("font-bold capitalize", LIFECYCLE_COLORS[u.recommended_stage])}>{u.recommended_stage}</span>
              </div>
              <div className="text-xs text-slate-500">
                {(u.confidence * 100).toFixed(0)}% conf.
              </div>
              {u.current_stage !== u.recommended_stage && (
                <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 text-xs font-medium">Changed</span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Cannibalization Alerts */}
      <div className="bg-white rounded-lg border border-red-200 p-5">
        <h3 className="text-sm font-semibold text-red-700 mb-4">Cannibalization Alerts</h3>
        {CANNIBALIZATION_ALERTS.map((alert) => (
          <div key={`${alert.new_sku}-${alert.existing_sku}`} className="p-4 bg-red-50 rounded-lg border border-red-100">
            <div className="flex items-center justify-between mb-3">
              <div>
                <p className="text-sm font-medium text-slate-800">{alert.new_name} vs {alert.existing_name}</p>
                <p className="text-xs text-slate-500">{alert.new_sku} may cannibalize {alert.existing_sku}</p>
              </div>
              <span className={clsx(
                "px-2 py-1 rounded text-xs font-bold",
                alert.risk_level === "high" ? "bg-red-200 text-red-800" : "bg-amber-200 text-amber-800"
              )}>
                {alert.risk_level.toUpperCase()} RISK
              </span>
            </div>
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <span className="text-slate-500">Overlap Score:</span>
                <span className="ml-1 font-bold">{(alert.overlap_score * 100).toFixed(0)}%</span>
              </div>
              <div>
                <span className="text-slate-500">Est. Velocity Impact:</span>
                <span className="ml-1 font-bold text-red-600">-{alert.estimated_impact}%</span>
              </div>
            </div>
            <div className="mt-2 space-y-1">
              {alert.reasons.map((r, i) => (
                <p key={i} className="text-xs text-slate-600">- {r}</p>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
