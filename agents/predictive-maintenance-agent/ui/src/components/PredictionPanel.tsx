import { useEffect, useState } from "react";
import type { Prediction } from "../types";
import { getPredictions, runPrediction } from "../api";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";

interface Props {
  assetId: string | null;
}

function riskColor(score: number): string {
  if (score >= 80) return "#ef4444";
  if (score >= 60) return "#f97316";
  if (score >= 40) return "#eab308";
  return "#22c55e";
}

export default function PredictionPanel({ assetId }: Props) {
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!assetId) return;
    setLoading(true);
    getPredictions(assetId)
      .then(setPredictions)
      .finally(() => setLoading(false));
  }, [assetId]);

  const handleRunPrediction = async () => {
    if (!assetId) return;
    setRunning(true);
    try {
      const p = await runPrediction(assetId);
      setPredictions((prev) => [p, ...prev]);
    } catch {
      // Handle error
    } finally {
      setRunning(false);
    }
  };

  if (!assetId) {
    return (
      <div className="text-center py-20 text-gray-400">
        Select an asset to view failure predictions
      </div>
    );
  }

  const latest = predictions[0];

  const failureProbData = latest
    ? [
        { period: "7 days", probability: (latest.failure_probability_7d ?? 0) * 100 },
        { period: "30 days", probability: (latest.failure_probability_30d ?? 0) * 100 },
        { period: "90 days", probability: (latest.failure_probability_90d ?? 0) * 100 },
      ]
    : [];

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Failure Predictions</h2>
        <button
          onClick={handleRunPrediction}
          disabled={running}
          className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
        >
          {running ? "Running..." : "Run Prediction"}
        </button>
      </div>

      {loading && <p className="text-gray-400">Loading predictions...</p>}

      {latest && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* RUL Card */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500 uppercase mb-4">Remaining Useful Life</h3>
            <div className="text-center">
              <div className="text-5xl font-bold" style={{ color: riskColor(100 - latest.health_index) }}>
                {latest.rul_days.toFixed(0)}
              </div>
              <div className="text-gray-500 mt-1">days remaining</div>
              <div className="text-sm text-gray-400 mt-2">
                95% CI: [{latest.rul_lower_bound?.toFixed(0) ?? "?"} &ndash; {latest.rul_upper_bound?.toFixed(0) ?? "?"}] days
              </div>
              <div className="text-sm text-gray-400">
                Confidence: {((latest.confidence ?? 0) * 100).toFixed(0)}%
              </div>
            </div>

            <div className="mt-6 space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Health Index</span>
                <span className="font-medium" style={{ color: riskColor(100 - latest.health_index) }}>
                  {latest.health_index.toFixed(0)}%
                </span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className="h-2 rounded-full transition-all"
                  style={{
                    width: `${latest.health_index}%`,
                    backgroundColor: riskColor(100 - latest.health_index),
                  }}
                />
              </div>
              <div className="flex justify-between text-sm mt-3">
                <span className="text-gray-500">Failure Mode</span>
                <span className="font-medium capitalize">
                  {latest.failure_mode?.replace("_", " ") ?? "Unknown"}
                </span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Model</span>
                <span className="font-medium capitalize">{latest.degradation_model ?? "N/A"}</span>
              </div>
            </div>
          </div>

          {/* Failure Probability Chart */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-sm font-medium text-gray-500 uppercase mb-4">Failure Probability by Horizon</h3>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={failureProbData}>
                <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} tickFormatter={(v) => `${v}%`} />
                <Tooltip formatter={(v: number) => `${v.toFixed(1)}%`} />
                <Bar dataKey="probability" radius={[4, 4, 0, 0]}>
                  {failureProbData.map((entry, i) => (
                    <Cell key={i} fill={riskColor(entry.probability)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Prediction history */}
      {predictions.length > 1 && (
        <div className="mt-6 bg-white rounded-lg shadow overflow-hidden">
          <h3 className="px-4 py-3 text-sm font-medium text-gray-700 border-b">Prediction History</h3>
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Date</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">RUL (days)</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Health</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Confidence</th>
                <th className="px-4 py-2 text-left text-xs font-medium text-gray-500">Model</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {predictions.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-2 text-sm">{new Date(p.predicted_at).toLocaleDateString()}</td>
                  <td className="px-4 py-2 text-sm font-medium">{p.rul_days.toFixed(0)}</td>
                  <td className="px-4 py-2 text-sm">{p.health_index.toFixed(0)}%</td>
                  <td className="px-4 py-2 text-sm">{((p.confidence ?? 0) * 100).toFixed(0)}%</td>
                  <td className="px-4 py-2 text-sm capitalize">{p.degradation_model ?? "N/A"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
