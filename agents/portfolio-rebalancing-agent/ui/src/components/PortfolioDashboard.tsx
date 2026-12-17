import React, { useEffect, useState } from 'react';
import { getPortfolio, analyzeDrift } from '../api';
import type { DriftAnalysis, Holding, Portfolio, TargetAllocation } from '../types';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
  onSelectPortfolio: (id: string) => void;
}

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16'];

export default function PortfolioDashboard({ portfolioId, onSelectPortfolio }: Props) {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [targets, setTargets] = useState<TargetAllocation[]>([]);
  const [drift, setDrift] = useState<DriftAnalysis | null>(null);
  const [allocationByClass, setAllocationByClass] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!portfolioId) return;
    setLoading(true);
    Promise.all([getPortfolio(portfolioId), analyzeDrift(portfolioId).catch(() => null)])
      .then(([portRes, driftRes]) => {
        const data = portRes.data;
        setPortfolio(data.portfolio);
        setHoldings(data.holdings);
        setTargets(data.target_allocations);
        setAllocationByClass(data.allocation_by_class);
        if (driftRes) setDrift(driftRes.data);
      })
      .finally(() => setLoading(false));
  }, [portfolioId]);

  if (!portfolioId) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400">
        Select a portfolio to get started
      </div>
    );
  }

  if (loading) {
    return <div className="text-center py-20 text-gray-400">Loading portfolio data...</div>;
  }

  const pieData = Object.entries(allocationByClass).map(([name, value]) => ({ name, value: +value.toFixed(1) }));
  const totalUGL = holdings.reduce((sum, h) => sum + h.unrealized_gain_loss, 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">{portfolio?.name}</h2>
          <p className="text-sm text-gray-500">
            {portfolio?.client_name} &middot; {portfolio?.portfolio_type} &middot; {portfolio?.currency}
          </p>
        </div>
        <div className="text-right">
          <p className="text-3xl font-bold">${portfolio?.total_value.toLocaleString()}</p>
          <p className={clsx('text-sm font-medium', totalUGL >= 0 ? 'text-green-600' : 'text-red-600')}>
            {totalUGL >= 0 ? '+' : ''}${totalUGL.toLocaleString()} unrealised
          </p>
        </div>
      </div>

      {/* Metrics cards */}
      <div className="grid grid-cols-4 gap-4">
        <MetricCard label="Cash Balance" value={`$${portfolio?.cash_balance.toLocaleString()}`} />
        <MetricCard label="Risk Tolerance" value={portfolio?.risk_tolerance || 'N/A'} />
        <MetricCard label="Rebalance Freq." value={portfolio?.rebalance_frequency || 'N/A'} />
        <MetricCard
          label="Drift Score"
          value={drift ? `${drift.urgency_score.toFixed(0)}/100` : 'N/A'}
          variant={drift?.requires_rebalance ? 'danger' : 'success'}
        />
      </div>

      {/* Allocation pie + drift bars */}
      <div className="grid grid-cols-2 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold mb-4">Asset Allocation</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie data={pieData} cx="50%" cy="50%" outerRadius={100} dataKey="value" label={({ name, value }) => `${name} ${value}%`}>
                {pieData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold mb-4">Drift Analysis</h3>
          {drift ? (
            <div className="space-y-3">
              {drift.drift_items.map((item) => (
                <div key={item.name} className="flex items-center gap-3">
                  <span className="w-24 text-sm font-medium truncate">{item.name}</span>
                  <div className="flex-1 bg-gray-100 rounded-full h-4 relative">
                    <div
                      className={clsx(
                        'h-4 rounded-full',
                        item.is_over_threshold ? 'bg-red-500' : 'bg-blue-500'
                      )}
                      style={{ width: `${Math.min(100, item.absolute_drift * 5)}%` }}
                    />
                  </div>
                  <span className={clsx('text-sm font-mono w-16 text-right', item.direction === 'overweight' ? 'text-red-600' : 'text-blue-600')}>
                    {item.direction === 'overweight' ? '+' : '-'}{item.absolute_drift.toFixed(1)}%
                  </span>
                </div>
              ))}
              {drift.requires_rebalance && (
                <p className="text-sm text-red-600 font-medium mt-2">Rebalancing recommended: {drift.trigger_reason}</p>
              )}
            </div>
          ) : (
            <p className="text-gray-400">No drift data available</p>
          )}
        </div>
      </div>

      {/* Holdings table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="px-6 py-4 border-b">
          <h3 className="text-lg font-semibold">Holdings ({holdings.length})</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
              <tr>
                <th className="px-4 py-3 text-left">Symbol</th>
                <th className="px-4 py-3 text-left">Name</th>
                <th className="px-4 py-3 text-left">Class</th>
                <th className="px-4 py-3 text-right">Qty</th>
                <th className="px-4 py-3 text-right">Price</th>
                <th className="px-4 py-3 text-right">Value</th>
                <th className="px-4 py-3 text-right">Weight</th>
                <th className="px-4 py-3 text-right">Gain/Loss</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {holdings.map((h) => (
                <tr key={h.id} className="hover:bg-gray-50">
                  <td className="px-4 py-2 font-mono font-medium">{h.symbol}</td>
                  <td className="px-4 py-2 text-gray-600 truncate max-w-[200px]">{h.security_name}</td>
                  <td className="px-4 py-2">
                    <span className="px-2 py-0.5 bg-blue-100 text-blue-700 rounded text-xs">{h.asset_class}</span>
                  </td>
                  <td className="px-4 py-2 text-right font-mono">{h.quantity.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">${h.current_price.toFixed(2)}</td>
                  <td className="px-4 py-2 text-right font-mono">${h.market_value.toLocaleString()}</td>
                  <td className="px-4 py-2 text-right font-mono">{h.weight_pct.toFixed(1)}%</td>
                  <td className={clsx('px-4 py-2 text-right font-mono', h.unrealized_gain_loss >= 0 ? 'text-green-600' : 'text-red-600')}>
                    ${h.unrealized_gain_loss.toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function MetricCard({ label, value, variant = 'default' }: { label: string; value: string; variant?: 'default' | 'success' | 'danger' }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500 uppercase tracking-wider">{label}</p>
      <p
        className={clsx('text-xl font-bold mt-1', {
          'text-gray-900': variant === 'default',
          'text-green-600': variant === 'success',
          'text-red-600': variant === 'danger',
        })}
      >
        {value}
      </p>
    </div>
  );
}
