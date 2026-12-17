import React, { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Line, ComposedChart, ResponsiveContainer } from "recharts";
import { executeTool } from "../api";

const DEFAULT_DATA = '{"Solder Bridge": 45, "Cold Joint": 32, "Missing Component": 28, "Tombstone": 15, "Wrong Part": 12, "Trace Break": 8, "Reversed": 5, "Other": 3}';

export default function ParetoChart() {
  const [rawData, setRawData] = useState(DEFAULT_DATA);
  const [threshold, setThreshold] = useState("80");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleAnalyze = async () => {
    setLoading(true);
    setError("");
    try {
      const defect_counts = JSON.parse(rawData);
      const res = await executeTool("analyze_pareto", { defect_counts, threshold: parseFloat(threshold) });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const chartData = result ? result.categories.map((cat: string, i: number) => ({
    name: cat,
    count: result.counts[i],
    cumulative: result.cumulative_percentages[i],
    isVital: result.vital_few.includes(cat),
  })) : [];

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Pareto Analysis</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
          <div className="md:col-span-3">
            <label className="block text-sm font-medium text-gray-700 mb-1">Defect Counts (JSON)</label>
            <textarea rows={3} value={rawData} onChange={(e) => setRawData(e.target.value)} className="w-full border rounded-lg p-2 text-sm font-mono" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Threshold (%)</label>
            <input type="number" value={threshold} onChange={(e) => setThreshold(e.target.value)} className="w-full border rounded-lg p-2 text-sm" />
          </div>
        </div>
        <button onClick={handleAnalyze} disabled={loading} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Analyzing..." : "Run Pareto Analysis"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="space-y-6">
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="font-semibold mb-3">Pareto Chart</h3>
            <ResponsiveContainer width="100%" height={350}>
              <ComposedChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" angle={-30} textAnchor="end" height={80} tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} unit="%" />
                <Tooltip />
                <Bar yAxisId="left" dataKey="count" fill="#3b82f6" />
                <Line yAxisId="right" type="monotone" dataKey="cumulative" stroke="#ef4444" strokeWidth={2} dot={{ r: 4 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-white rounded-lg shadow p-6">
              <h4 className="font-semibold text-red-700 mb-2">Vital Few ({result.vital_few?.length})</h4>
              <p className="text-sm text-gray-600 mb-2">Account for {result.vital_few_percentage}% of defects</p>
              <ul className="space-y-1">{result.vital_few?.map((v: string) => (
                <li key={v} className="text-sm font-medium text-red-600">- {v}</li>
              ))}</ul>
            </div>
            <div className="bg-white rounded-lg shadow p-6">
              <h4 className="font-semibold text-gray-500 mb-2">Trivial Many ({result.trivial_many?.length})</h4>
              <ul className="space-y-1">{result.trivial_many?.map((v: string) => (
                <li key={v} className="text-sm text-gray-500">- {v}</li>
              ))}</ul>
            </div>
          </div>

          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <p className="text-sm text-blue-800">{result.insight}</p>
          </div>
        </div>
      )}
    </div>
  );
}
