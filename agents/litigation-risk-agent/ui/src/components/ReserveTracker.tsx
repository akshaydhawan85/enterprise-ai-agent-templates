import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getCase, createReserve } from '../api';
import { Case } from '../types';

const fmt = (n: number) => n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(2)}M` : n >= 1_000 ? `$${(n / 1_000).toFixed(0)}K` : `$${n.toFixed(0)}`;

export default function ReserveTracker() {
  const { id } = useParams<{ id: string }>();
  const [caseData, setCaseData] = useState<Case | null>(null);
  const [reserve, setReserve] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [quarter, setQuarter] = useState('2024Q4');
  const [standard, setStandard] = useState('ASC 450');

  useEffect(() => {
    if (!id) return;
    getCase(id).then(setCaseData).catch(console.error).finally(() => setLoading(false));
  }, [id]);

  const handleCreate = async () => {
    if (!id) return;
    setCreating(true);
    try {
      const result = await createReserve({ case_id: id, quarter, accounting_standard: standard });
      setReserve(result);
    } catch (err: any) {
      alert(err.response?.data?.error || 'Failed to create reserve. Run damages estimation first.');
    } finally { setCreating(false); }
  };

  if (loading) return <div className="text-center py-12 text-gray-500">Loading...</div>;
  if (!caseData) return <div className="text-center py-12 text-red-500">Case not found</div>;

  const statusColor = (status: string) => {
    if (status === 'probable') return 'text-red-700 bg-red-50 border-red-200';
    if (status === 'reasonably_possible') return 'text-yellow-700 bg-yellow-50 border-yellow-200';
    return 'text-green-700 bg-green-50 border-green-200';
  };

  return (
    <div>
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl font-bold">Reserve Tracker</h1>
        <span className="text-sm text-gray-500">{caseData.case_number}: {caseData.title}</span>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl shadow p-4 mb-6 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Quarter</label>
          <input type="text" value={quarter} onChange={e => setQuarter(e.target.value)} placeholder="2024Q4"
            className="px-3 py-2 border rounded-lg w-28 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Standard</label>
          <select value={standard} onChange={e => setStandard(e.target.value)} className="px-3 py-2 border rounded-lg text-sm">
            <option value="ASC 450">ASC 450 (US GAAP)</option>
            <option value="IAS 37">IAS 37 (IFRS)</option>
          </select>
        </div>
        <button onClick={handleCreate} disabled={creating}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 text-sm font-medium">
          {creating ? 'Calculating...' : 'Calculate Reserve'}
        </button>
      </div>

      {reserve && (
        <>
          {/* Classification */}
          <div className={`border rounded-xl p-5 mb-6 ${statusColor(reserve.reserve_status)}`}>
            <div className="flex items-center gap-3 mb-2">
              <h3 className="text-lg font-bold capitalize">{reserve.reserve_status.replace('_', ' ')}</h3>
              <span className="text-sm">({reserve.accounting_standard})</span>
            </div>
            <p className="text-sm">
              Probability of loss: {(reserve.probability_of_loss * 100).toFixed(0)}%
              {reserve.reserve_status === 'probable' && ' - Accrual required'}
              {reserve.reserve_status === 'reasonably_possible' && ' - Disclosure required, no accrual'}
              {reserve.reserve_status === 'remote' && ' - No action required'}
            </p>
          </div>

          {/* Reserve amounts */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Accrued Amount</div>
              <div className="text-xl font-bold text-blue-600">{fmt(reserve.accrued_amount)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Low Estimate</div>
              <div className="text-xl font-bold text-green-600">{fmt(reserve.reserve_low)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">Mid Estimate</div>
              <div className="text-xl font-bold text-yellow-600">{fmt(reserve.reserve_mid)}</div>
            </div>
            <div className="bg-white rounded-xl shadow p-4 text-center">
              <div className="text-xs text-gray-500 mb-1">High Estimate</div>
              <div className="text-xl font-bold text-red-600">{fmt(reserve.reserve_high)}</div>
            </div>
          </div>

          {/* Components */}
          <div className="bg-white rounded-xl shadow p-6 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Reserve Components</h3>
            <div className="grid grid-cols-3 gap-4">
              <div className="p-3 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-500">Damages</div>
                <div className="text-lg font-bold">{fmt(reserve.damages_component)}</div>
              </div>
              <div className="p-3 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-500">Defense Costs</div>
                <div className="text-lg font-bold">{fmt(reserve.defense_cost_component)}</div>
              </div>
              <div className="p-3 bg-gray-50 rounded-lg">
                <div className="text-xs text-gray-500">Interest</div>
                <div className="text-lg font-bold">{fmt(reserve.interest_component)}</div>
              </div>
            </div>
          </div>

          {/* Quarterly change */}
          <div className="bg-white rounded-xl shadow p-6 mb-6">
            <h3 className="text-sm font-semibold text-gray-700 mb-2">Quarterly Change</h3>
            <div className="flex items-center gap-4">
              <div className={`text-lg font-bold ${reserve.change_amount >= 0 ? 'text-red-600' : 'text-green-600'}`}>
                {reserve.change_amount >= 0 ? '+' : ''}{fmt(reserve.change_amount)}
              </div>
              <div className="text-sm text-gray-600">from prior quarter ({fmt(reserve.prior_reserve)})</div>
            </div>
            {reserve.change_reason && <p className="text-sm text-gray-500 mt-1">{reserve.change_reason}</p>}
          </div>

          {/* Disclosure text */}
          {reserve.disclosure_required && reserve.disclosure_text && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-5 mb-6">
              <h3 className="text-sm font-semibold text-amber-800 mb-2">Financial Statement Disclosure</h3>
              <p className="text-sm text-amber-700 italic">{reserve.disclosure_text}</p>
            </div>
          )}
        </>
      )}

      <div className="flex gap-3 text-sm">
        <Link to={`/cases/${id}/risk`} className="px-4 py-2 bg-red-100 text-red-700 rounded-lg hover:bg-red-200">Risk Scorecard</Link>
        <Link to={`/cases/${id}/damages`} className="px-4 py-2 bg-purple-100 text-purple-700 rounded-lg hover:bg-purple-200">Damages</Link>
      </div>
    </div>
  );
}
