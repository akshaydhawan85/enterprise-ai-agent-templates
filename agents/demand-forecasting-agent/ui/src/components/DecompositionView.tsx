import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { decomposeDemand, getProduct } from "../api";
import type { DecompositionResponse, Product } from "../types";

export default function DecompositionView() {
  const { productId } = useParams<{ productId: string }>();
  const [product, setProduct] = useState<Product | null>(null);
  const [data, setData] = useState<DecompositionResponse | null>(null);
  const [modelType, setModelType] = useState("auto");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (productId) getProduct(productId).then(setProduct);
  }, [productId]);

  const handleDecompose = async () => {
    if (!productId) return;
    setLoading(true);
    setError("");
    try {
      const res = await decomposeDemand({ product_id: productId, model_type: modelType });
      setData(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const chartData = data?.components.map((c, i) => ({
    period: c.period_start?.slice(0, 7) || `P${i + 1}`,
    original: c.original,
    trend: c.trend,
    seasonal: c.seasonal,
    residual: c.residual,
  })) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Demand Decomposition: {product?.name || productId}</h1>
        <div className="flex gap-3 items-center">
          <select className="border rounded px-2 py-1 text-sm" value={modelType} onChange={(e) => setModelType(e.target.value)}>
            <option value="auto">Auto</option>
            <option value="additive">Additive</option>
            <option value="multiplicative">Multiplicative</option>
          </select>
          <button onClick={handleDecompose} disabled={loading} className="bg-brand-600 text-white px-4 py-1.5 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
            {loading ? "Decomposing..." : "Decompose"}
          </button>
        </div>
      </div>

      {error && <p className="text-red-600 text-sm">{error}</p>}

      {data && (
        <>
          <div className="grid grid-cols-3 gap-4">
            <InfoCard label="Model" value={data.model_type} />
            <InfoCard label="Trend" value={data.trend_direction} />
            <InfoCard label="Seasonality Strength" value={`${(data.seasonality_strength * 100).toFixed(1)}%`} />
          </div>

          {[
            { key: "original", color: "#1d4ed8", label: "Original Demand" },
            { key: "trend", color: "#059669", label: "Trend Component" },
            { key: "seasonal", color: "#d97706", label: "Seasonal Component" },
            { key: "residual", color: "#dc2626", label: "Residual / Noise" },
          ].map(({ key, color, label }) => (
            <div key={key} className="bg-white rounded-lg shadow p-4" style={{ height: 200 }}>
              <h3 className="text-sm font-medium text-gray-600 mb-2">{label}</h3>
              <ResponsiveContainer width="100%" height="85%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="period" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey={key} stroke={color} strokeWidth={1.5} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ))}
        </>
      )}
    </div>
  );
}

function InfoCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-lg font-semibold capitalize">{value}</p>
    </div>
  );
}
