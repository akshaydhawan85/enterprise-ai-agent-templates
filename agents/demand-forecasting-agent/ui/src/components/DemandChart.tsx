import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Area, ComposedChart,
} from "recharts";
import { getDemandHistory, generateForecast, getProduct } from "../api";
import type { DemandRecord, ForecastPoint, Product } from "../types";

export default function DemandChart() {
  const { productId } = useParams<{ productId: string }>();
  const [product, setProduct] = useState<Product | null>(null);
  const [history, setHistory] = useState<DemandRecord[]>([]);
  const [forecast, setForecast] = useState<ForecastPoint[]>([]);
  const [method, setMethod] = useState("auto");
  const [horizon, setHorizon] = useState(12);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!productId) return;
    getProduct(productId).then(setProduct);
    getDemandHistory(productId).then(setHistory);
  }, [productId]);

  const handleGenerate = async () => {
    if (!productId) return;
    setLoading(true);
    try {
      const res = await generateForecast({ product_id: productId, horizon, method });
      setForecast(res.points);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const chartData = [
    ...history.map((d) => ({
      date: d.period_start.slice(0, 7),
      actual: d.quantity,
      forecast: null as number | null,
      lower: null as number | null,
      upper: null as number | null,
    })),
    ...forecast.map((f) => ({
      date: f.period_start.slice(0, 7),
      actual: null as number | null,
      forecast: f.quantity,
      lower: f.lower_bound,
      upper: f.upper_bound,
    })),
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">
          Demand &amp; Forecast: {product?.name || productId}
        </h1>
        <div className="flex items-center gap-3">
          <select className="border rounded px-2 py-1 text-sm" value={method} onChange={(e) => setMethod(e.target.value)}>
            {["auto", "sma", "ema", "holt", "holt_winters_additive", "holt_winters_multiplicative", "croston"].map((m) => (
              <option key={m} value={m}>{m.replace(/_/g, " ")}</option>
            ))}
          </select>
          <input type="number" className="border rounded px-2 py-1 text-sm w-20" min={1} max={36} value={horizon} onChange={(e) => setHorizon(+e.target.value)} />
          <button onClick={handleGenerate} disabled={loading} className="bg-brand-600 text-white px-4 py-1.5 rounded text-sm hover:bg-brand-700 disabled:opacity-50">
            {loading ? "Running..." : "Generate Forecast"}
          </button>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-4" style={{ height: 420 }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Legend />
            <Area dataKey="upper" stroke="none" fill="#dbeafe" name="Upper Bound" />
            <Area dataKey="lower" stroke="none" fill="#ffffff" name="Lower Bound" />
            <Line type="monotone" dataKey="actual" stroke="#1d4ed8" strokeWidth={2} dot={{ r: 2 }} name="Actual" />
            <Line type="monotone" dataKey="forecast" stroke="#f97316" strokeWidth={2} strokeDasharray="6 3" dot={{ r: 2 }} name="Forecast" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {forecast.length > 0 && (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b">
              <tr>
                {["Period", "Forecast", "Lower", "Upper", "Method"].map((h) => (
                  <th key={h} className="text-left px-4 py-2 font-medium text-gray-600">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {forecast.map((f, i) => (
                <tr key={i} className="hover:bg-gray-50">
                  <td className="px-4 py-2">{f.period_start.slice(0, 10)}</td>
                  <td className="px-4 py-2 font-semibold">{f.quantity.toLocaleString()}</td>
                  <td className="px-4 py-2 text-gray-500">{f.lower_bound?.toLocaleString() ?? "--"}</td>
                  <td className="px-4 py-2 text-gray-500">{f.upper_bound?.toLocaleString() ?? "--"}</td>
                  <td className="px-4 py-2 text-xs">{f.method}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
