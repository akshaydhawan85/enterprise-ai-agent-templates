import React, { useState } from "react";
import { executeTool } from "../api";

export default function SupplierScorecard() {
  const [ppm, setPpm] = useState("350");
  const [otd, setOtd] = useState("96.5");
  const [capaDays, setCapaDays] = useState("12");
  const [audit, setAudit] = useState("85");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleScore = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await executeTool("score_supplier", {
        quality_ppm: parseFloat(ppm), on_time_delivery: parseFloat(otd),
        capa_responsiveness_days: parseFloat(capaDays), audit_score: parseFloat(audit),
      });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const classColor = (c: string) =>
    ({ preferred: "bg-green-100 text-green-800", approved: "bg-blue-100 text-blue-800", conditional: "bg-yellow-100 text-yellow-800", disqualified: "bg-red-100 text-red-800" }[c] || "bg-gray-100");

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Supplier Quality Scorecard</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
          <div><label className="block text-sm font-medium text-gray-700 mb-1">Quality PPM</label>
            <input type="number" value={ppm} onChange={(e) => setPpm(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">OTD %</label>
            <input type="number" step="0.1" value={otd} onChange={(e) => setOtd(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">CAPA Response (days)</label>
            <input type="number" value={capaDays} onChange={(e) => setCapaDays(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">Audit Score (0-100)</label>
            <input type="number" value={audit} onChange={(e) => setAudit(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
        </div>
        <button onClick={handleScore} disabled={loading} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Scoring..." : "Calculate Score"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="bg-white rounded-lg shadow p-6 text-center">
            <p className="text-sm text-gray-500 mb-1">Composite Score</p>
            <p className="text-5xl font-bold text-gray-900">{result.composite_score}</p>
            <span className={`inline-block mt-2 px-4 py-1 rounded-full text-sm font-medium ${classColor(result.classification)}`}>
              {result.classification?.toUpperCase()}
            </span>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {Object.entries(result.component_scores || {}).map(([key, val]: [string, any]) => (
              <div key={key} className="bg-white rounded-lg shadow p-4">
                <p className="text-xs text-gray-500 capitalize">{key}</p>
                <div className="flex items-end gap-1">
                  <span className="text-2xl font-bold">{val}</span>
                  <span className="text-xs text-gray-400 mb-1">/ 100</span>
                </div>
                <div className="mt-2 h-2 bg-gray-200 rounded-full">
                  <div className="h-2 bg-quality-600 rounded-full" style={{ width: `${val}%` }} />
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="font-semibold mb-2">Weights</h3>
            <div className="flex gap-4 text-sm text-gray-600">
              {Object.entries(result.weights || {}).map(([k, v]: [string, any]) => (
                <span key={k} className="capitalize">{k}: {(v * 100).toFixed(0)}%</span>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
