import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { getCase, analyzeSettlement } from '../api';
import { Case, SettlementAnalysis as SA } from '../types';

const fmt = (n: number) => n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(1)}M` : n >= 1_000 ? `$${(n / 1_000).toFixed(0)}K` : `$${n.toFixed(0)}`;

export default function SettlementAnalysis() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [analysis, setAnalysis] = useState<SA | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [defenseCost, setDefenseCost] = useState(500000);
  const [plaintiffCost, setPlaintiffCost] = useState(300000);
  const [months, setMonths] = useState(24);

  useEffect(() => {
    if (!id) return;
    getCase(id).then(setCaseData).catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const handleAnalyze = async () => {
    if (!id) return;
    setAnalyzing(true);
    try {
      const result = await analyzeSettlement({
        case_id: id, estimated_defense_cost: defenseCost,
        estimated_plaintiff_cost: plaintiffCost, time_to_trial_months: months, discount_rate: 0.05,
      });
      setAnalysis(result);
    } catch (err) { console.error(err); }
    finally { setAnalyzing(false); }
  };

  const scenarioData = analysis?.scenarios?.map((s: any) => ({
    name: s.name, total_cost: s.total_cost, risk_level: s.risk_level,
  })) || [];

  const COLORS = ['#10b981', '#f59e0b', '#3b82f6', '#ef4444'];

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Settlement Analysis</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl shadow p-4 mb-6 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Defense Costs ($)</label>
          <input type="number" value={defenseCost} onChange={e => setDefenseCost(Number(e.target.value))}
            className="px-3 py-2 border rounded-lg w-36 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Plaintiff Costs ($)</label>
          <input type="number" value={plaintiffCost} onChange={e => setPlaintiffCost(Number(e.target.value))}
            className="px-3 py-2 border rounded-lg w-36 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Months to Trial</label>
          <input type="number" min={1} value={months} onChange={e => setMonths(Number(e.target.value))}
            className="px-3 py-2 border rounded-lg w-24 text-sm" />
        </div>
        <button onClick={handleAnalyze} disabled={analyzing}
          className="px-4 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 disabled:opacity-50 text-sm font-medium">
          {analyzing ? 'Analyzing...' : 'Run Settlement Analysis'}
        </button>
      </div>

      {analysis && (
        <>
          {/* BATNA / ZOPA visualization */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div className="bg-white rounded-xl shadow p-5">
              <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">Defendant BATNA</h3>
              <div className="text-2xl font-bold text-blue-600">{fmt(analysis.defendant_batna)}</div>
              <p className="text-xs text-gray-500 mt-1">Maximum rational payment</p>
            </div>
            <div className="bg-white rounded-xl shadow p-5">
              <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">Plaintiff BATNA</h3>
              <div className="text-2xl font-bold text-red-600">{fmt(analysis.plaintiff_batna)}</div>
              <p className="text-xs text-gray-500 mt-1">Minimum acceptable settlement</p>
            </div>
            <div className="bg-white rounded-xl shadow p-5">
              <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">Nash Point</h3>
              <div className="text-2xl font-bold text-green-600">{fmt(analysis.nash_point)}</div>
              <p className="text-xs text-gray-500 mt-1">Fair split based on bargaining power</p>
            </div>
          </div>

          {/* ZOPA bar */}
          <div className="bg-white rounded-xl shadow p-5 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Zone of Possible Agreement (ZOPA)</h3>
            {analysis.zopa_exists ? (
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-green-600 font-medium text-sm">ZOPA exists</span>
                  <span className="text-sm text-gray-500">({fmt(analysis.zopa_low)} - {fmt(analysis.zopa_high)})</span>
                </div>
                <div className="relative h-8 bg-gray-100 rounded-full overflow-hidden">
                  <div className="absolute h-full bg-green-200 rounded-full"
                    style={{ left: '10%', width: '80%' }} />
                  <div className="absolute h-full bg-green-400 rounded-full"
                    style={{
                      left: `${10 + (analysis.recommended_range_low - analysis.zopa_low) / (analysis.zopa_high - analysis.zopa_low) * 80}%`,
                      width: `${(analysis.recommended_range_high - analysis.recommended_range_low) / (analysis.zopa_high - analysis.zopa_low) * 80}%`
                    }} />
                </div>
                <div className="flex justify-between mt-1 text-xs text-gray-500">
                  <span>{fmt(analysis.zopa_low)}</span>
                  <span className="font-medium text-green-700">Recommended: {fmt(analysis.recommended_range_low)} - {fmt(analysis.recommended_range_high)}</span>
                  <span>{fmt(analysis.zopa_high)}</span>
                </div>
              </div>
            ) : (
              <div className="text-red-600 text-sm font-medium">No ZOPA: parties are too far apart for productive settlement discussions.</div>
            )}
          </div>

          {/* Scenario comparison */}
          {scenarioData.length > 0 && (
            <div className="bg-white rounded-xl shadow p-6 mb-6">
              <h3 className="text-sm font-semibold text-gray-700 mb-4">Strategy Comparison</h3>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={scenarioData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" tickFormatter={fmt} />
                  <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(v: number) => fmt(v)} />
                  <Bar dataKey="total_cost" name="Total Cost">
                    {scenarioData.map((_: any, i: number) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Recommendation */}
          {analysis.recommendation && (
            <div className="bg-blue-50 border border-blue-200 rounded-xl p-5 mb-6">
              <h3 className="text-sm font-semibold text-blue-800 mb-2">Recommendation</h3>
              <p className="text-sm text-blue-700">{analysis.recommendation}</p>
              <div className="mt-2 text-xs text-blue-600">Confidence: {(analysis.confidence * 100).toFixed(0)}%</div>
            </div>
          )}
        </>
      )}

      <div className="flex gap-3 text-sm">
        <Link to={`/cases/${id}/risk`} className="px-4 py-2 bg-red-100 text-red-700 rounded-lg hover:bg-red-200">Risk Scorecard</Link>
        <Link to={`/cases/${id}/reserves`} className="px-4 py-2 bg-blue-100 text-blue-700 rounded-lg hover:bg-blue-200">Reserves</Link>
      </div>
    </div>
  );
}
