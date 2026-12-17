import React from "react";
import { clsx } from "clsx";
import type { PlanogramPlacement } from "../types";

const DEMO_PLACEMENTS: PlanogramPlacement[] = [
  { sku: "SNK-001", name: "Classic Potato Chips", brand: "FritoLay", shelf: 3, shelf_position: "eye_level", facings: 4, linear_inches: 12, pct_space: 25, pct_sales: 23.5, space_to_sales_index: 1.064, days_of_supply: 2.2 },
  { sku: "SNK-008", name: "Spicy Lime Chips", brand: "Takis", shelf: 3, shelf_position: "eye_level", facings: 3, linear_inches: 9, pct_space: 18.8, pct_sales: 18.3, space_to_sales_index: 1.027, days_of_supply: 1.9 },
  { sku: "SNK-003", name: "Store Tortilla Chips", brand: "ValueSelect", shelf: 2, shelf_position: "waist_level", facings: 4, linear_inches: 12, pct_space: 25, pct_sales: 16.3, space_to_sales_index: 1.534, days_of_supply: 1.8, is_private_label: true },
  { sku: "SNK-007", name: "Trail Mix Premium", brand: "Planters", shelf: 4, shelf_position: "top_shelf", facings: 2, linear_inches: 6, pct_space: 12.5, pct_sales: 14.7, space_to_sales_index: 0.850, days_of_supply: 3.3 },
  { sku: "SNK-002", name: "Organic Veggie Straws", brand: "Sensible Portions", shelf: 2, shelf_position: "waist_level", facings: 2, linear_inches: 6, pct_space: 12.5, pct_sales: 14.3, space_to_sales_index: 0.874, days_of_supply: 2.8 },
  { sku: "SNK-006", name: "Budget Cheese Puffs", brand: "ValueSelect", shelf: 1, shelf_position: "bottom_shelf", facings: 3, linear_inches: 9, pct_space: 18.8, pct_sales: 8.5, space_to_sales_index: 2.212, days_of_supply: 2.1, is_private_label: true },
];

const SHELF_COLORS: Record<string, string> = {
  eye_level: "bg-emerald-100 border-emerald-300",
  waist_level: "bg-blue-100 border-blue-300",
  top_shelf: "bg-amber-100 border-amber-300",
  bottom_shelf: "bg-slate-100 border-slate-300",
  floor_level: "bg-red-100 border-red-300",
};

const SHELF_LABELS: Record<string, string> = {
  eye_level: "Eye Level (Premium)",
  waist_level: "Waist Level",
  top_shelf: "Top Shelf",
  bottom_shelf: "Bottom Shelf",
  floor_level: "Floor Level",
};

function StsIndicator({ value }: { value: number }) {
  const color = value > 1.15 ? "text-red-600" : value < 0.85 ? "text-amber-600" : "text-emerald-600";
  const label = value > 1.15 ? "Over-spaced" : value < 0.85 ? "Under-spaced" : "Balanced";
  return (
    <span className={clsx("text-xs font-medium", color)} title={`Space-to-Sales: ${value.toFixed(3)}`}>
      {value.toFixed(2)} ({label})
    </span>
  );
}

export default function PlanogramView() {
  const shelves = [4, 3, 2, 1, 0];
  const shelfNames = ["Top Shelf", "Eye Level", "Waist Level", "Bottom Shelf", "Floor Level"];

  // Group placements by shelf
  const byShelf: Record<number, PlanogramPlacement[]> = {};
  for (const p of DEMO_PLACEMENTS) {
    if (!byShelf[p.shelf]) byShelf[p.shelf] = [];
    byShelf[p.shelf].push(p);
  }

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-slate-800">Planogram Optimizer</h2>
        <p className="text-sm text-slate-500 mt-1">
          Visual shelf space allocation with velocity-based facings and adjacency optimization
        </p>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        {[
          { label: "Sales / Linear Ft", value: "$341,500" },
          { label: "Profit / Cubic Ft", value: "$22,767" },
          { label: "Avg Days of Supply", value: "2.5" },
          { label: "Space Utilization", value: "94%" },
        ].map((m) => (
          <div key={m.label} className="bg-white border border-slate-200 rounded-lg p-3">
            <p className="text-xs text-slate-500 uppercase">{m.label}</p>
            <p className="text-xl font-bold text-slate-800 mt-1">{m.value}</p>
          </div>
        ))}
      </div>

      {/* Visual Planogram */}
      <div className="bg-white rounded-lg border border-slate-200 p-5 mb-6">
        <h3 className="text-sm font-semibold text-slate-700 mb-4">Gondola - 4ft, 5 Shelves (Vertical Brand Blocking)</h3>
        <div className="space-y-1">
          {shelves.map((shelfIdx, i) => {
            const products = byShelf[shelfIdx] ?? [];
            const totalInches = products.reduce((s, p) => s + p.linear_inches, 0);

            return (
              <div key={shelfIdx} className="flex items-stretch">
                <div className="w-28 flex-shrink-0 flex items-center justify-end pr-3">
                  <span className="text-xs text-slate-500 text-right">{shelfNames[i]}</span>
                </div>
                <div className="flex-1 flex border border-slate-300 rounded bg-slate-50 min-h-[48px]">
                  {products.length === 0 ? (
                    <div className="flex-1 flex items-center justify-center text-xs text-slate-400">Empty</div>
                  ) : (
                    products.map((p) => (
                      <div
                        key={p.sku}
                        className={clsx(
                          "flex flex-col items-center justify-center border-r last:border-r-0 px-2 py-1 text-center",
                          SHELF_COLORS[p.shelf_position] ?? "bg-slate-50"
                        )}
                        style={{ width: `${(p.linear_inches / 48) * 100}%`, minWidth: "60px" }}
                        title={`${p.name} - ${p.facings} facings, ${p.days_of_supply} DOS`}
                      >
                        <span className="text-[10px] font-mono text-slate-500">{p.sku}</span>
                        <span className="text-xs font-medium text-slate-700 truncate w-full">{p.brand}</span>
                        <span className="text-[10px] text-slate-500">{p.facings}F</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Placement Details Table */}
      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <h3 className="text-sm font-semibold text-slate-700 p-4 border-b border-slate-200">Product Placement Details</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                <th className="py-2.5 px-3 text-left font-medium text-slate-600">SKU</th>
                <th className="py-2.5 px-3 text-left font-medium text-slate-600">Product</th>
                <th className="py-2.5 px-3 text-left font-medium text-slate-600">Position</th>
                <th className="py-2.5 px-3 text-center font-medium text-slate-600">Facings</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">% Space</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">% Sales</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">STS Index</th>
                <th className="py-2.5 px-3 text-right font-medium text-slate-600">DOS</th>
              </tr>
            </thead>
            <tbody>
              {DEMO_PLACEMENTS.map((p) => (
                <tr key={p.sku} className="border-b border-slate-100 hover:bg-slate-50">
                  <td className="py-2 px-3 font-mono text-xs">{p.sku}</td>
                  <td className="py-2 px-3">
                    <span className="font-medium text-slate-800">{p.name}</span>
                    {p.is_private_label && <span className="ml-1 text-[10px] px-1 py-0.5 bg-purple-100 text-purple-700 rounded">PL</span>}
                  </td>
                  <td className="py-2 px-3 text-xs">{SHELF_LABELS[p.shelf_position] ?? p.shelf_position}</td>
                  <td className="py-2 px-3 text-center font-mono">{p.facings}</td>
                  <td className="py-2 px-3 text-right font-mono">{p.pct_space}%</td>
                  <td className="py-2 px-3 text-right font-mono">{p.pct_sales}%</td>
                  <td className="py-2 px-3 text-right"><StsIndicator value={p.space_to_sales_index} /></td>
                  <td className="py-2 px-3 text-right font-mono">{p.days_of_supply}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
