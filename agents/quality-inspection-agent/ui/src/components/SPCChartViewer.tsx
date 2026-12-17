import React, { useState } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ReferenceLine, ResponsiveContainer } from "recharts";
import { executeTool } from "../api";

export default function SPCChartViewer() {
  const [chartType, setChartType] = useState("xbar_r");
  const [rawData, setRawData] = useState("25.02,25.01,25.03,24.99,25.00\n25.01,24.98,25.02,25.01,24.99\n24.99,25.00,25.01,24.98,25.02\n25.03,25.01,25.00,25.02,24.99\n25.00,24.99,25.01,25.00,25.01\n25.02,25.03,25.01,25.00,24.98\n24.98,24.99,25.00,25.01,25.02\n25.01,25.00,24.99,25.02,25.01\n25.00,25.01,25.02,25.00,24.99\n24.99,25.00,25.01,25.01,25.00");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const parseData = (): any => {
    const lines = rawData.trim().split("\n").filter(Boolean);
    if (chartType === "xbar_r" || chartType === "xbar_s") {
      return lines.map((line) => line.split(",").map(Number));
    }
    return lines.map((line) => {
      const vals = line.split(",").map(Number);
      return vals.length === 1 ? vals[0] : vals;
    });
  };

  const handleAnalyze = async () => {
    setLoading(true);
    setError("");
    try {
      const data = parseData();
      const res = await executeTool("run_spc_analysis", { chart_type: chartType, data });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">SPC Chart Viewer</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Chart Type</label>
            <select value={chartType} onChange={(e) => setChartType(e.target.value)} className="w-full border rounded-lg p-2 text-sm">
              <option value="xbar_r">X-bar & R</option>
              <option value="xbar_s">X-bar & S</option>
              <option value="i_mr">I-MR (Individuals)</option>
              <option value="c_chart">c-chart (Defects)</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <label className="block text-sm font-medium text-gray-700 mb-1">Data (one subgroup per line, comma-separated)</label>
            <textarea rows={4} value={rawData} onChange={(e) => setRawData(e.target.value)} className="w-full border rounded-lg p-2 text-sm font-mono" />
          </div>
        </div>
        <button onClick={handleAnalyze} disabled={loading} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Analyzing..." : "Run SPC Analysis"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className={`p-4 rounded-lg ${result.is_in_control ? "bg-green-50 border border-green-200" : "bg-red-50 border border-red-200"}`}>
            <p className="font-semibold">{result.is_in_control ? "Process is IN CONTROL" : "Process is OUT OF CONTROL"}</p>
            {result.violations?.length > 0 && (
              <ul className="mt-2 space-y-1">{result.violations.map((v: any, i: number) => (
                <li key={i} className="text-sm text-red-700">Rule {v.rule_number}: {v.description}</li>
              ))}</ul>
            )}
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="font-semibold mb-3">{result.primary_chart?.name} Chart</h3>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={result.primary_chart?.data_points || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="subgroup" />
                <YAxis domain={["auto", "auto"]} />
                <Tooltip />
                <ReferenceLine y={result.primary_chart?.ucl} stroke="#ef4444" strokeDasharray="5 5" label="UCL" />
                <ReferenceLine y={result.primary_chart?.center_line} stroke="#3b82f6" label="CL" />
                <ReferenceLine y={result.primary_chart?.lcl} stroke="#ef4444" strokeDasharray="5 5" label="LCL" />
                <Line type="monotone" dataKey="value" stroke="#1d4ed8" dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {result.secondary_chart && (
            <div className="bg-white rounded-lg shadow p-6">
              <h3 className="font-semibold mb-3">{result.secondary_chart.name} Chart</h3>
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={result.secondary_chart.data_points || []}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="subgroup" />
                  <YAxis domain={["auto", "auto"]} />
                  <Tooltip />
                  <ReferenceLine y={result.secondary_chart.ucl} stroke="#ef4444" strokeDasharray="5 5" label="UCL" />
                  <ReferenceLine y={result.secondary_chart.center_line} stroke="#3b82f6" label="CL" />
                  <ReferenceLine y={result.secondary_chart.lcl} stroke="#ef4444" strokeDasharray="5 5" label="LCL" />
                  <Line type="monotone" dataKey="value" stroke="#7c3aed" dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {result.recommendations?.length > 0 && (
            <div className="bg-white rounded-lg shadow p-6">
              <h3 className="font-semibold mb-2">Recommendations</h3>
              <ul className="space-y-1">{result.recommendations.map((r: string, i: number) => (
                <li key={i} className="text-sm text-gray-700">- {r}</li>
              ))}</ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
