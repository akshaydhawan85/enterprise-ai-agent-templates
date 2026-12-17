import React, { useEffect, useState } from 'react';
import { checkCompliance } from '../api';
import type { ComplianceCheckResult } from '../types';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
}

export default function ComplianceMonitor({ portfolioId }: Props) {
  const [result, setResult] = useState<ComplianceCheckResult | null>(null);
  const [includeEsg, setIncludeEsg] = useState(false);
  const [loading, setLoading] = useState(false);

  const runCheck = () => {
    if (!portfolioId) return;
    setLoading(true);
    checkCompliance(portfolioId, includeEsg)
      .then((res) => setResult(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    runCheck();
  }, [portfolioId]);

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;
  if (loading) return <div className="text-center py-20 text-gray-400">Running compliance check...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Compliance Monitor</h2>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={includeEsg} onChange={(e) => setIncludeEsg(e.target.checked)} className="rounded" />
            Include ESG Screens
          </label>
          <button onClick={runCheck} className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700">
            Re-check
          </button>
        </div>
      </div>

      {result && (
        <>
          {/* Status banner */}
          <div className={clsx('rounded-lg p-6 text-white', result.is_compliant ? 'bg-green-600' : 'bg-red-600')}>
            <h3 className="text-2xl font-bold">{result.is_compliant ? 'COMPLIANT' : 'NON-COMPLIANT'}</h3>
            <p className="mt-1 opacity-90">
              {result.hard_breaches} hard breaches, {result.soft_breaches} soft breaches, {result.warnings} warnings
            </p>
          </div>

          {/* Summary cards */}
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-white rounded-lg shadow p-4 border-l-4 border-red-500">
              <p className="text-xs text-gray-500 uppercase">Hard Breaches</p>
              <p className="text-3xl font-bold text-red-600">{result.hard_breaches}</p>
              <p className="text-xs text-gray-400 mt-1">Must trade immediately</p>
            </div>
            <div className="bg-white rounded-lg shadow p-4 border-l-4 border-yellow-500">
              <p className="text-xs text-gray-500 uppercase">Soft Breaches</p>
              <p className="text-3xl font-bold text-yellow-600">{result.soft_breaches}</p>
              <p className="text-xs text-gray-400 mt-1">Cure within period</p>
            </div>
            <div className="bg-white rounded-lg shadow p-4 border-l-4 border-blue-500">
              <p className="text-xs text-gray-500 uppercase">Warnings</p>
              <p className="text-3xl font-bold text-blue-600">{result.warnings}</p>
              <p className="text-xs text-gray-400 mt-1">Advisory only</p>
            </div>
          </div>

          {/* Violations table */}
          {result.violations.length > 0 && (
            <div className="bg-white rounded-lg shadow overflow-hidden">
              <div className="px-6 py-4 border-b">
                <h3 className="text-lg font-semibold">Violations ({result.violations.length})</h3>
              </div>
              <table className="w-full text-sm">
                <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
                  <tr>
                    <th className="px-4 py-3 text-center">Severity</th>
                    <th className="px-4 py-3 text-left">Rule</th>
                    <th className="px-4 py-3 text-left">Description</th>
                    <th className="px-4 py-3 text-right">Current</th>
                    <th className="px-4 py-3 text-right">Limit</th>
                    <th className="px-4 py-3 text-left">Security</th>
                    <th className="px-4 py-3 text-left">Remediation</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {result.violations.map((v, i) => (
                    <tr key={i} className="hover:bg-gray-50">
                      <td className="px-4 py-2 text-center">
                        <span className={clsx('px-2 py-0.5 rounded text-xs font-bold uppercase', {
                          'bg-red-100 text-red-700': v.severity === 'hard',
                          'bg-yellow-100 text-yellow-700': v.severity === 'soft',
                          'bg-blue-100 text-blue-700': v.severity === 'warning',
                        })}>
                          {v.severity}
                        </span>
                      </td>
                      <td className="px-4 py-2 font-medium">{v.rule_name}</td>
                      <td className="px-4 py-2 text-gray-600">{v.description}</td>
                      <td className="px-4 py-2 text-right font-mono text-red-600">{v.current_value}</td>
                      <td className="px-4 py-2 text-right font-mono">{v.limit_value}</td>
                      <td className="px-4 py-2 font-mono">{v.affected_security || '-'}</td>
                      <td className="px-4 py-2 text-gray-500 text-xs">{v.remediation || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
