import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { getCase, estimateDamages, getDamagesAnalyses } from '../api';
import { Case, DamagesAnalysis } from '../types';

const fmt = (n: number) => {
  if (n >= 1_000_000_000) return `$${(n / 1_000_000_000).toFixed(1)}B`;
  if (n >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `$${(n / 1_000).toFixed(0)}K`;
  return `$${n.toFixed(0)}`;
};

export default function DamagesCalculator() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [analyses, setAnalyses] = useState<DamagesAnalysis[]>([]);
  const [loading, setLoading] = useState(true);
  const [estimating, setEstimating] = useState(false);
  const [numPlaintiffs, setNumPlaintiffs] = useState(1);
  const [claimedAmount, setClaimedAmount] = useState(0);

  useEffect(() => {
    if (!id) return;
    Promise.all([getCase(id), getDamagesAnalyses(id)])
      .then(([c, a]) => { setCaseData(c); setAnalyses(a); setClaimedAmount(c.claimed_damages || 1000000); })
      .catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const handleEstimate = async () => {
    if (!id) return;
    setEstimating(true);
    try {
      const result = await estimateDamages({
        case_id: id, claimed_amount: claimedAmount,
        claim_types: caseData?.claim_types || [], num_plaintiffs: numPlaintiffs,
        jurisdiction_state: caseData?.jurisdiction_state,
      });
      setAnalyses(prev => [result, ...prev]);
    } catch (err) { console.error(err); }
    finally { setEstimating(false); }
  };

  const latest = analyses[0];

  const chartData = latest ? [
    { name: 'Compensatory', low: latest.compensatory_low, mid: latest.compensatory_mid, high: latest.compensatory_high },
    { name: 'Punitive', low: latest.punitive_low, mid: latest.punitive_mid, high: latest.punitive_high },
    { name: 'Statutory', low: latest.statutory_low, mid: latest.statutory_mid, high: latest.statutory_high },
    { name: 'Total', low: latest.total_low, mid: latest.total_mid, high: latest.total_high },
  ] : [];

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Damages Calculator</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl shadow p-4 mb-6 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Claimed Amount ($)</label>
          <input type="number" value={claimedAmount} onChange={e => setClaimedAmount(Number(e.target.value))}
            className="px-3 py-2 border rounded-lg w-40 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Plaintiffs</label>
          <input type="number" min={1} value={numPlaintiffs} onChange={e => setNumPlaintiffs(Number(e.target.value))}
            className="px-3 py-2 border rounded-lg w-24 text-sm" />
        </div>
        <button onClick={handleEstimate} disabled={estimating}
          className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 text-sm font-medium">
          {estimating ? 'Estimating...' : 'Estimate Damages'}
        </button>
      </div>

      {latest && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Expected Value</div>
              <div className="text-xl font-bold text-blue-600">{fmt(latest.expected_value)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Low Estimate</div>
              <div className="text-xl font-bold text-green-600">{fmt(latest.total_low)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Mid Estimate</div>
              <div className="text-xl font-bold text-yellow-600">{fmt(latest.total_mid)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">High Estimate</div>
              <div className="text-xl font-bold text-red-600">{fmt(latest.total_high)}</div>
            </div>
          </div>

          {/* Chart */}
          <div className="bg-white rounded-xl shadow p-6 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-4">Damages Range by Category</h3>
            <ResponsiveContainer width="100%" height={350}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis tickFormatter={fmt} />
                <Tooltip formatter={(v: number) => fmt(v)} />
                <Legend />
                <Bar dataKey="low" fill="#10b981" name="Low (25th)" />
                <Bar dataKey="mid" fill="#f59e0b" name="Mid (50th)" />
                <Bar dataKey="high" fill="#ef4444" name="High (75th)" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Components detail */}
          <div className="bg-white rounded-xl shadow p-6 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Damages Components</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left">
                    <th className="py-2 font-medium text-gray-600">Category</th>
                    <th className="py-2 font-medium text-gray-600">Description</th>
                    <th className="py-2 font-medium text-gray-600 text-right">Low</th>
                    <th className="py-2 font-medium text-gray-600 text-right">Mid</th>
                    <th className="py-2 font-medium text-gray-600 text-right">High</th>
                  </tr>
                </thead>
                <tbody>
                  {latest.components.map((c, i) => (
                    <tr key={i} className="border-b border-gray-100">
                      <td className="py-2 capitalize">{c.category}</td>
                      <td className="py-2 text-gray-600">{c.description}</td>
                      <td className="py-2 text-right">{fmt(c.low)}</td>
                      <td className="py-2 text-right">{fmt(c.mid)}</td>
                      <td className="py-2 text-right">{fmt(c.high)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Assumptions */}
          {latest.assumptions.length > 0 && (
            <div className="bg-white rounded-xl shadow p-6 mb-6">
              <h3 className="text-sm font-semibold text-gray-700 mb-2">Assumptions</h3>
              <ul className="list-disc pl-5 space-y-1 text-sm text-gray-600">
                {latest.assumptions.map((a, i) => <li key={i}>{a}</li>)}
              </ul>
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
