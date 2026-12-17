import React, { useEffect, useState } from 'react';
import { analyzeDrift, getPortfolio } from '../api';
import type { DriftItem, TargetAllocation } from '../types';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from 'recharts';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
}

export default function AllocationView({ portfolioId }: Props) {
  const [driftItems, setDriftItems] = useState<DriftItem[]>([]);
  const [targets, setTargets] = useState<TargetAllocation[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!portfolioId) return;
    setLoading(true);
    Promise.all([
      getPortfolio(portfolioId),
      analyzeDrift(portfolioId).catch(() => ({ data: { drift_items: [] } })),
    ])
      .then(([portRes, driftRes]) => {
        setTargets(portRes.data.target_allocations);
        setDriftItems(driftRes.data.drift_items || []);
      })
      .finally(() => setLoading(false));
  }, [portfolioId]);

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;
  if (loading) return <div className="text-center py-20 text-gray-400">Loading...</div>;

  const chartData = driftItems.map((item) => ({
    name: item.name.replace('_', ' '),
    current: +item.current_weight.toFixed(1),
    target: +item.target_weight.toFixed(1),
    drift: +(item.current_weight - item.target_weight).toFixed(1),
  }));

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Current vs Target Allocation</h2>

      {/* Grouped bar chart */}
      <div className="bg-white rounded-lg shadow p-6">
        <ResponsiveContainer width="100%" height={400}>
          <BarChart data={chartData} barGap={2}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" tick={{ fontSize: 12 }} />
            <YAxis unit="%" />
            <Tooltip formatter={(value: number) => `${value}%`} />
            <Legend />
            <Bar dataKey="current" name="Current" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            <Bar dataKey="target" name="Target" fill="#10b981" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Drift indicators */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Drift Indicators</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData} layout="vertical">
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" unit="%" domain={[-15, 15]} />
            <YAxis dataKey="name" type="category" width={120} tick={{ fontSize: 12 }} />
            <Tooltip formatter={(value: number) => `${value}%`} />
            <ReferenceLine x={0} stroke="#000" />
            <Bar dataKey="drift" name="Drift" fill={(entry: any) => (entry.drift > 0 ? '#ef4444' : '#3b82f6')}>
              {chartData.map((entry, i) => (
                <rect key={i} fill={entry.drift > 0 ? '#ef4444' : '#3b82f6'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Detail table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
            <tr>
              <th className="px-4 py-3 text-left">Asset Class</th>
              <th className="px-4 py-3 text-right">Current %</th>
              <th className="px-4 py-3 text-right">Target %</th>
              <th className="px-4 py-3 text-right">Abs Drift</th>
              <th className="px-4 py-3 text-right">Rel Drift</th>
              <th className="px-4 py-3 text-center">Direction</th>
              <th className="px-4 py-3 text-center">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {driftItems.map((item) => (
              <tr key={item.name} className="hover:bg-gray-50">
                <td className="px-4 py-2 font-medium capitalize">{item.name.replace('_', ' ')}</td>
                <td className="px-4 py-2 text-right font-mono">{item.current_weight.toFixed(1)}%</td>
                <td className="px-4 py-2 text-right font-mono">{item.target_weight.toFixed(1)}%</td>
                <td className="px-4 py-2 text-right font-mono">{item.absolute_drift.toFixed(2)}%</td>
                <td className="px-4 py-2 text-right font-mono">{item.relative_drift.toFixed(1)}%</td>
                <td className="px-4 py-2 text-center">
                  <span className={clsx('px-2 py-0.5 rounded text-xs font-medium', {
                    'bg-red-100 text-red-700': item.direction === 'overweight',
                    'bg-blue-100 text-blue-700': item.direction === 'underweight',
                    'bg-gray-100 text-gray-600': item.direction === 'neutral',
                  })}>
                    {item.direction}
                  </span>
                </td>
                <td className="px-4 py-2 text-center">
                  {item.is_over_threshold ? (
                    <span className="px-2 py-0.5 bg-red-100 text-red-700 rounded text-xs font-medium">BREACH</span>
                  ) : (
                    <span className="px-2 py-0.5 bg-green-100 text-green-700 rounded text-xs font-medium">OK</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
