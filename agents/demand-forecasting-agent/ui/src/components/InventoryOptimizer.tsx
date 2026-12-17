import React, { useEffect, useState } from "react";
import { listProducts, optimizeInventory } from "../api";
import type { Product, InventoryParams } from "../types";

export default function InventoryOptimizer() {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedProduct, setSelectedProduct] = useState("");
  const [serviceLevel, setServiceLevel] = useState(0.95);
  const [result, setResult] = useState<InventoryParams | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    listProducts().then(setProducts);
  }, []);

  const handleOptimize = async () => {
    if (!selectedProduct) return;
    setLoading(true);
    try {
      const res = await optimizeInventory({ product_id: selectedProduct, service_level: serviceLevel });
      setResult(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Inventory Optimizer</h1>

      <div className="bg-white rounded-lg shadow p-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium mb-1">Product</label>
            <select className="w-full border rounded px-3 py-2 text-sm" value={selectedProduct} onChange={(e) => setSelectedProduct(e.target.value)}>
              <option value="">Select product...</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} - {p.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Service Level</label>
            <input type="number" step="0.01" min={0.5} max={0.9999} className="w-full border rounded px-3 py-2 text-sm" value={serviceLevel} onChange={(e) => setServiceLevel(+e.target.value)} />
          </div>
          <div className="flex items-end">
            <button onClick={handleOptimize} disabled={loading || !selectedProduct} className="w-full bg-brand-600 text-white py-2 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
              {loading ? "Optimizing..." : "Optimize"}
            </button>
          </div>
        </div>

        {result && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6">
            <MetricCard label="Safety Stock" value={result.safety_stock.toLocaleString()} unit="units" />
            <MetricCard label="Reorder Point" value={result.reorder_point.toLocaleString()} unit="units" />
            <MetricCard label="Order Quantity (EOQ)" value={result.reorder_quantity.toLocaleString()} unit="units" />
            <MetricCard label="Days of Supply" value={result.days_of_supply.toLocaleString()} unit="days" />
            <MetricCard label="Cycle Service Level" value={`${(result.service_level * 100).toFixed(1)}%`} />
            <MetricCard label="Fill Rate" value={`${(result.fill_rate * 100).toFixed(2)}%`} />
            <MetricCard label="ABC Class" value={result.abc_class || "--"} />
            <MetricCard label="XYZ Class" value={result.xyz_class || "--"} />
            <MetricCard label="Annual Holding Cost" value={`$${result.annual_holding_cost.toLocaleString()}`} />
            <MetricCard label="Annual Ordering Cost" value={`$${result.annual_ordering_cost.toLocaleString()}`} />
            <MetricCard label="Total Annual Cost" value={`$${result.total_annual_cost.toLocaleString()}`} />
          </div>
        )}
      </div>
    </div>
  );
}

function MetricCard({ label, value, unit }: { label: string; value: string; unit?: string }) {
  return (
    <div className="bg-gray-50 rounded-lg p-4 border">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-xl font-bold">{value}</p>
      {unit && <p className="text-xs text-gray-400">{unit}</p>}
    </div>
  );
}
