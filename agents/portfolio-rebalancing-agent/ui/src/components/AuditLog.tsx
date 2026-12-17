import React, { useEffect, useState } from 'react';
import { queryAuditLogs } from '../api';
import type { AuditLogEntry } from '../types';
import { format } from 'date-fns';

export default function AuditLog() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState({ resource_type: '', action: '' });

  useEffect(() => {
    setLoading(true);
    const params: Record<string, string | number> = { limit: 100 };
    if (filter.resource_type) params.resource_type = filter.resource_type;
    if (filter.action) params.action = filter.action;
    queryAuditLogs(params)
      .then((res) => setLogs(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [filter]);

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Audit Log</h2>

      {/* Filters */}
      <div className="flex gap-4">
        <select
          className="border rounded px-3 py-1.5 text-sm"
          value={filter.resource_type}
          onChange={(e) => setFilter((f) => ({ ...f, resource_type: e.target.value }))}
        >
          <option value="">All Resources</option>
          <option value="portfolio">Portfolio</option>
          <option value="proposal">Proposal</option>
          <option value="compliance">Compliance</option>
          <option value="transaction">Transaction</option>
        </select>
        <select
          className="border rounded px-3 py-1.5 text-sm"
          value={filter.action}
          onChange={(e) => setFilter((f) => ({ ...f, action: e.target.value }))}
        >
          <option value="">All Actions</option>
          <option value="create">Create</option>
          <option value="update">Update</option>
          <option value="delete">Delete</option>
          <option value="approve">Approve</option>
          <option value="execute">Execute</option>
          <option value="compliance_check">Compliance Check</option>
        </select>
      </div>

      {loading ? (
        <div className="text-center py-10 text-gray-400">Loading...</div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
              <tr>
                <th className="px-4 py-3 text-left">Timestamp</th>
                <th className="px-4 py-3 text-left">User</th>
                <th className="px-4 py-3 text-left">Action</th>
                <th className="px-4 py-3 text-left">Resource</th>
                <th className="px-4 py-3 text-left">Resource ID</th>
                <th className="px-4 py-3 text-left">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-gray-50">
                  <td className="px-4 py-2 text-gray-500 text-xs font-mono">
                    {format(new Date(log.timestamp), 'yyyy-MM-dd HH:mm:ss')}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">{log.user_id.slice(0, 8)}...</td>
                  <td className="px-4 py-2">
                    <span className="px-2 py-0.5 bg-blue-100 text-blue-700 rounded text-xs">{log.action}</span>
                  </td>
                  <td className="px-4 py-2">{log.resource_type}</td>
                  <td className="px-4 py-2 font-mono text-xs">{log.resource_id.slice(0, 8)}...</td>
                  <td className="px-4 py-2 text-gray-500 text-xs max-w-[300px] truncate">
                    {log.details ? JSON.stringify(log.details) : '-'}
                  </td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-gray-400">
                    No audit log entries found
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
