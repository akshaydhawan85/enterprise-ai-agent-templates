import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { listProducts, getPromotionImpact } from "../api";
import type { Product, PromotionImpact } from "../types";

export default function PromotionPlanner() {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedProduct, setSelectedProduct] = useState("");
  const [promoType, setPromoType] = useState("price_discount");
  const [discount, setDiscount] = useState(15);
  const [impact, setImpact] = useState<PromotionImpact | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    listProducts().then(setProducts);
  }, []);

  const handleEstimate = async () => {
    if (!selectedProduct) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({
        promo_type: promoType,
        discount_pct: String(discount),
        duration_periods: "1",
      });
      const res = await getPromotionImpact(selectedProduct, params.toString());
      setImpact(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const chartData = impact
    ? [
        { name: "Baseline", units: impact.baseline_demand },
        { name: "Promoted", units: impact.promoted_demand },
        { name: "Net Incremental", units: impact.net_incremental_units },
      ]
    : [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Promotion Planner</h1>

      <div className="bg-white rounded-lg shadow p-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium mb-1">Product</label>
            <select className="w-full border rounded px-3 py-2 text-sm" value={selectedProduct} onChange={(e) => setSelectedProduct(e.target.value)}>
              <option value="">Select product...</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} - {p.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Promotion Type</label>
            <select className="w-full border rounded px-3 py-2 text-sm" value={promoType} onChange={(e) => setPromoType(e.target.value)}>
              {["price_discount", "bogo", "display", "feature_ad", "bundling"].map((t) => (
                <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Discount %</label>
            <input type="number" className="w-full border rounded px-3 py-2 text-sm" min={0} max={80} value={discount} onChange={(e) => setDiscount(+e.target.value)} />
          </div>
          <div className="flex items-end">
            <button onClick={handleEstimate} disabled={loading || !selectedProduct} className="w-full bg-brand-600 text-white py-2 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
              {loading ? "Estimating..." : "Estimate Impact"}
            </button>
          </div>
        </div>

        {impact && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6">
            <Metric label="Lift %" value={`${impact.lift_pct.toFixed(1)}%`} color="text-green-700" />
            <Metric label="Cannibalization" value={`${impact.cannibalization_pct.toFixed(1)}%`} color="text-red-600" />
            <Metric label="Halo Effect" value={`${impact.halo_pct.toFixed(1)}%`} color="text-blue-600" />
            <Metric label="Post-Promo Dip" value={`${impact.post_promo_dip_pct.toFixed(1)}%`} color="text-orange-600" />
            <Metric label="Net Incremental Units" value={impact.net_incremental_units.toLocaleString()} color="text-gray-900" />
            <Metric label="Net Incremental Revenue" value={`$${impact.net_incremental_revenue.toLocaleString()}`} color="text-green-700" />
          </div>
        )}
      </div>

      {chartData.length > 0 && (
        <div className="bg-white rounded-lg shadow p-4" style={{ height: 300 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="units" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div className="bg-gray-50 rounded p-3">
      <p className="text-xs text-gray-500">{label}</p>
      <p className={`text-lg font-bold ${color}`}>{value}</p>
    </div>
  );
}
