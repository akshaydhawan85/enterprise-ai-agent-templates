import React, { useState } from 'react';
import type { PerformanceAttribution as AttrType, AttributionEffect } from '../types';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

interface Props {
  portfolioId: string | null;
}

const DEMO_ATTRIBUTION: AttrType = {
  portfolio_id: 'demo',
  period_start: '2024-01-01',
  period_end: '2024-12-31',
  portfolio_return: 0.1245,
  benchmark_return: 0.1020,
  active_return: 0.0225,
  total_allocation_effect: 0.0085,
  total_selection_effect: 0.0112,
  total_interaction_effect: 0.0028,
  slices: [
    { name: 'equity', portfolio_weight: 65, benchmark_weight: 60, portfolio_return: 0.18, benchmark_return: 0.15, allocation_effect: 0.004, selection_effect: 0.006, interaction_effect: 0.0015, total_effect: 0.0115 },
    { name: 'fixed_income', portfolio_weight: 25, benchmark_weight: 30, portfolio_return: 0.04, benchmark_return: 0.035, allocation_effect: 0.002, selection_effect: 0.003, interaction_effect: 0.0005, total_effect: 0.0055 },
    { name: 'alternatives', portfolio_weight: 5, benchmark_weight: 5, portfolio_return: 0.12, benchmark_return: 0.08, allocation_effect: 0.001, selection_effect: 0.002, interaction_effect: 0.0008, total_effect: 0.0038 },
    { name: 'cash', portfolio_weight: 5, benchmark_weight: 5, portfolio_return: 0.05, benchmark_return: 0.05, allocation_effect: 0.0015, selection_effect: 0.0002, interaction_effect: 0.0, total_effect: 0.0017 },
  ],
};

export default function PerformanceAttribution({ portfolioId }: Props) {
  const [attribution] = useState<AttrType>(DEMO_ATTRIBUTION);

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;

  const waterfallData = [
    { name: 'Benchmark', value: +(attribution.benchmark_return * 100).toFixed(2), fill: '#94a3b8' },
    { name: 'Allocation', value: +(attribution.total_allocation_effect * 100).toFixed(2), fill: '#3b82f6' },
    { name: 'Selection', value: +(attribution.total_selection_effect * 100).toFixed(2), fill: '#10b981' },
    { name: 'Interaction', value: +(attribution.total_interaction_effect * 100).toFixed(2), fill: '#f59e0b' },
    { name: 'Portfolio', value: +(attribution.portfolio_return * 100).toFixed(2), fill: '#8b5cf6' },
  ];

  const sliceData = attribution.slices.map((s) => ({
    name: s.name.replace('_', ' '),
    allocation: +(s.allocation_effect * 100).toFixed(3),
    selection: +(s.selection_effect * 100).toFixed(3),
    interaction: +(s.interaction_effect * 100).toFixed(3),
  }));

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Performance Attribution (Brinson)</h2>
      <p className="text-sm text-gray-500">
        Period: {attribution.period_start} to {attribution.period_end}
      </p>

      {/* Summary */}
      <div className="grid grid-cols-5 gap-4">
        <MetricCard label="Portfolio Return" value={`${(attribution.portfolio_return * 100).toFixed(2)}%`} />
        <MetricCard label="Benchmark Return" value={`${(attribution.benchmark_return * 100).toFixed(2)}%`} />
        <MetricCard label="Active Return" value={`+${(attribution.active_return * 100).toFixed(2)}%`} positive />
        <MetricCard label="Allocation Effect" value={`+${(attribution.total_allocation_effect * 100).toFixed(2)}%`} />
        <MetricCard label="Selection Effect" value={`+${(attribution.total_selection_effect * 100).toFixed(2)}%`} />
      </div>

      {/* Waterfall chart */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Return Waterfall</h3>
        <ResponsiveContainer width="100%" height={350}>
          <BarChart data={waterfallData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis unit="%" />
            <Tooltip formatter={(v: number) => `${v}%`} />
            <Bar dataKey="value" radius={[4, 4, 0, 0]}>
              {waterfallData.map((entry, i) => (
                <rect key={i} fill={entry.fill} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Stacked attribution by asset class */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Attribution by Asset Class</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={sliceData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="name" />
            <YAxis unit="%" />
            <Tooltip formatter={(v: number) => `${v}%`} />
            <Legend />
            <Bar dataKey="allocation" name="Allocation" stackId="a" fill="#3b82f6" />
            <Bar dataKey="selection" name="Selection" stackId="a" fill="#10b981" />
            <Bar dataKey="interaction" name="Interaction" stackId="a" fill="#f59e0b" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Detail table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
            <tr>
              <th className="px-4 py-3 text-left">Asset Class</th>
              <th className="px-4 py-3 text-right">Port Wt%</th>
              <th className="px-4 py-3 text-right">Bench Wt%</th>
              <th className="px-4 py-3 text-right">Port Ret%</th>
              <th className="px-4 py-3 text-right">Bench Ret%</th>
              <th className="px-4 py-3 text-right">Alloc</th>
              <th className="px-4 py-3 text-right">Select</th>
              <th className="px-4 py-3 text-right">Inter</th>
              <th className="px-4 py-3 text-right">Total</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {attribution.slices.map((s) => (
              <tr key={s.name} className="hover:bg-gray-50">
                <td className="px-4 py-2 font-medium capitalize">{s.name.replace('_', ' ')}</td>
                <td className="px-4 py-2 text-right font-mono">{s.portfolio_weight.toFixed(1)}%</td>
                <td className="px-4 py-2 text-right font-mono">{s.benchmark_weight.toFixed(1)}%</td>
                <td className="px-4 py-2 text-right font-mono">{(s.portfolio_return * 100).toFixed(2)}%</td>
                <td className="px-4 py-2 text-right font-mono">{(s.benchmark_return * 100).toFixed(2)}%</td>
                <td className="px-4 py-2 text-right font-mono text-blue-600">{(s.allocation_effect * 100).toFixed(3)}%</td>
                <td className="px-4 py-2 text-right font-mono text-green-600">{(s.selection_effect * 100).toFixed(3)}%</td>
                <td className="px-4 py-2 text-right font-mono text-yellow-600">{(s.interaction_effect * 100).toFixed(3)}%</td>
                <td className="px-4 py-2 text-right font-mono font-bold">{(s.total_effect * 100).toFixed(3)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function MetricCard({ label, value, positive }: { label: string; value: string; positive?: boolean }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500 uppercase">{label}</p>
      <p className={`text-xl font-bold mt-1 ${positive ? 'text-green-600' : 'text-gray-900'}`}>{value}</p>
    </div>
  );
}
