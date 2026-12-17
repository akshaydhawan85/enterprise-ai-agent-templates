import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ReferenceLine, ResponsiveContainer } from "recharts";
import { executeTool } from "../api";

export default function CapabilityReport() {
  const [rawMeasurements, setRawMeasurements] = useState("25.02,25.01,25.03,24.99,25.00,25.01,24.98,25.02,25.01,24.99,24.99,25.00,25.01,24.98,25.02,25.03,25.01,25.00,25.02,24.99,25.00,24.99,25.01,25.00,25.01,25.02,25.03,25.01,25.00,24.98");
  const [usl, setUsl] = useState("25.05");
  const [lsl, setLsl] = useState("24.95");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleCalculate = async () => {
    setLoading(true);
    setError("");
    try {
      const measurements = rawMeasurements.split(",").map(Number).filter((n) => !isNaN(n));
      const res = await executeTool("calculate_capability", { measurements, usl: parseFloat(usl), lsl: parseFloat(lsl) });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const cpkColor = (cpk: number) => cpk >= 1.67 ? "text-green-600" : cpk >= 1.33 ? "text-blue-600" : cpk >= 1.0 ? "text-yellow-600" : "text-red-600";

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Process Capability Analysis</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="md:col-span-3">
            <label className="block text-sm font-medium text-gray-700 mb-1">Measurements (comma-separated)</label>
            <textarea rows={2} value={rawMeasurements} onChange={(e) => setRawMeasurements(e.target.value)} className="w-full border rounded-lg p-2 text-sm font-mono" />
          </div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">USL</label>
            <input type="number" step="any" value={usl} onChange={(e) => setUsl(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
          <div><label className="block text-sm font-medium text-gray-700 mb-1">LSL</label>
            <input type="number" step="any" value={lsl} onChange={(e) => setLsl(e.target.value)} className="w-full border rounded-lg p-2 text-sm" /></div>
        </div>
        <button onClick={handleCalculate} disabled={loading} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Calculating..." : "Calculate Capability"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: "Cp", value: result.cp },
              { label: "Cpk", value: result.cpk },
              { label: "Pp", value: result.pp },
              { label: "Ppk", value: result.ppk },
              { label: "Sigma Level", value: result.sigma_level },
              { label: "DPMO", value: result.dpmo?.toFixed(0) },
              { label: "Mean", value: result.mean?.toFixed(4) },
              { label: "Std Dev", value: result.std_dev_overall?.toFixed(4) },
            ].map((item) => (
              <div key={item.label} className="bg-white rounded-lg shadow p-4">
                <p className="text-xs text-gray-500">{item.label}</p>
                <p className={`text-2xl font-bold ${item.label === "Cpk" ? cpkColor(result.cpk) : "text-gray-900"}`}>
                  {typeof item.value === "number" ? item.value.toFixed(2) : item.value}
                </p>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <p className="text-sm font-medium text-gray-700">Benchmark: <span className="font-normal">{result.benchmark}</span></p>
            <p className="text-sm font-medium text-gray-700 mt-1">Out of Spec: <span className="font-normal">{result.percent_out_of_spec}%</span></p>
            <p className="text-sm font-medium text-gray-700 mt-1">Normality (p-value): <span className="font-normal">{result.normality_p_value} ({result.is_normal ? "Normal" : "Non-normal"})</span></p>
          </div>

          {result.histogram_data && (
            <div className="bg-white rounded-lg shadow p-6">
              <h3 className="font-semibold mb-3">Distribution Histogram</h3>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={result.histogram_data}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="bin_start" tickFormatter={(v: number) => v.toFixed(3)} />
                  <YAxis />
                  <Tooltip />
                  <ReferenceLine x={parseFloat(usl)} stroke="#ef4444" label="USL" />
                  <ReferenceLine x={parseFloat(lsl)} stroke="#ef4444" label="LSL" />
                  <Bar dataKey="count" fill="#3b82f6" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
