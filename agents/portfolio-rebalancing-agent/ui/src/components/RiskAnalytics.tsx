import React, { useEffect, useState } from 'react';
import { getRiskMetrics } from '../api';
import type { RiskMetrics } from '../types';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
}

export default function RiskAnalytics({ portfolioId }: Props) {
  const [metrics, setMetrics] = useState<RiskMetrics | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!portfolioId) return;
    setLoading(true);
    getRiskMetrics(portfolioId)
      .then((res) => setMetrics(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [portfolioId]);

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;
  if (loading) return <div className="text-center py-20 text-gray-400">Calculating risk metrics...</div>;
  if (!metrics) return <div className="text-center py-20 text-gray-400">No risk data</div>;

  const varData = [
    { name: '95% 1-Day', value: metrics.var_95_1day },
    { name: '99% 1-Day', value: metrics.var_99_1day },
    { name: '95% 10-Day', value: metrics.var_95_10day },
    { name: '99% 10-Day', value: metrics.var_99_10day },
  ];

  const ratioData = [
    { name: 'Sharpe', value: metrics.sharpe_ratio },
    { name: 'Sortino', value: metrics.sortino_ratio },
    { name: 'Info Ratio', value: metrics.information_ratio },
  ];

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Risk Analytics</h2>

      {/* Key metrics grid */}
      <div className="grid grid-cols-4 gap-4">
        <RiskCard label="Annualised Return" value={`${(metrics.annualized_return * 100).toFixed(1)}%`} positive={metrics.annualized_return > 0} />
        <RiskCard label="Annualised Vol" value={`${(metrics.annualized_volatility * 100).toFixed(1)}%`} />
        <RiskCard label="Beta" value={metrics.beta.toFixed(2)} />
        <RiskCard label="Max Drawdown" value={`${(metrics.max_drawdown * 100).toFixed(1)}%`} negative />
      </div>

      <div className="grid grid-cols-4 gap-4">
        <RiskCard label="Sharpe Ratio" value={metrics.sharpe_ratio.toFixed(2)} positive={metrics.sharpe_ratio > 0} />
        <RiskCard label="Sortino Ratio" value={metrics.sortino_ratio.toFixed(2)} positive={metrics.sortino_ratio > 0} />
        <RiskCard label="Tracking Error" value={`${(metrics.tracking_error * 100).toFixed(2)}%`} />
        <RiskCard label="Info Ratio" value={metrics.information_ratio.toFixed(2)} positive={metrics.information_ratio > 0} />
      </div>

      {/* VaR chart */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Value at Risk (VaR)</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={varData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}K`} />
            <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
            <Bar dataKey="value" fill="#ef4444" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Risk-adjusted ratios */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Risk-Adjusted Performance</h3>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={ratioData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip />
            <Bar dataKey="value" fill="#3b82f6" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Correlation matrix */}
      {metrics.correlation_matrix && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold mb-4">Correlation Matrix</h3>
          <div className="overflow-x-auto">
            <table className="text-sm">
              <thead>
                <tr>
                  <th className="px-3 py-2" />
                  {Object.keys(metrics.correlation_matrix).map((k) => (
                    <th key={k} className="px-3 py-2 font-mono text-xs">{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(metrics.correlation_matrix).map(([row, cols]) => (
                  <tr key={row}>
                    <td className="px-3 py-2 font-mono text-xs font-medium">{row}</td>
                    {Object.entries(cols).map(([col, val]) => (
                      <td
                        key={col}
                        className={clsx('px-3 py-2 text-center font-mono text-xs', {
                          'bg-red-100': val > 0.7 && row !== col,
                          'bg-green-100': val < -0.3,
                          'bg-blue-100': row === col,
                        })}
                      >
                        {val.toFixed(2)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

function RiskCard({ label, value, positive, negative }: { label: string; value: string; positive?: boolean; negative?: boolean }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500 uppercase">{label}</p>
      <p className={clsx('text-xl font-bold mt-1', positive ? 'text-green-600' : negative ? 'text-red-600' : 'text-gray-900')}>
        {value}
      </p>
    </div>
  );
}
