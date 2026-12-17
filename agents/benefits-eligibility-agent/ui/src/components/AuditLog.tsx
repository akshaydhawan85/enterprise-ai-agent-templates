import React from 'react';

const SAMPLE_LOGS = [
  { id: '1', action: 'create_application', resource_type: 'application', resource_id: 'APP-001', details: '{"programs": ["SNAP", "Medicaid", "TANF"]}', timestamp: '2024-10-15T14:23:00Z', user: 'jsmith' },
  { id: '2', action: 'eligibility_determination', resource_type: 'application', resource_id: 'APP-001', details: '{"program": "SNAP", "is_eligible": true}', timestamp: '2024-10-15T14:25:00Z', user: 'jsmith' },
  { id: '3', action: 'eligibility_determination', resource_type: 'application', resource_id: 'APP-001', details: '{"program": "Medicaid", "is_eligible": true}', timestamp: '2024-10-15T14:25:01Z', user: 'jsmith' },
  { id: '4', action: 'eligibility_determination', resource_type: 'application', resource_id: 'APP-001', details: '{"program": "TANF", "is_eligible": true}', timestamp: '2024-10-15T14:25:02Z', user: 'jsmith' },
  { id: '5', action: 'verification_update', resource_type: 'verification', resource_id: 'VER-001', details: '{"status": "verified", "method": "electronic"}', timestamp: '2024-10-15T15:10:00Z', user: 'jsmith' },
  { id: '6', action: 'case_opened', resource_type: 'case', resource_id: 'SN-4F2A8B1C', details: '{"program": "SNAP", "benefit": 535}', timestamp: '2024-10-16T09:00:00Z', user: 'mwilliams' },
  { id: '7', action: 'notice_generated', resource_type: 'notice', resource_id: 'APP-001', details: '{"notice_type": "approval", "program": "SNAP"}', timestamp: '2024-10-16T09:05:00Z', user: 'mwilliams' },
  { id: '8', action: 'benefit_calculation', resource_type: 'application', resource_id: 'APP-002', details: '{"program": "SNAP", "monthly_amount": 292}', timestamp: '2024-10-17T11:30:00Z', user: 'jsmith' },
];

const ACTION_COLORS: Record<string, string> = {
  create_application: 'bg-blue-100 text-blue-800',
  eligibility_determination: 'bg-purple-100 text-purple-800',
  verification_update: 'bg-yellow-100 text-yellow-800',
  case_opened: 'bg-green-100 text-green-800',
  notice_generated: 'bg-orange-100 text-orange-800',
  benefit_calculation: 'bg-indigo-100 text-indigo-800',
  case_updated: 'bg-teal-100 text-teal-800',
};

export default function AuditLog() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Audit Log</h2>
      <p className="text-gray-500 mb-6">Complete audit trail of all system actions for compliance.</p>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Timestamp</th>
              <th className="text-left px-4 py-3 font-medium">User</th>
              <th className="text-left px-4 py-3 font-medium">Action</th>
              <th className="text-left px-4 py-3 font-medium">Resource</th>
              <th className="text-left px-4 py-3 font-medium">Details</th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE_LOGS.map((log) => (
              <tr key={log.id} className="border-t hover:bg-gray-50">
                <td className="px-4 py-3 text-xs font-mono text-gray-500">
                  {new Date(log.timestamp).toLocaleString()}
                </td>
                <td className="px-4 py-3">{log.user}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded text-xs font-medium ${ACTION_COLORS[log.action] || 'bg-gray-100'}`}>
                    {log.action.replace(/_/g, ' ')}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-xs">
                  {log.resource_type}/{log.resource_id}
                </td>
                <td className="px-4 py-3 text-xs text-gray-500 max-w-xs truncate">
                  {log.details}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
