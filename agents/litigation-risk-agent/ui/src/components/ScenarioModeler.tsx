import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { getCase, runScenarios } from '../api';
import { Case, ScenarioResult } from '../types';

const fmt = (n: number) => n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(1)}M` : n >= 1_000 ? `$${(n / 1_000).toFixed(0)}K` : `$${n.toFixed(0)}`;

export default function ScenarioModeler() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [params, setParams] = useState({
    liability_probability: 0.5, damages_mean: 5000000, damages_std: 2500000,
    num_simulations: 10000, duration_mean_months: 24, include_settlement: true,
  });

  useEffect(() => {
    if (!id) return;
    getCase(id).then(c => {
      setCaseData(c);
      if (c.claimed_damages > 0) {
        setParams(p => ({ ...p, damages_mean: c.claimed_damages * 0.6, damages_std: c.claimed_damages * 0.3 }));
      }
    }).catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const handleRun = async () => {
    if (!id) return;
    setRunning(true);
    try {
      const res = await runScenarios({ case_id: id, ...params });
      setResult(res);
    } catch (err) { console.error(err); }
    finally { setRunning(false); }
  };

  // Build histogram data
  const histogramData = result ? result.histogram_bins.slice(0, -1).map((bin, i) => ({
    range: fmt(bin), count: result.histogram_counts[i], bin,
  })).filter(d => d.count > 0) : [];

  // Build tornado data
  const tornadoData = result?.tornado_factors?.map(f => ({
    factor: f.factor.replace(/_/g, ' '),
    low: f.low_ev - f.base_ev,
    high: f.high_ev - f.base_ev,
    swing: f.swing,
  })) || [];

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Scenario Modeler</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl shadow p-4 mb-6">
        <div className="grid grid-cols-2 md:grid-cols-6 gap-4 mb-4">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Liability Prob.</label>
            <input type="number" step="0.05" min="0" max="1" value={params.liability_probability}
              onChange={e => setParams(p => ({ ...p, liability_probability: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Damages Mean ($)</label>
            <input type="number" value={params.damages_mean}
              onChange={e => setParams(p => ({ ...p, damages_mean: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Damages Std ($)</label>
            <input type="number" value={params.damages_std}
              onChange={e => setParams(p => ({ ...p, damages_std: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Simulations</label>
            <input type="number" value={params.num_simulations} min={100} max={100000}
              onChange={e => setParams(p => ({ ...p, num_simulations: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Duration (mo)</label>
            <input type="number" value={params.duration_mean_months} min={1}
              onChange={e => setParams(p => ({ ...p, duration_mean_months: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div className="flex items-end">
            <button onClick={handleRun} disabled={running}
              className="w-full px-4 py-2 bg-pink-600 text-white rounded-lg hover:bg-pink-700 disabled:opacity-50 text-sm font-medium">
              {running ? 'Running...' : 'Run Monte Carlo'}
            </button>
          </div>
        </div>
      </div>

      {result && (
        <>
          {/* Statistics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Expected Value</div>
              <div className="text-xl font-bold text-blue-600">{fmt(result.expected_value)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Median</div>
              <div className="text-xl font-bold">{fmt(result.median)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">VaR (95%)</div>
              <div className="text-xl font-bold text-red-600">{fmt(result.var_95)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">CVaR (95%)</div>
              <div className="text-xl font-bold text-red-800">{fmt(result.cvar_95)}</div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4 mb-6">
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">5th Percentile</div>
              <div className="font-bold text-green-600">{fmt(result.percentile_5)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">25th - 75th Percentile</div>
              <div className="font-bold">{fmt(result.percentile_25)} - {fmt(result.percentile_75)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">95th Percentile</div>
              <div className="font-bold text-red-600">{fmt(result.percentile_95)}</div>
            </div>
          </div>

          {/* Histogram */}
          <div className="bg-white rounded-xl shadow p-6 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-4">Outcome Distribution ({params.num_simulations.toLocaleString()} simulations)</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={histogramData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="range" tick={{ fontSize: 10 }} interval="preserveStartEnd" />
                <YAxis />
                <Tooltip formatter={(v: number) => v.toLocaleString()} />
                <Bar dataKey="count" fill="#6366f1" name="Frequency" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Tornado chart */}
          {tornadoData.length > 0 && (
            <div className="bg-white rounded-xl shadow p-6 mb-6">
              <h3 className="text-sm font-semibold text-gray-700 mb-4">Sensitivity Analysis (Tornado)</h3>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={tornadoData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" tickFormatter={fmt} />
                  <YAxis type="category" dataKey="factor" width={130} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: number) => fmt(Math.abs(v))} />
                  <Bar dataKey="low" fill="#10b981" name="Low scenario" stackId="a" />
                  <Bar dataKey="high" fill="#ef4444" name="High scenario" stackId="a" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Scenario comparison */}
          {result.scenario_comparison.length > 0 && (
            <div className="bg-white rounded-xl shadow p-6 mb-6">
              <h3 className="text-sm font-semibold text-gray-700 mb-3">Path Comparison</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left">
                      <th className="py-2 font-medium text-gray-600">Strategy</th>
                      <th className="py-2 font-medium text-gray-600 text-right">Expected Value</th>
                      <th className="py-2 font-medium text-gray-600 text-right">5th Pct (Best)</th>
                      <th className="py-2 font-medium text-gray-600 text-right">95th Pct (Worst)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.scenario_comparison.map((s, i) => (
                      <tr key={i} className="border-b border-gray-100">
                        <td className="py-2 font-medium">{s.name}</td>
                        <td className="py-2 text-right">{fmt(s.expected_value)}</td>
                        <td className="py-2 text-right text-green-600">{fmt(s.p5)}</td>
                        <td className="py-2 text-right text-red-600">{fmt(s.p95)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      <div className="flex gap-3 text-sm">
        <Link to={`/cases/${id}/risk`} className="px-4 py-2 bg-red-100 text-red-700 rounded-lg hover:bg-red-200">Risk Scorecard</Link>
        <Link to={`/cases/${id}/settlement`} className="px-4 py-2 bg-yellow-100 text-yellow-700 rounded-lg hover:bg-yellow-200">Settlement</Link>
      </div>
    </div>
  );
}
