import React from 'react';
import type { ProgramAnalytics as PA } from '../types';

const SAMPLE: PA[] = [
  { program: 'SNAP', total_applications: 1245, approved: 982, denied: 213, pending: 50, approval_rate: 78.9, average_benefit: 387.50 },
  { program: 'Medicaid', total_applications: 1580, approved: 1420, denied: 110, pending: 50, approval_rate: 89.9, average_benefit: 0 },
  { program: 'TANF', total_applications: 420, approved: 195, denied: 200, pending: 25, approval_rate: 46.4, average_benefit: 352.00 },
  { program: 'Housing', total_applications: 890, approved: 120, denied: 45, pending: 725, approval_rate: 13.5, average_benefit: 890.00 },
  { program: 'LIHEAP', total_applications: 650, approved: 580, denied: 50, pending: 20, approval_rate: 89.2, average_benefit: 325.00 },
  { program: 'WIC', total_applications: 380, approved: 345, denied: 25, pending: 10, approval_rate: 90.8, average_benefit: 75.00 },
];

export default function ProgramAnalytics() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Program Analytics</h2>
      <p className="text-gray-500 mb-6">Caseload, enrollment, and timeliness metrics.</p>

      <div className="grid grid-cols-4 gap-4 mb-8">
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Total Active Cases</p>
          <p className="text-3xl font-bold">3,642</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Applications MTD</p>
          <p className="text-3xl font-bold">187</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Expedited Pending</p>
          <p className="text-3xl font-bold text-red-500">4</p>
        </div>
        <div className="bg-white rounded-lg shadow p-5">
          <p className="text-sm text-gray-500">Overdue Reviews</p>
          <p className="text-3xl font-bold text-yellow-600">12</p>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Program</th>
              <th className="text-right px-4 py-3 font-medium">Applications</th>
              <th className="text-right px-4 py-3 font-medium">Approved</th>
              <th className="text-right px-4 py-3 font-medium">Denied</th>
              <th className="text-right px-4 py-3 font-medium">Pending</th>
              <th className="text-right px-4 py-3 font-medium">Approval Rate</th>
              <th className="text-right px-4 py-3 font-medium">Avg Benefit</th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE.map((p) => (
              <tr key={p.program} className="border-t hover:bg-gray-50">
                <td className="px-4 py-3 font-medium">{p.program}</td>
                <td className="px-4 py-3 text-right tabular-nums">{p.total_applications.toLocaleString()}</td>
                <td className="px-4 py-3 text-right tabular-nums text-green-600">{p.approved.toLocaleString()}</td>
                <td className="px-4 py-3 text-right tabular-nums text-red-600">{p.denied.toLocaleString()}</td>
                <td className="px-4 py-3 text-right tabular-nums text-yellow-600">{p.pending.toLocaleString()}</td>
                <td className="px-4 py-3 text-right">
                  <div className="flex items-center justify-end gap-2">
                    <div className="w-20 bg-gray-200 rounded-full h-2">
                      <div className="bg-green-500 rounded-full h-2" style={{ width: `${p.approval_rate}%` }} />
                    </div>
                    <span className="tabular-nums">{p.approval_rate}%</span>
                  </div>
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  {p.average_benefit ? `$${p.average_benefit.toFixed(0)}` : 'Coverage'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
