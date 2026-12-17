import React, { useEffect, useState } from "react";
import { getCLVSummary, predictCLV } from "../api";
import type { CLVSummary } from "../types";

interface Props {
  onSelectCustomer: (id: string) => void;
}

export default function CLVAnalysis({ onSelectCustomer }: Props) {
  const [summary, setSummary] = useState<CLVSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [predicting, setPredicting] = useState(false);
  const [horizon, setHorizon] = useState(365);

  useEffect(() => {
    loadSummary();
  }, [horizon]);

  async function loadSummary() {
    setLoading(true);
    try {
      const data = await getCLVSummary(horizon);
      setSummary(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  async function handlePredict() {
    setPredicting(true);
    try {
      await predictCLV(undefined, horizon);
      await loadSummary();
    } catch (err) {
      console.error(err);
    } finally {
      setPredicting(false);
    }
  }

  if (loading) return <div className="text-center py-12 text-gray-400">Loading CLV analysis...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-gray-800">Customer Lifetime Value Analysis</h2>
        <div className="flex items-center gap-3">
          <select
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="border rounded-lg px-3 py-2 text-sm"
          >
            <option value={365}>1 Year</option>
            <option value={730}>2 Years</option>
            <option value={1095}>3 Years</option>
          </select>
          <button
            onClick={handlePredict}
            disabled={predicting}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm disabled:opacity-50"
          >
            {predicting ? "Running..." : "Run CLV Prediction"}
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Total Portfolio CLV</p>
          <p className="text-3xl font-bold text-green-600">
            ${summary?.total_portfolio_clv?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? "0"}
          </p>
        </div>
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Average CLV</p>
          <p className="text-3xl font-bold text-blue-600">
            ${summary?.avg_clv?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? "0"}
          </p>
        </div>
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Median CLV</p>
          <p className="text-3xl font-bold text-purple-600">
            ${summary?.median_clv?.toLocaleString(undefined, { maximumFractionDigits: 0 }) ?? "0"}
          </p>
        </div>
      </div>

      {/* CLV Deciles */}
      {summary?.clv_deciles && summary.clv_deciles.length > 0 && (
        <div className="bg-white rounded-xl shadow p-5 mb-6">
          <h3 className="font-semibold text-gray-700 mb-4">CLV Distribution (Deciles)</h3>
          <div className="flex items-end justify-between gap-2 h-48">
            {summary.clv_deciles.map((d) => {
              const maxVal = Math.max(...summary.clv_deciles.map((x) => x.max_clv)) || 1;
              const height = (d.max_clv / maxVal) * 100;
              return (
                <div key={d.decile} className="flex-1 flex flex-col items-center">
                  <span className="text-xs text-gray-500 mb-1">${d.max_clv.toFixed(0)}</span>
                  <div
                    className="w-full bg-gradient-to-t from-blue-600 to-blue-400 rounded-t"
                    style={{ height: `${height}%`, minHeight: 4 }}
                  />
                  <span className="text-xs text-gray-400 mt-1">D{d.decile}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Top Customers by CLV */}
      {summary?.top_customers && summary.top_customers.length > 0 && (
        <div className="bg-white rounded-xl shadow">
          <div className="p-4 border-b">
            <h3 className="font-semibold text-gray-700">Top Customers by CLV</h3>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-600 uppercase text-xs">
              <tr>
                <th className="px-4 py-3 text-left">Rank</th>
                <th className="px-4 py-3 text-left">Customer ID</th>
                <th className="px-4 py-3 text-right">CLV</th>
                <th className="px-4 py-3 text-right">Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {summary.top_customers.map((c, i) => (
                <tr
                  key={c.customer_id}
                  className="hover:bg-blue-50 cursor-pointer"
                  onClick={() => onSelectCustomer(c.customer_id)}
                >
                  <td className="px-4 py-3 font-medium text-gray-600">#{i + 1}</td>
                  <td className="px-4 py-3 text-blue-600 font-mono text-xs">{c.customer_id}</td>
                  <td className="px-4 py-3 text-right font-bold text-green-600">
                    ${c.clv.toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right text-gray-500">{(c.confidence * 100).toFixed(0)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
