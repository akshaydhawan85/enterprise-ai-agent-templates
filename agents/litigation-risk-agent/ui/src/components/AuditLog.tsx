import React, { useState, useEffect } from 'react';
import { listAudit } from '../api';
import { AuditEntry } from '../types';

export default function AuditLog() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [actionFilter, setActionFilter] = useState('');
  const [resourceFilter, setResourceFilter] = useState('');

  useEffect(() => {
    setLoading(true);
    const params: Record<string, any> = { page, page_size: 25 };
    if (actionFilter) params.action = actionFilter;
    if (resourceFilter) params.resource_type = resourceFilter;
    listAudit(params)
      .then(data => { setEntries(data.entries || []); setTotal(data.total || 0); })
      .catch(console.error).finally(() => setLoading(false));
  }, [page, actionFilter, resourceFilter]);

  const actionColor = (action: string) => {
    const colors: Record<string, string> = {
      create: 'bg-green-100 text-green-700', update: 'bg-blue-100 text-blue-700',
      delete: 'bg-red-100 text-red-700', assess: 'bg-purple-100 text-purple-700',
      analyze: 'bg-yellow-100 text-yellow-700', read: 'bg-gray-100 text-gray-700',
    };
    return colors[action] || 'bg-gray-100 text-gray-700';
  };

  const totalPages = Math.ceil(total / 25);

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Audit Log</h1>

      {/* Filters */}
      <div className="bg-white rounded-xl shadow p-4 mb-6 flex flex-wrap gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Action</label>
          <select value={actionFilter} onChange={e => { setActionFilter(e.target.value); setPage(1); }}
            className="px-3 py-2 border rounded-lg text-sm">
            <option value="">All Actions</option>
            <option value="create">Create</option>
            <option value="update">Update</option>
            <option value="delete">Delete</option>
            <option value="assess">Assess</option>
            <option value="analyze">Analyze</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Resource Type</label>
          <select value={resourceFilter} onChange={e => { setResourceFilter(e.target.value); setPage(1); }}
            className="px-3 py-2 border rounded-lg text-sm">
            <option value="">All Resources</option>
            <option value="case">Cases</option>
            <option value="risk_assessment">Risk Assessments</option>
            <option value="damages_analysis">Damages Analyses</option>
            <option value="reserve">Reserves</option>
          </select>
        </div>
        <div className="flex items-end">
          <span className="text-sm text-gray-500">{total} total entries</span>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl shadow overflow-hidden">
        {loading ? (
          <div className="text-center py-12 text-gray-500">Loading...</div>
        ) : entries.length === 0 ? (
          <div className="text-center py-12 text-gray-400">No audit entries found</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b text-left">
                <th className="py-3 px-4 font-medium text-gray-600">Timestamp</th>
                <th className="py-3 px-4 font-medium text-gray-600">User</th>
                <th className="py-3 px-4 font-medium text-gray-600">Action</th>
                <th className="py-3 px-4 font-medium text-gray-600">Resource</th>
                <th className="py-3 px-4 font-medium text-gray-600">Details</th>
              </tr>
            </thead>
            <tbody>
              {entries.map(entry => (
                <tr key={entry.id} className="border-b border-gray-100 hover:bg-gray-50">
                  <td className="py-2 px-4 text-gray-500 text-xs whitespace-nowrap">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="py-2 px-4 font-medium">{entry.user_id}</td>
                  <td className="py-2 px-4">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${actionColor(entry.action)}`}>
                      {entry.action}
                    </span>
                  </td>
                  <td className="py-2 px-4">
                    <span className="text-gray-700">{entry.resource_type}</span>
                    {entry.resource_id && <span className="text-gray-400 text-xs ml-1">({entry.resource_id.slice(0, 8)}...)</span>}
                  </td>
                  <td className="py-2 px-4 text-xs text-gray-500 max-w-xs truncate">
                    {JSON.stringify(entry.details)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t bg-gray-50">
            <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}
              className="px-3 py-1 text-sm bg-white border rounded hover:bg-gray-100 disabled:opacity-50">
              Previous
            </button>
            <span className="text-sm text-gray-600">Page {page} of {totalPages}</span>
            <button onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages}
              className="px-3 py-1 text-sm bg-white border rounded hover:bg-gray-100 disabled:opacity-50">
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
