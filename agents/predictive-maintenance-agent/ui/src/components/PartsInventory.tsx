import { useEffect, useState } from "react";
import type { SparePart, PartCriticality } from "../types";
import { getParts, updatePart } from "../api";

const CRITICALITY_COLORS: Record<PartCriticality, string> = {
  vital: "bg-red-100 text-red-700",
  essential: "bg-yellow-100 text-yellow-700",
  desirable: "bg-green-100 text-green-700",
};

export default function PartsInventory() {
  const [parts, setParts] = useState<SparePart[]>([]);
  const [loading, setLoading] = useState(true);
  const [showLowStock, setShowLowStock] = useState(false);

  useEffect(() => {
    const params: Record<string, string> = {};
    if (showLowStock) params["low_stock"] = "true";
    getParts(params)
      .then(setParts)
      .finally(() => setLoading(false));
  }, [showLowStock]);

  const lowStockParts = parts.filter((p) => p.quantity_on_hand <= p.reorder_point);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Spare Parts Inventory</h2>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={showLowStock}
            onChange={(e) => setShowLowStock(e.target.checked)}
            className="rounded"
          />
          Show low stock only
        </label>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-lg shadow p-4">
          <div className="text-xs text-gray-500 uppercase">Total Parts</div>
          <div className="text-2xl font-bold mt-1">{parts.length}</div>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <div className="text-xs text-gray-500 uppercase">Low Stock Alerts</div>
          <div className="text-2xl font-bold mt-1 text-orange-600">{lowStockParts.length}</div>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <div className="text-xs text-gray-500 uppercase">Total Value</div>
          <div className="text-2xl font-bold mt-1">
            ${parts.reduce((sum, p) => sum + p.unit_cost * p.quantity_on_hand, 0).toLocaleString()}
          </div>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <div className="text-xs text-gray-500 uppercase">Vital Parts</div>
          <div className="text-2xl font-bold mt-1 text-red-600">
            {parts.filter((p) => p.criticality === "vital").length}
          </div>
        </div>
      </div>

      {/* Reorder alerts */}
      {lowStockParts.length > 0 && (
        <div className="bg-orange-50 border border-orange-200 rounded-lg p-4 mb-6">
          <h3 className="text-sm font-medium text-orange-800 mb-2">Reorder Required</h3>
          <div className="space-y-1">
            {lowStockParts.map((p) => (
              <div key={p.id} className="flex items-center justify-between text-sm">
                <span className="text-orange-700">
                  {p.part_number} — {p.name}
                </span>
                <span className="text-orange-600 font-medium">
                  Stock: {p.quantity_on_hand} / ROP: {p.reorder_point}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {loading && <p className="text-gray-400">Loading parts...</p>}

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Part</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Criticality</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Stock</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">ROP</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Safety Stock</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">EOQ</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Unit Cost</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Lead Time</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Supplier</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {parts.map((p) => {
              const isLow = p.quantity_on_hand <= p.reorder_point;
              return (
                <tr key={p.id} className={isLow ? "bg-orange-50" : "hover:bg-gray-50"}>
                  <td className="px-4 py-3">
                    <div className="text-sm font-medium">{p.name}</div>
                    <div className="text-xs text-gray-500">{p.part_number}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-1 rounded text-xs font-medium ${CRITICALITY_COLORS[p.criticality]}`}>
                      {p.criticality}
                    </span>
                  </td>
                  <td className={`px-4 py-3 text-sm font-medium ${isLow ? "text-orange-600" : "text-gray-700"}`}>
                    {p.quantity_on_hand}
                  </td>
                  <td className="px-4 py-3 text-sm">{p.reorder_point}</td>
                  <td className="px-4 py-3 text-sm">{p.safety_stock}</td>
                  <td className="px-4 py-3 text-sm">{p.eoq ?? "N/A"}</td>
                  <td className="px-4 py-3 text-sm">${p.unit_cost.toFixed(2)}</td>
                  <td className="px-4 py-3 text-sm">{p.lead_time_days}d</td>
                  <td className="px-4 py-3 text-sm text-gray-500">{p.supplier ?? "N/A"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
