import React from 'react';
import type { Case } from '../types';

const SAMPLE_CASES: Case[] = [
  { id: '1', application_id: 'a1', case_number: 'SN-4F2A8B1C', program: 'SNAP', status: 'active', monthly_benefit: 535, effective_date: '2024-10-01', next_redetermination_date: '2025-10-01', certification_period_months: 12, tanf_months_used: 0, created_at: '2024-10-01' },
  { id: '2', application_id: 'a1', case_number: 'MA-7D3E9F2A', program: 'Medicaid', status: 'active', monthly_benefit: 0, effective_date: '2024-10-01', next_redetermination_date: '2025-10-01', certification_period_months: 12, tanf_months_used: 0, created_at: '2024-10-01' },
  { id: '3', application_id: 'a1', case_number: 'TF-1B5C3D7E', program: 'TANF', status: 'active', monthly_benefit: 280, effective_date: '2024-10-01', next_redetermination_date: '2025-04-01', certification_period_months: 6, tanf_months_used: 3, created_at: '2024-10-01' },
  { id: '4', application_id: 'a2', case_number: 'SN-9A8B7C6D', program: 'SNAP', status: 'pending_redetermination', monthly_benefit: 292, effective_date: '2023-11-01', next_redetermination_date: '2024-11-01', certification_period_months: 12, tanf_months_used: 0, created_at: '2023-11-01' },
];

const STATUS_COLORS: Record<string, string> = {
  active: 'bg-green-100 text-green-800',
  pending_redetermination: 'bg-yellow-100 text-yellow-800',
  suspended: 'bg-orange-100 text-orange-800',
  closed: 'bg-gray-100 text-gray-600',
};

export default function CaseManager() {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-2">Case Manager</h2>
      <p className="text-gray-500 mb-6">Active cases with redetermination tracking.</p>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Case #</th>
              <th className="text-left px-4 py-3 font-medium">Program</th>
              <th className="text-left px-4 py-3 font-medium">Status</th>
              <th className="text-right px-4 py-3 font-medium">Monthly Benefit</th>
              <th className="text-left px-4 py-3 font-medium">Effective</th>
              <th className="text-left px-4 py-3 font-medium">Next Review</th>
              <th className="text-center px-4 py-3 font-medium">Cert Period</th>
            </tr>
          </thead>
          <tbody>
            {SAMPLE_CASES.map((c) => (
              <tr key={c.id} className="border-t hover:bg-gray-50 cursor-pointer">
                <td className="px-4 py-3 font-mono text-xs">{c.case_number}</td>
                <td className="px-4 py-3 font-medium">{c.program}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${STATUS_COLORS[c.status]}`}>
                    {c.status.replace('_', ' ')}
                  </span>
                </td>
                <td className="px-4 py-3 text-right tabular-nums">
                  {c.monthly_benefit ? `$${c.monthly_benefit.toFixed(2)}` : 'Coverage'}
                </td>
                <td className="px-4 py-3">{c.effective_date}</td>
                <td className="px-4 py-3">
                  <span className={c.next_redetermination_date && c.next_redetermination_date < new Date().toISOString().split('T')[0] ? 'text-red-600 font-bold' : ''}>
                    {c.next_redetermination_date}
                  </span>
                </td>
                <td className="text-center px-4 py-3">{c.certification_period_months} mo</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
