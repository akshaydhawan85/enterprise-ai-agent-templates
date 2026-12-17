import { useState } from "react";
import { Package, Search, AlertTriangle } from "lucide-react";
import { fetchInventory } from "../api/client";
import type { InventoryResponse } from "../types";

/* ------------------------------------------------------------------ */
/* Mock warehouse inventory data                                      */
/* ------------------------------------------------------------------ */

interface InventoryRow {
  material: string;
  description: string;
  plant: string;
  stock: number;
  safety_stock: number;
  reorder_point: number;
  in_transit: number;
  on_order: number;
  uom: string;
  days_of_supply: number;
}

const MOCK_INVENTORY: InventoryRow[] = [
  { material: "MAT-100", description: "PCB Assembly Type A", plant: "Shanghai DC", stock: 12400, safety_stock: 8000, reorder_point: 10000, in_transit: 3200, on_order: 5000, uom: "EA", days_of_supply: 8.2 },
  { material: "MAT-200", description: "IC Chip A7 Module", plant: "Shanghai DC", stock: 5200, safety_stock: 6000, reorder_point: 7500, in_transit: 1800, on_order: 8000, uom: "EA", days_of_supply: 4.1 },
  { material: "MAT-300", description: "Connector Set B12", plant: "Rotterdam Hub", stock: 18900, safety_stock: 10000, reorder_point: 12000, in_transit: 4500, on_order: 6000, uom: "EA", days_of_supply: 14.5 },
  { material: "MAT-400", description: "Capacitor Kit SMD", plant: "Rotterdam Hub", stock: 3100, safety_stock: 4500, reorder_point: 5500, in_transit: 900, on_order: 3000, uom: "EA", days_of_supply: 2.8 },
  { material: "MAT-500", description: "Power Supply Unit", plant: "Chicago Central", stock: 7800, safety_stock: 5000, reorder_point: 6500, in_transit: 2100, on_order: 4000, uom: "EA", days_of_supply: 11.3 },
  { material: "MAT-600", description: "Enclosure Aluminum", plant: "Chicago Central", stock: 15200, safety_stock: 8000, reorder_point: 10000, in_transit: 0, on_order: 5000, uom: "EA", days_of_supply: 18.7 },
  { material: "MAT-700", description: "Thermal Paste Tube", plant: "Singapore Depot", stock: 42000, safety_stock: 20000, reorder_point: 25000, in_transit: 8000, on_order: 15000, uom: "EA", days_of_supply: 35.0 },
  { material: "MAT-800", description: "Display Panel 10in", plant: "Singapore Depot", stock: 2200, safety_stock: 3000, reorder_point: 4000, in_transit: 1500, on_order: 4000, uom: "EA", days_of_supply: 3.5 },
];

function stockStatus(stock: number, safety: number): { label: string; cls: string } {
  if (stock < safety * 0.5) return { label: "Critical", cls: "bg-red-100 text-red-700" };
  if (stock < safety) return { label: "Below Safety", cls: "bg-yellow-100 text-yellow-700" };
  return { label: "Adequate", cls: "bg-green-100 text-green-700" };
}

export default function InventoryView() {
  const [searchMaterial, setSearchMaterial] = useState("");
  const [searchPlant, setSearchPlant] = useState("");
  const [apiResult, setApiResult] = useState<InventoryResponse | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [searching, setSearching] = useState(false);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!searchMaterial) return;
    setSearching(true);
    setApiError(null);
    try {
      const res = await fetchInventory(searchMaterial, searchPlant || undefined);
      setApiResult(res);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  const belowSafety = MOCK_INVENTORY.filter((r) => r.stock < r.safety_stock);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Inventory Management</h1>
        <p className="mt-1 text-sm text-gray-500">
          Stock levels by product and warehouse, safety stock alerts, and reorder suggestions
        </p>
      </div>

      {/* Safety stock alerts */}
      {belowSafety.length > 0 && (
        <div className="rounded-lg border border-yellow-200 bg-yellow-50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-yellow-800">
            <AlertTriangle size={16} />
            {belowSafety.length} material(s) below safety stock
          </div>
          <ul className="mt-2 space-y-1">
            {belowSafety.map((r) => (
              <li key={r.material} className="text-sm text-yellow-700">
                <span className="font-medium">{r.material}</span> ({r.description}) at{" "}
                {r.plant}: {r.stock.toLocaleString()} / {r.safety_stock.toLocaleString()}{" "}
                safety stock -- {r.days_of_supply} days of supply remaining
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* API search */}
      <div className="card">
        <div className="card-header">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Search size={18} className="text-gray-500" />
            Look Up Inventory (SAP)
          </h2>
        </div>
        <form onSubmit={handleSearch} className="flex flex-wrap gap-3">
          <input
            className="input-field max-w-xs"
            value={searchMaterial}
            onChange={(e) => setSearchMaterial(e.target.value)}
            placeholder="Material number"
          />
          <input
            className="input-field max-w-xs"
            value={searchPlant}
            onChange={(e) => setSearchPlant(e.target.value)}
            placeholder="Plant (optional)"
          />
          <button type="submit" className="btn-primary" disabled={searching || !searchMaterial}>
            {searching ? "Searching..." : "Search"}
          </button>
        </form>

        {apiError && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {apiError}
          </div>
        )}

        {apiResult && (
          <div className="mt-4 rounded-lg border border-gray-200 bg-gray-50 p-4 text-sm">
            <p className="font-medium">
              Material: {apiResult.material} | Total Stock:{" "}
              {apiResult.total_unrestricted_stock.toLocaleString()}
            </p>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-gray-600 sm:grid-cols-4">
              <div>
                In Transit: <span className="font-medium">{apiResult.pipeline.in_transit.toLocaleString()}</span>
              </div>
              <div>
                On Order: <span className="font-medium">{apiResult.pipeline.on_order.toLocaleString()}</span>
              </div>
              <div>
                Expected 7d: <span className="font-medium">{apiResult.pipeline.expected_receipts_7d.toLocaleString()}</span>
              </div>
              <div>
                Expected 30d: <span className="font-medium">{apiResult.pipeline.expected_receipts_30d.toLocaleString()}</span>
              </div>
            </div>
            {apiResult.positions.length > 0 && (
              <table className="mt-3 w-full text-xs">
                <thead>
                  <tr className="border-b text-left text-gray-500">
                    <th className="pb-1">Plant</th>
                    <th className="pb-1">Storage Loc</th>
                    <th className="pb-1 text-right">Stock</th>
                    <th className="pb-1 text-right">Unit</th>
                  </tr>
                </thead>
                <tbody>
                  {apiResult.positions.map((p, i) => (
                    <tr key={i} className="border-b border-gray-100">
                      <td className="py-1">{p.plant}</td>
                      <td className="py-1">{p.storage_location}</td>
                      <td className="py-1 text-right">{p.unrestricted_stock.toLocaleString()}</td>
                      <td className="py-1 text-right">{p.unit}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </div>

      {/* Full inventory table */}
      <div className="card">
        <div className="card-header">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Package size={18} className="text-indigo-500" />
            Stock Levels by Product & Warehouse
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Material</th>
                <th className="pb-2">Description</th>
                <th className="pb-2">Plant</th>
                <th className="pb-2 text-right">Stock</th>
                <th className="pb-2 text-right">Safety</th>
                <th className="pb-2 text-right">Reorder Pt</th>
                <th className="pb-2 text-right">In Transit</th>
                <th className="pb-2 text-right">On Order</th>
                <th className="pb-2 text-right">DoS</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {MOCK_INVENTORY.map((r) => {
                const s = stockStatus(r.stock, r.safety_stock);
                return (
                  <tr key={r.material + r.plant} className="hover:bg-gray-50">
                    <td className="py-2 font-medium">{r.material}</td>
                    <td className="py-2 text-gray-600">{r.description}</td>
                    <td className="py-2 text-gray-600">{r.plant}</td>
                    <td className="py-2 text-right font-medium">{r.stock.toLocaleString()}</td>
                    <td className="py-2 text-right text-gray-500">{r.safety_stock.toLocaleString()}</td>
                    <td className="py-2 text-right text-gray-500">{r.reorder_point.toLocaleString()}</td>
                    <td className="py-2 text-right text-gray-500">{r.in_transit.toLocaleString()}</td>
                    <td className="py-2 text-right text-gray-500">{r.on_order.toLocaleString()}</td>
                    <td className="py-2 text-right">{r.days_of_supply}</td>
                    <td className="py-2">
                      <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${s.cls}`}>
                        {s.label}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Reorder suggestions */}
      <div className="card">
        <div className="card-header">
          <h2 className="text-lg font-semibold">Reorder Suggestions</h2>
        </div>
        <div className="space-y-2">
          {MOCK_INVENTORY.filter((r) => r.stock <= r.reorder_point).map((r) => (
            <div key={r.material + r.plant} className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
              <span className="font-medium">{r.material}</span> at {r.plant}: Stock (
              {r.stock.toLocaleString()}) is at or below reorder point (
              {r.reorder_point.toLocaleString()}). Recommend ordering{" "}
              {(r.reorder_point * 2 - r.stock + r.safety_stock).toLocaleString()} {r.uom} to
              restore target levels.
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
