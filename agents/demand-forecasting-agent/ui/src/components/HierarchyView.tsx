import React, { useState } from "react";
import type { HierarchyNode } from "../types";

// Static demo hierarchy for visualization
const DEMO_HIERARCHY: HierarchyNode = {
  level: "company",
  name: "Total Portfolio",
  forecast_total: 50000,
  children: [
    {
      level: "division",
      name: "Electronics",
      forecast_total: 30000,
      children: [
        { level: "category", name: "Smartphones", forecast_total: 18000, children: [] },
        { level: "category", name: "Tablets", forecast_total: 8000, children: [] },
        { level: "category", name: "Accessories", forecast_total: 4000, children: [] },
      ],
    },
    {
      level: "division",
      name: "Home Appliances",
      forecast_total: 20000,
      children: [
        { level: "category", name: "Kitchen", forecast_total: 12000, children: [] },
        { level: "category", name: "Laundry", forecast_total: 5000, children: [] },
        { level: "category", name: "Climate", forecast_total: 3000, children: [] },
      ],
    },
  ],
};

export default function HierarchyView() {
  const [method, setMethod] = useState("middle_out");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Forecast Hierarchy</h1>
        <div className="flex gap-2 items-center">
          <label className="text-sm text-gray-600">Reconciliation:</label>
          <select className="border rounded px-3 py-1 text-sm" value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="top_down">Top-Down</option>
            <option value="bottom_up">Bottom-Up</option>
            <option value="middle_out">Middle-Out</option>
          </select>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <p className="text-sm text-gray-500 mb-4">
          {method === "top_down" && "Top-down: Total forecast is distributed to children proportionally."}
          {method === "bottom_up" && "Bottom-up: Leaf-level forecasts aggregate to parent totals."}
          {method === "middle_out" && "Middle-out: Division-level forecasts are kept, with aggregation up and disaggregation down."}
        </p>
        <TreeNode node={DEMO_HIERARCHY} depth={0} />
      </div>
    </div>
  );
}

function TreeNode({ node, depth }: { node: HierarchyNode; depth: number }) {
  const [expanded, setExpanded] = useState(true);
  const hasChildren = node.children.length > 0;
  const indent = depth * 24;
  const levelColors: Record<string, string> = {
    company: "bg-brand-600 text-white",
    division: "bg-blue-100 text-blue-800",
    category: "bg-green-100 text-green-800",
    sku: "bg-gray-100 text-gray-800",
  };

  return (
    <div>
      <div
        className="flex items-center gap-3 py-2 px-3 hover:bg-gray-50 rounded cursor-pointer"
        style={{ marginLeft: indent }}
        onClick={() => setExpanded(!expanded)}
      >
        {hasChildren && (
          <span className="text-xs text-gray-400">{expanded ? "v" : ">"}</span>
        )}
        {!hasChildren && <span className="w-3" />}
        <span className={`text-xs px-2 py-0.5 rounded ${levelColors[node.level] || "bg-gray-100"}`}>
          {node.level}
        </span>
        <span className="font-medium text-sm">{node.name}</span>
        <span className="ml-auto font-mono text-sm font-bold">{node.forecast_total.toLocaleString()}</span>
      </div>
      {expanded && hasChildren && (
        <div>
          {node.children.map((child, i) => (
            <TreeNode key={i} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}
