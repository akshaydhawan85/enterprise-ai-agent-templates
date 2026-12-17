import React, { useState, useEffect } from 'react';
import { signalsApi, analyticsApi } from '../api';
import { Signal } from '../types';

export default function SignalDashboard() {
  const [signals, setSignals] = useState<Signal[]>([]);
  const [loading, setLoading] = useState(true);
  const [drugName, setDrugName] = useState('');
  const [eventPt, setEventPt] = useState('');
  const [detectLoading, setDetectLoading] = useState(false);
  const [dispResult, setDispResult] = useState<Record<string, unknown> | null>(null);
  const [selectedSignal, setSelectedSignal] = useState<Signal | null>(null);
  const [evaluationNotes, setEvaluationNotes] = useState('');
  const [evaluationStatus, setEvaluationStatus] = useState('confirmed');

  useEffect(() => { loadSignals(); }, []);

  const loadSignals = async () => {
    setLoading(true);
    try {
      const res = await signalsApi.list();
      setSignals(res.data.signals || []);
    } catch { setSignals([]); }
    setLoading(false);
  };

  const runDetection = async () => {
    if (!drugName) return;
    setDetectLoading(true);
    try {
      const res = await signalsApi.detect({ drug_name: drugName, event_pt: eventPt || undefined });
      if (res.data) {
        loadSignals();
      }
    } catch (err) { console.error(err); }
    setDetectLoading(false);
  };

  const runDisproportionality = async () => {
    if (!drugName) return;
    try {
      const res = await analyticsApi.disproportionality(drugName, eventPt || undefined);
      setDispResult(res.data);
    } catch (err) { console.error(err); }
  };

  const evaluateSignal = async () => {
    if (!selectedSignal) return;
    try {
      await signalsApi.evaluate(selectedSignal.id, {
        status: evaluationStatus,
        notes: evaluationNotes,
      });
      setSelectedSignal(null);
      setEvaluationNotes('');
      loadSignals();
    } catch (err) { console.error(err); }
  };

  const priorityColors: Record<string, string> = {
    critical: 'bg-red-100 text-red-800 border-red-300',
    high: 'bg-orange-100 text-orange-800 border-orange-300',
    medium: 'bg-yellow-100 text-yellow-800 border-yellow-300',
    low: 'bg-green-100 text-green-800 border-green-300',
  };

  const statusColors: Record<string, string> = {
    new: 'bg-blue-100 text-blue-800',
    under_review: 'bg-purple-100 text-purple-800',
    confirmed: 'bg-red-100 text-red-800',
    refuted: 'bg-gray-100 text-gray-800',
    closed: 'bg-green-100 text-green-800',
  };

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Signal Detection & Management</h2>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-gray-800">{signals.length}</div>
          <div className="text-sm text-gray-500">Total Signals</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-red-600">{signals.filter(s => s.priority === 'critical').length}</div>
          <div className="text-sm text-gray-500">Critical</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-blue-600">{signals.filter(s => s.status === 'new').length}</div>
          <div className="text-sm text-gray-500">New Signals</div>
        </div>
        <div className="bg-white rounded-xl shadow-sm border p-4">
          <div className="text-2xl font-bold text-purple-600">{signals.filter(s => s.status === 'under_review').length}</div>
          <div className="text-sm text-gray-500">Under Review</div>
        </div>
      </div>

      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">Run Signal Detection</h3>
        <div className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700 mb-1">Drug Name</label>
            <input type="text" value={drugName} onChange={(e) => setDrugName(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg" placeholder="e.g. sertraline" />
          </div>
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700 mb-1">Event PT (optional)</label>
            <input type="text" value={eventPt} onChange={(e) => setEventPt(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg" placeholder="e.g. Hyponatraemia" />
          </div>
          <button onClick={runDetection} disabled={!drugName || detectLoading}
            className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 disabled:opacity-50 font-medium whitespace-nowrap">
            {detectLoading ? 'Detecting...' : 'Detect Signals'}
          </button>
          <button onClick={runDisproportionality} disabled={!drugName}
            className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 font-medium whitespace-nowrap">
            Disproportionality
          </button>
        </div>
      </div>

      {dispResult && (
        <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-semibold text-gray-800">Disproportionality Analysis</h3>
            <button onClick={() => setDispResult(null)} className="text-gray-400 hover:text-gray-600">&times;</button>
          </div>
          <div className="grid grid-cols-4 gap-4">
            {dispResult.prr !== undefined && (
              <div className="p-3 bg-blue-50 rounded-lg">
                <div className="text-xs text-blue-600 font-medium">PRR</div>
                <div className="text-xl font-bold text-blue-800">{(dispResult.prr as number).toFixed(2)}</div>
                <div className="text-xs text-blue-500">Chi-sq: {((dispResult.chi_squared as number) || 0).toFixed(2)}</div>
              </div>
            )}
            {dispResult.ror !== undefined && (
              <div className="p-3 bg-green-50 rounded-lg">
                <div className="text-xs text-green-600 font-medium">ROR</div>
                <div className="text-xl font-bold text-green-800">{(dispResult.ror as number).toFixed(2)}</div>
                <div className="text-xs text-green-500">
                  CI: [{((dispResult.ror_ci_lower as number) || 0).toFixed(2)}, {((dispResult.ror_ci_upper as number) || 0).toFixed(2)}]
                </div>
              </div>
            )}
            {dispResult.ic !== undefined && (
              <div className="p-3 bg-purple-50 rounded-lg">
                <div className="text-xs text-purple-600 font-medium">IC (BCPNN)</div>
                <div className="text-xl font-bold text-purple-800">{(dispResult.ic as number).toFixed(2)}</div>
                <div className="text-xs text-purple-500">IC025: {((dispResult.ic025 as number) || 0).toFixed(2)}</div>
              </div>
            )}
            {dispResult.ebgm !== undefined && (
              <div className="p-3 bg-orange-50 rounded-lg">
                <div className="text-xs text-orange-600 font-medium">EBGM (MGPS)</div>
                <div className="text-xl font-bold text-orange-800">{(dispResult.ebgm as number).toFixed(2)}</div>
                <div className="text-xs text-orange-500">EB05: {((dispResult.eb05 as number) || 0).toFixed(2)}</div>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="px-4 py-3 text-left font-medium">Drug - Event</th>
              <th className="px-4 py-3 text-left font-medium">Status</th>
              <th className="px-4 py-3 text-left font-medium">Priority</th>
              <th className="px-4 py-3 text-left font-medium">PRR</th>
              <th className="px-4 py-3 text-left font-medium">ROR</th>
              <th className="px-4 py-3 text-left font-medium">IC</th>
              <th className="px-4 py-3 text-left font-medium">EBGM</th>
              <th className="px-4 py-3 text-left font-medium">Cases</th>
              <th className="px-4 py-3 text-left font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {loading ? (
              <tr><td colSpan={9} className="px-4 py-8 text-center text-gray-400">Loading signals...</td></tr>
            ) : signals.length === 0 ? (
              <tr><td colSpan={9} className="px-4 py-8 text-center text-gray-400">No signals detected. Run signal detection above.</td></tr>
            ) : signals.map((s) => (
              <tr key={s.id} className="hover:bg-gray-50">
                <td className="px-4 py-3">
                  <div className="font-medium text-gray-800">{s.drug_name}</div>
                  <div className="text-xs text-gray-500">{s.event_pt}</div>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[s.status] || 'bg-gray-100'}`}>
                    {s.status.replace('_', ' ')}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded text-xs font-medium border ${priorityColors[s.priority] || ''}`}>
                    {s.priority}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-xs">{s.prr?.toFixed(2) || '-'}</td>
                <td className="px-4 py-3 font-mono text-xs">{s.ror?.toFixed(2) || '-'}</td>
                <td className="px-4 py-3 font-mono text-xs">{s.ic?.toFixed(2) || '-'}</td>
                <td className="px-4 py-3 font-mono text-xs">{s.ebgm?.toFixed(2) || '-'}</td>
                <td className="px-4 py-3 text-xs">{s.case_count || '-'}</td>
                <td className="px-4 py-3">
                  <button onClick={() => { setSelectedSignal(s); setEvaluationNotes(''); }}
                    className="text-xs text-pv-600 hover:text-pv-700 font-medium">
                    Evaluate
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedSignal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-lg">
            <h3 className="text-lg font-semibold mb-4">
              Evaluate Signal: {selectedSignal.drug_name} - {selectedSignal.event_pt}
            </h3>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Evaluation Status</label>
                <select value={evaluationStatus} onChange={(e) => setEvaluationStatus(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg">
                  <option value="confirmed">Confirmed Signal</option>
                  <option value="refuted">Refuted</option>
                  <option value="under_review">Keep Under Review</option>
                  <option value="closed">Close</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
                <textarea value={evaluationNotes} onChange={(e) => setEvaluationNotes(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg h-24" placeholder="Evaluation rationale..." />
              </div>
              <div className="flex gap-3 justify-end">
                <button onClick={() => setSelectedSignal(null)}
                  className="px-4 py-2 bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300">Cancel</button>
                <button onClick={evaluateSignal}
                  className="px-4 py-2 bg-pv-600 text-white rounded-lg hover:bg-pv-700 font-medium">Save Evaluation</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
