import React, { useState } from "react";
import { executeTool } from "../api";

export default function SamplingCalculator() {
  const [lotSize, setLotSize] = useState("1000");
  const [aql, setAql] = useState("1.0");
  const [level, setLevel] = useState("normal");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleCalculate = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await executeTool("determine_sampling", {
        lot_size: parseInt(lotSize), aql: parseFloat(aql), inspection_level: level, general_level: 2,
      });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">AQL Sampling Plan Calculator</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div><label className="block text-sm font-medium text-gray-700 mb-1">Lot Size</label>
            <input type="number" value={lotSize} onChange={(e) => setLotSize(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">AQL (%)</label>
            <select value={aql} onChange={(e) => setAql(e.target.value)} className="w-full border rounded-lg p-2 text-sm">
              {["0.065", "0.10", "0.15", "0.25", "0.40", "0.65", "1.0", "1.5", "2.5", "4.0", "6.5"].map((v) => (
                <option key={v} value={v}>{v}%</option>
              ))}
            </select>
          </div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">Inspection Level</label>
            <select value={level} onChange={(e) => setLevel(e.target.value)} className="w-full border rounded-lg p-2 text-sm">
              <option value="normal">Normal</option>
              <option value="tightened">Tightened</option>
              <option value="reduced">Reduced</option>
            </select>
          </div>
        </div>
        <button onClick={handleCalculate} disabled={loading} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Calculating..." : "Calculate Plan"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold mb-4">Sampling Plan Result</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mb-6">
              <div><p className="text-xs text-gray-500">Code Letter</p><p className="text-3xl font-bold text-quality-700">{result.code_letter}</p></div>
              <div><p className="text-xs text-gray-500">Sample Size</p><p className="text-3xl font-bold text-gray-900">{result.sample_size}</p></div>
              <div><p className="text-xs text-gray-500">Accept (Ac)</p><p className="text-3xl font-bold text-green-600">{result.accept_number}</p></div>
              <div><p className="text-xs text-gray-500">Reject (Re)</p><p className="text-3xl font-bold text-red-600">{result.reject_number}</p></div>
            </div>
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-sm text-blue-800">{result.instructions}</p>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h4 className="font-semibold mb-2">Plan Details</h4>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div><span className="text-gray-500">Lot Size:</span> {result.lot_size}</div>
              <div><span className="text-gray-500">AQL:</span> {result.aql}%</div>
              <div><span className="text-gray-500">Inspection Level:</span> {result.inspection_level}</div>
              <div><span className="text-gray-500">Plan Type:</span> {result.plan_type}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
