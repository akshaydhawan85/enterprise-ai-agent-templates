import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api';
import type { ReviewItem } from '../types';

export default function ReviewQueue() {
  const navigate = useNavigate();
  const [queue, setQueue] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [priorityFilter, setPriorityFilter] = useState<string>('');

  const fetchQueue = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (priorityFilter) params.priority = priorityFilter;
      const res = await api.get('/reviews/queue', { params });
      setQueue(res.data);
    } catch { /* empty */ } finally { setLoading(false); }
  }, [priorityFilter]);

  useEffect(() => { fetchQueue(); }, [fetchQueue]);

  const handleApprove = async (encounterId: string) => {
    try {
      await api.post('/reviews/', { encounter_id: encounterId, decision: 'approved', comments: 'Auto-approved from review queue' });
      fetchQueue();
    } catch { alert('Failed to approve'); }
  };

  const handleReject = async (encounterId: string) => {
    const reason = prompt('Rejection reason:');
    if (!reason) return;
    try {
      await api.post('/reviews/', { encounter_id: encounterId, decision: 'rejected', comments: reason });
      fetchQueue();
    } catch { alert('Failed to reject'); }
  };

  const priorityColor = (p: string) => p === 'high' ? 'bg-danger-50 text-danger-700' : p === 'medium' ? 'bg-warning-50 text-warning-700' : 'bg-success-50 text-success-700';

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <h2 className="font-semibold text-gray-800">Review Queue</h2>
          <span className="text-sm text-gray-500">{queue.length} items</span>
        </div>
        <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}
          className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm">
          <option value="">All priorities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>

      {loading ? (
        <div className="p-8 text-center text-gray-500">Loading review queue...</div>
      ) : queue.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <svg className="mx-auto h-12 w-12 text-success-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <p className="mt-4 text-lg font-medium text-gray-700">Queue is empty</p>
          <p className="text-sm text-gray-500">All coded encounters have been reviewed.</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 divide-y divide-gray-100">
          {queue.map((item) => (
            <div key={item.encounter_id} className="p-4 hover:bg-gray-50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-bold ${priorityColor(item.priority)}`}>{item.priority}</span>
                  <div>
                    <div className="font-medium text-gray-800">{item.patient_name}</div>
                    <div className="text-xs text-gray-500">
                      {item.encounter_number} | <span className="capitalize">{item.encounter_type}</span> | {new Date(item.service_date).toLocaleDateString()}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  <div className="text-right text-sm">
                    <div>Confidence: <span className="font-medium">{(item.ai_confidence * 100).toFixed(0)}%</span></div>
                    <div className="text-xs text-gray-500">{item.code_count} codes | DRG: {item.drg_code ?? 'N/A'}</div>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={() => navigate(`/coding/${item.encounter_id}`)} className="px-3 py-1.5 text-xs border border-gray-300 rounded-lg hover:bg-gray-50">Review</button>
                    <button onClick={() => handleApprove(item.encounter_id)} className="px-3 py-1.5 text-xs bg-success-500 text-white rounded-lg hover:bg-success-700">Approve</button>
                    <button onClick={() => handleReject(item.encounter_id)} className="px-3 py-1.5 text-xs bg-danger-500 text-white rounded-lg hover:bg-danger-700">Reject</button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
