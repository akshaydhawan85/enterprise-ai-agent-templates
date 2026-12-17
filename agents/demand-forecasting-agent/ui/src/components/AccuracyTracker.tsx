import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from "recharts";
import { listProducts, getAccuracy } from "../api";
import type { Product, AccuracyMetrics } from "../types";

export default function AccuracyTracker() {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedProduct, setSelectedProduct] = useState("");
  const [metrics, setMetrics] = useState<AccuracyMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    listProducts().then(setProducts);
  }, []);

  const handleCheck = async () => {
    if (!selectedProduct) return;
    setLoading(true);
    setError("");
    try {
      const res = await getAccuracy(selectedProduct);
      setMetrics(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const chartData = metrics
    ? [
        { name: "MAPE", value: metrics.mape, fill: "#3b82f6" },
        { name: "WMAPE", value: metrics.wmape, fill: "#10b981" },
        { name: "Bias %", value: Math.abs(metrics.bias_pct), fill: metrics.bias_pct > 0 ? "#f97316" : "#ef4444" },
        { name: "Track. Signal", value: Math.abs(metrics.tracking_signal), fill: "#8b5cf6" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Forecast Accuracy Tracker</h1>

      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex gap-4 items-end mb-6">
          <div className="flex-1">
            <label className="block text-sm font-medium mb-1">Product</label>
            <select className="w-full border rounded px-3 py-2 text-sm" value={selectedProduct} onChange={(e) => setSelectedProduct(e.target.value)}>
              <option value="">Select product...</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} - {p.name}</option>)}
            </select>
          </div>
          <button onClick={handleCheck} disabled={loading || !selectedProduct} className="bg-brand-600 text-white px-6 py-2 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
            {loading ? "Loading..." : "Check Accuracy"}
          </button>
        </div>

        {error && <p className="text-red-600 text-sm">{error}</p>}

        {metrics && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
              <MetricCard label="MAPE" value={`${metrics.mape.toFixed(1)}%`} good={metrics.mape < 20} />
              <MetricCard label="WMAPE" value={`${metrics.wmape.toFixed(1)}%`} good={metrics.wmape < 20} />
              <MetricCard label="Bias" value={`${metrics.bias_pct > 0 ? "+" : ""}${metrics.bias_pct.toFixed(1)}%`} good={Math.abs(metrics.bias_pct) < 10} />
              <MetricCard label="Tracking Signal" value={metrics.tracking_signal.toFixed(2)} good={Math.abs(metrics.tracking_signal) < 4} />
              <MetricCard label="FVA" value={metrics.forecast_value_added != null ? `${metrics.forecast_value_added.toFixed(1)}%` : "N/A"} good={(metrics.forecast_value_added ?? 0) > 0} />
            </div>

            {metrics.is_biased && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6">
                <p className="text-red-800 font-medium">Bias Alert</p>
                <p className="text-red-700 text-sm">
                  Forecast appears to be {metrics.bias_direction === "over" ? "over-forecasting" : "under-forecasting"}.
                  Tracking signal ({metrics.tracking_signal.toFixed(2)}) exceeds threshold.
                  Review model parameters and recent demand patterns.
                </p>
              </div>
            )}

            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="value" radius={[4, 4, 0, 0]} />
                  <ReferenceLine y={20} stroke="#dc2626" strokeDasharray="3 3" label="Target" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function MetricCard({ label, value, good }: { label: string; value: string; good: boolean }) {
  return (
    <div className={`rounded-lg p-4 border ${good ? "bg-green-50 border-green-200" : "bg-red-50 border-red-200"}`}>
      <p className="text-xs text-gray-500">{label}</p>
      <p className={`text-xl font-bold ${good ? "text-green-700" : "text-red-700"}`}>{value}</p>
    </div>
  );
}
