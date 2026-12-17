import { useCallback, useEffect, useState } from 'react';
import api from '../api';
import type { AuditEntry } from '../types';

const ACTION_COLORS: Record<string, string> = {
  encounter_created: 'bg-blue-100 text-blue-700',
  coding_started: 'bg-yellow-100 text-yellow-700',
  coding_completed: 'bg-green-100 text-green-700',
  code_added: 'bg-blue-50 text-blue-600',
  code_removed: 'bg-red-50 text-red-600',
  code_modified: 'bg-orange-50 text-orange-600',
  review_submitted: 'bg-purple-100 text-purple-700',
  review_approved: 'bg-green-50 text-green-700',
  review_rejected: 'bg-red-100 text-red-700',
  drg_assigned: 'bg-indigo-100 text-indigo-700',
  cdi_query_sent: 'bg-yellow-50 text-yellow-600',
  compliance_check: 'bg-gray-100 text-gray-700',
};

export default function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [chainValid, setChainValid] = useState<boolean | null>(null);
  const [actionFilter, setActionFilter] = useState('');

  const fetchEntries = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = { limit: '100' };
      if (actionFilter) params.action = actionFilter;
      const res = await api.get('/audit/entries', { params });
      setEntries(res.data);
    } catch { /* empty */ } finally { setLoading(false); }
  }, [actionFilter]);

  const verifyChain = async () => {
    try {
      const res = await api.get('/audit/verify-chain');
      setChainValid(res.data.valid);
    } catch { setChainValid(false); }
  };

  useEffect(() => { fetchEntries(); }, [fetchEntries]);

  const actions = ['encounter_created', 'coding_started', 'coding_completed', 'review_submitted', 'review_approved', 'review_rejected'];

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
        <div>
          <h2 className="font-semibold text-gray-800">Immutable Audit Trail</h2>
          <p className="text-sm text-gray-500">Hash-chained audit entries for compliance</p>
        </div>
        <div className="flex items-center gap-3">
          <select value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm">
            <option value="">All actions</option>
            {actions.map((a) => <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>)}
          </select>
          <button onClick={verifyChain} className="px-4 py-1.5 bg-primary-600 text-white rounded-lg text-sm hover:bg-primary-700">
            Verify Chain
          </button>
          {chainValid !== null && (
            <span className={`text-sm font-medium ${chainValid ? 'text-success-700' : 'text-danger-700'}`}>
              {chainValid ? 'Chain Valid' : 'Chain Broken!'}
            </span>
          )}
        </div>
      </div>

      {loading ? (
        <div className="p-8 text-center text-gray-500">Loading audit entries...</div>
      ) : entries.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center text-gray-500">
          No audit entries found.
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200">
          <div className="divide-y divide-gray-100">
            {entries.map((entry) => (
              <div key={entry.id} className="px-6 py-3 hover:bg-gray-50">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${ACTION_COLORS[entry.action] || 'bg-gray-100 text-gray-600'}`}>
                      {entry.action.replace(/_/g, ' ')}
                    </span>
                    {entry.encounter_id && (
                      <span className="text-xs text-gray-400 font-mono">Enc: {entry.encounter_id.slice(0, 8)}...</span>
                    )}
                  </div>
                  <span className="text-xs text-gray-400">{new Date(entry.created_at).toLocaleString()}</span>
                </div>
                {entry.details && (
                  <pre className="mt-1 text-xs text-gray-500 font-mono truncate max-w-2xl">
                    {JSON.stringify(entry.details)}
                  </pre>
                )}
                <div className="mt-1 text-xs text-gray-300 font-mono truncate">
                  Hash: {entry.entry_hash.slice(0, 24)}...
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
