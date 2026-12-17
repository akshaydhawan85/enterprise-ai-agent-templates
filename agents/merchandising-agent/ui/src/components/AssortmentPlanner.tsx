import React, { useState } from "react";
import { clsx } from "clsx";
import { useAssortment } from "../hooks/useAssortment";
import type { RecommendedSku, DeletionCandidate } from "../types";

const PARETO_COLORS: Record<string, string> = {
  A: "bg-emerald-100 text-emerald-800",
  B: "bg-blue-100 text-blue-800",
  C: "bg-amber-100 text-amber-800",
};

const DEMO_SKUS: RecommendedSku[] = [
  { sku: "SNK-001", name: "Classic Potato Chips 10oz", brand: "FritoLay", pareto_class: "A", margin_pct: 49.9, weekly_velocity: 12.5, annual_revenue: 279000, is_kvi: true },
  { sku: "SNK-008", name: "Spicy Lime Chips 9oz", brand: "Takis", pareto_class: "A", margin_pct: 57.8, weekly_velocity: 11.0, annual_revenue: 217000, is_kvi: false },
  { sku: "SNK-003", name: "Store Brand Tortilla Chips 13oz", brand: "ValueSelect", pareto_class: "A", margin_pct: 61.8, weekly_velocity: 15.0, annual_revenue: 194000, is_kvi: false },
  { sku: "SNK-007", name: "Trail Mix Premium 16oz", brand: "Planters", pareto_class: "A", margin_pct: 43.7, weekly_velocity: 4.2, annual_revenue: 174000, is_kvi: false },
  { sku: "SNK-002", name: "Organic Veggie Straws 7oz", brand: "Sensible Portions", pareto_class: "A", margin_pct: 54.9, weekly_velocity: 8.2, annual_revenue: 170000, is_kvi: false },
  { sku: "SNK-004", name: "Artisan Kettle Chips Sea Salt 8oz", brand: "KettleBrand", pareto_class: "B", margin_pct: 49.9, weekly_velocity: 5.3, annual_revenue: 151000, is_kvi: false },
  { sku: "SNK-006", name: "Budget Cheese Puffs 12oz", brand: "ValueSelect", pareto_class: "B", margin_pct: 57.3, weekly_velocity: 9.8, annual_revenue: 101000, is_kvi: false },
  { sku: "SNK-005", name: "Plant-Based Protein Crisps 5oz", brand: "BeyondSnack", pareto_class: "B", margin_pct: 49.9, weekly_velocity: 3.1, annual_revenue: 80000, lifecycle_stage: "introduction", is_kvi: false },
];

const DEMO_DELETIONS: DeletionCandidate[] = [
  { sku: "SNK-099", name: "Discontinued Pretzels 8oz", deletion_score: 85, reasons: ["Low velocity: 0.3 units/store/week", "Declining lifecycle", "Pareto C"] },
  { sku: "SNK-098", name: "Old Recipe Corn Chips 7oz", deletion_score: 62, reasons: ["Low margin: 8.2%", "Pareto C", "Minimal annual revenue: $800"] },
];

export default function AssortmentPlanner() {
  const [selectedTab, setSelectedTab] = useState<"recommended" | "deletions">("recommended");
  const { recommendation, loading } = useAssortment();

  const skus = recommendation?.recommended_skus ?? DEMO_SKUS;
  const deletions = recommendation?.deletions ?? DEMO_DELETIONS;
  const totalSales = skus.reduce((s, p) => s + p.annual_revenue, 0);
  const avgMargin = skus.reduce((s, p) => s + p.margin_pct, 0) / Math.max(skus.length, 1);

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Assortment Planner</h2>
        <p className="text-sm text-slate-500 mt-1">
          AI-powered SKU selection with Pareto analysis, localization, and deletion scoring
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
        {[
          { label: "Total SKUs", value: skus.length },
          { label: "Projected Sales", value: `$${(totalSales / 1000).toFixed(0)}K` },
          { label: "Avg Margin", value: `${avgMargin.toFixed(1)}%` },
          { label: "Deletions", value: deletions.length },
          { label: "Space-to-Sales", value: recommendation?.space_to_sales_index?.toFixed(2) ?? "1.02" },
        ].map((card) => (
          <div key={card.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <p className="text-xs text-slate-500 uppercase">{card.label}</p>
            <p className="text-xl font-bold text-slate-800 mt-1">{card.value}</p>
          </div>
        ))}
      </div>

      {/* Tab Selector */}
      <div className="flex gap-2 mb-4">
        {(["recommended", "deletions"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setSelectedTab(tab)}
            className={clsx(
              "px-4 py-2 text-sm font-medium rounded-lg transition-colors",
              selectedTab === tab
                ? "bg-merch-600 text-white"
                : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
            )}
          >
            {tab === "recommended" ? `Recommended SKUs (${skus.length})` : `Deletions (${deletions.length})`}
          </button>
        ))}
      </div>

      {/* SKU Table */}
      {selectedTab === "recommended" && (
        <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200">
                  <th className="text-left py-3 px-4 font-medium text-slate-600">SKU</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-600">Product</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-600">Brand</th>
                  <th className="text-center py-3 px-4 font-medium text-slate-600">Pareto</th>
                  <th className="text-right py-3 px-4 font-medium text-slate-600">Margin %</th>
                  <th className="text-right py-3 px-4 font-medium text-slate-600">Velocity/Wk</th>
                  <th className="text-right py-3 px-4 font-medium text-slate-600">Annual Rev</th>
                  <th className="text-center py-3 px-4 font-medium text-slate-600">Flags</th>
                </tr>
              </thead>
              <tbody>
                {skus.map((p) => (
                  <tr key={p.sku} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-2.5 px-4 font-mono text-xs">{p.sku}</td>
                    <td className="py-2.5 px-4 font-medium text-slate-800">{p.name}</td>
                    <td className="py-2.5 px-4 text-slate-600">{p.brand}</td>
                    <td className="py-2.5 px-4 text-center">
                      <span className={clsx("px-2 py-0.5 rounded-full text-xs font-medium", PARETO_COLORS[p.pareto_class] ?? "bg-gray-100")}>
                        {p.pareto_class}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono">{p.margin_pct.toFixed(1)}%</td>
                    <td className="py-2.5 px-4 text-right font-mono">{p.weekly_velocity.toFixed(1)}</td>
                    <td className="py-2.5 px-4 text-right font-mono">${(p.annual_revenue / 1000).toFixed(0)}K</td>
                    <td className="py-2.5 px-4 text-center">
                      {p.is_kvi && <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-700 text-xs mr-1">KVI</span>}
                      {p.lifecycle_stage === "introduction" && <span className="px-1.5 py-0.5 rounded bg-purple-100 text-purple-700 text-xs">New</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Deletions Table */}
      {selectedTab === "deletions" && (
        <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200">
                  <th className="text-left py-3 px-4 font-medium text-slate-600">SKU</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-600">Product</th>
                  <th className="text-center py-3 px-4 font-medium text-slate-600">Score</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-600">Reasons</th>
                </tr>
              </thead>
              <tbody>
                {deletions.map((d) => (
                  <tr key={d.sku} className="border-b border-slate-100 hover:bg-red-50">
                    <td className="py-2.5 px-4 font-mono text-xs">{d.sku}</td>
                    <td className="py-2.5 px-4 font-medium text-slate-800">{d.name}</td>
                    <td className="py-2.5 px-4 text-center">
                      <span className={clsx(
                        "px-2 py-0.5 rounded-full text-xs font-bold",
                        d.deletion_score >= 70 ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-800"
                      )}>
                        {d.deletion_score}
                      </span>
                    </td>
                    <td className="py-2.5 px-4">
                      <ul className="space-y-0.5">
                        {d.reasons.map((r, i) => (
                          <li key={i} className="text-xs text-slate-600">- {r}</li>
                        ))}
                      </ul>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
