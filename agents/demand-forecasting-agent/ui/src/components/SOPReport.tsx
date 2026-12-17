import React, { useState } from "react";
import type { SOPSummary } from "../types";

// Demo S&OP summary
const DEMO_SOP: SOPSummary = {
  generated_at: new Date().toISOString(),
  period_label: "Q1 2025",
  total_demand_forecast: 125000,
  total_revenue_forecast: 2875000,
  forecast_accuracy_avg: 14.2,
  top_risks: [
    { product: "Smartphone X Pro", risk: "Component shortage may delay production by 3 weeks" },
    { product: "Wireless Earbuds", risk: "Competitor launch may reduce market share by 10%" },
    { product: "Smart Watch V3", risk: "Seasonal demand may be weaker due to economic slowdown" },
  ],
  top_opportunities: [
    { product: "Tablet Ultra", opportunity: "Back-to-school promotion expected to drive 25% lift" },
    { product: "Wireless Charger", opportunity: "Bundle opportunity with new phone launch" },
  ],
  inventory_health: { healthy: 12, overstock: 3, understock: 2, critical: 1 },
  recommendations: [
    "Expedite safety stock replenishment for 2 critical items to prevent stockouts.",
    "Reduce order quantities for 3 overstocked items by 20% in the next planning cycle.",
    "Schedule promotional activity for overstocked Wireless Earbuds to accelerate turnover.",
    "Update forecast models for Smartphone X Pro to incorporate supply constraint scenario.",
  ],
  executive_narrative: "",
};

export default function SOPReport() {
  const [report] = useState<SOPSummary>(DEMO_SOP);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">S&OP Executive Summary</h1>
        <span className="text-sm text-gray-500">{report.period_label}</span>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <KPI label="Total Demand Forecast" value={`${(report.total_demand_forecast / 1000).toFixed(0)}K units`} />
        <KPI label="Revenue Forecast" value={`$${(report.total_revenue_forecast / 1e6).toFixed(2)}M`} />
        <KPI label="Forecast Accuracy" value={`${(100 - report.forecast_accuracy_avg).toFixed(1)}%`} />
        <KPI label="Products Tracked" value={String(Object.values(report.inventory_health).reduce((a, b) => a + b, 0))} />
      </div>

      {/* Inventory Health */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="font-semibold mb-4">Inventory Health</h2>
        <div className="grid grid-cols-4 gap-3">
          <HealthBar label="Healthy" count={report.inventory_health.healthy} total={18} color="bg-green-500" />
          <HealthBar label="Overstock" count={report.inventory_health.overstock} total={18} color="bg-yellow-500" />
          <HealthBar label="Understock" count={report.inventory_health.understock} total={18} color="bg-orange-500" />
          <HealthBar label="Critical" count={report.inventory_health.critical} total={18} color="bg-red-500" />
        </div>
      </div>

      {/* Risks & Opportunities */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="font-semibold mb-4 text-red-700">Top Risks</h2>
          <ul className="space-y-3">
            {report.top_risks.map((r, i) => (
              <li key={i} className="bg-red-50 rounded p-3 text-sm">
                <span className="font-medium">{r.product}:</span> {r.risk}
              </li>
            ))}
          </ul>
        </div>
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="font-semibold mb-4 text-green-700">Top Opportunities</h2>
          <ul className="space-y-3">
            {report.top_opportunities.map((o, i) => (
              <li key={i} className="bg-green-50 rounded p-3 text-sm">
                <span className="font-medium">{o.product}:</span> {o.opportunity}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Recommendations */}
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="font-semibold mb-4">Recommendations</h2>
        <ol className="space-y-2 list-decimal list-inside">
          {report.recommendations.map((rec, i) => (
            <li key={i} className="text-sm text-gray-700">{rec}</li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function KPI({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
    </div>
  );
}

function HealthBar({ label, count, total, color }: { label: string; count: number; total: number; color: string }) {
  const pct = (count / total) * 100;
  return (
    <div>
      <div className="flex justify-between text-sm mb-1">
        <span>{label}</span>
        <span className="font-bold">{count}</span>
      </div>
      <div className="bg-gray-200 rounded-full h-3">
        <div className={`${color} rounded-full h-3 transition-all`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
