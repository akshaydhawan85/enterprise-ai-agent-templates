import React, { useEffect, useState } from "react";
import { getChurnSummary, predictChurn } from "../api";
import type { ChurnSummary } from "../types";

interface Props {
  onSelectCustomer: (id: string) => void;
}

export default function ChurnMonitor({ onSelectCustomer }: Props) {
  const [summary, setSummary] = useState<ChurnSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [predicting, setPredicting] = useState(false);
  const [horizon, setHorizon] = useState(90);

  useEffect(() => {
    loadSummary();
  }, []);

  async function loadSummary() {
    setLoading(true);
    try {
      const data = await getChurnSummary();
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
      await predictChurn(undefined, horizon);
      await loadSummary();
    } catch (err) {
      console.error(err);
    } finally {
      setPredicting(false);
    }
  }

  if (loading) return <div className="text-center py-12 text-gray-400">Loading churn data...</div>;

  const riskColors: Record<string, string> = {
    high: "bg-red-100 text-red-700",
    medium: "bg-orange-100 text-orange-700",
    low: "bg-green-100 text-green-700",
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-gray-800">Churn Monitor</h2>
        <div className="flex items-center gap-3">
          <select
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="border rounded-lg px-3 py-2 text-sm"
          >
            <option value={30}>30 Days</option>
            <option value={90}>90 Days</option>
            <option value={365}>12 Months</option>
          </select>
          <button
            onClick={handlePredict}
            disabled={predicting}
            className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 text-sm disabled:opacity-50"
          >
            {predicting ? "Running..." : "Run Churn Scoring"}
          </button>
        </div>
      </div>

      {/* Risk Distribution */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow p-5">
          <p className="text-sm text-gray-500">Total At Risk</p>
          <p className="text-3xl font-bold text-red-600">{summary?.total_at_risk ?? 0}</p>
        </div>
        <div className="bg-white rounded-xl shadow p-5 border-l-4 border-red-500">
          <p className="text-sm text-gray-500">High Risk</p>
          <p className="text-3xl font-bold text-red-600">{summary?.risk_distribution?.high ?? 0}</p>
          <p className="text-xs text-gray-400">Score 70-100</p>
        </div>
        <div className="bg-white rounded-xl shadow p-5 border-l-4 border-orange-400">
          <p className="text-sm text-gray-500">Medium Risk</p>
          <p className="text-3xl font-bold text-orange-500">{summary?.risk_distribution?.medium ?? 0}</p>
          <p className="text-xs text-gray-400">Score 40-69</p>
        </div>
        <div className="bg-white rounded-xl shadow p-5 border-l-4 border-green-400">
          <p className="text-sm text-gray-500">Low Risk</p>
          <p className="text-3xl font-bold text-green-600">{summary?.risk_distribution?.low ?? 0}</p>
          <p className="text-xs text-gray-400">Score 0-39</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top At-Risk Customers */}
        <div className="bg-white rounded-xl shadow">
          <div className="p-4 border-b">
            <h3 className="font-semibold text-gray-700">Top At-Risk Customers</h3>
          </div>
          <div className="divide-y max-h-96 overflow-y-auto">
            {summary?.top_at_risk?.map((c, i) => (
              <div
                key={c.customer_id}
                className="px-4 py-3 hover:bg-red-50 cursor-pointer flex items-center justify-between"
                onClick={() => onSelectCustomer(c.customer_id)}
              >
                <div className="flex items-center gap-3">
                  <span className="text-sm font-medium text-gray-500">#{i + 1}</span>
                  <div>
                    <p className="text-sm font-mono text-blue-600">{c.customer_id.slice(0, 12)}...</p>
                    <div className="flex gap-1 mt-0.5">
                      {c.drivers?.slice(0, 3).map((d, j) => (
                        <span key={j} className="text-[10px] bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded">
                          {d.replace(/_/g, " ")}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="text-right">
                  <span className={`px-2 py-1 rounded-full text-xs font-bold ${riskColors[c.risk_level]}`}>
                    {c.churn_score}%
                  </span>
                </div>
              </div>
            ))}
            {(!summary?.top_at_risk || summary.top_at_risk.length === 0) && (
              <p className="p-4 text-gray-400 text-sm text-center">No churn predictions yet. Run scoring to see at-risk customers.</p>
            )}
          </div>
        </div>

        {/* Churn Drivers */}
        <div className="bg-white rounded-xl shadow">
          <div className="p-4 border-b">
            <h3 className="font-semibold text-gray-700">Top Churn Drivers</h3>
          </div>
          <div className="p-4 space-y-3">
            {summary?.churn_drivers?.map((d) => {
              const maxCount = Math.max(...(summary?.churn_drivers?.map((x) => x.count) ?? [1]));
              const pct = (d.count / maxCount) * 100;
              return (
                <div key={d.driver}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-700 capitalize">{d.driver.replace(/_/g, " ")}</span>
                    <span className="text-gray-500">{d.count} customers</span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div className="bg-red-400 h-2 rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
            {(!summary?.churn_drivers || summary.churn_drivers.length === 0) && (
              <p className="text-gray-400 text-sm text-center">No churn drivers data yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
