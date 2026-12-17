import React, { useState } from 'react';
import { runScenario } from '../api';
import type { ScenarioResult } from '../types';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
}

const SCENARIOS = [
  { type: 'rate_shock', label: 'Interest Rate Shock', description: 'Model the impact of interest rate changes on portfolio value' },
  { type: 'sector_rotation', label: 'Sector Rotation', description: 'Model sector-specific return impacts' },
  { type: 'market_drawdown', label: 'Market Drawdown', description: 'Model a broad market decline with asset-class betas' },
];

export default function ScenarioModeler({ portfolioId }: Props) {
  const [selectedScenario, setSelectedScenario] = useState('rate_shock');
  const [rateChange, setRateChange] = useState(100);
  const [drawdownPct, setDrawdownPct] = useState(20);
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRun = async () => {
    if (!portfolioId) return;
    setLoading(true);
    const params: Record<string, unknown> = {};
    if (selectedScenario === 'rate_shock') params.rate_change_bps = rateChange;
    if (selectedScenario === 'market_drawdown') params.drawdown_pct = drawdownPct;
    if (selectedScenario === 'sector_rotation') {
      params.sector_impacts = { technology: 0.10, healthcare: 0.05, energy: -0.15, financials: 0.03 };
    }

    try {
      const res = await runScenario({ portfolio_id: portfolioId, scenario_type: selectedScenario, parameters: params });
      setResult(res.data);
    } finally {
      setLoading(false);
    }
  };

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;

  const chartData = result?.impact_by_holding.map((h) => ({
    name: h.symbol,
    change: h.change_pct,
    amount: h.change_amount,
  })) || [];

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Scenario Modeler</h2>

      {/* Scenario selection */}
      <div className="grid grid-cols-3 gap-4">
        {SCENARIOS.map((s) => (
          <button
            key={s.type}
            onClick={() => setSelectedScenario(s.type)}
            className={clsx(
              'p-4 rounded-lg border-2 text-left transition',
              selectedScenario === s.type ? 'border-primary-500 bg-primary-50' : 'border-gray-200 bg-white hover:border-gray-300'
            )}
          >
            <h4 className="font-semibold">{s.label}</h4>
            <p className="text-sm text-gray-500 mt-1">{s.description}</p>
          </button>
        ))}
      </div>

      {/* Parameters */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold mb-4">Parameters</h3>
        {selectedScenario === 'rate_shock' && (
          <div>
            <label className="text-sm font-medium">Rate Change (bps)</label>
            <input
              type="range" min="-300" max="300" value={rateChange}
              onChange={(e) => setRateChange(Number(e.target.value))}
              className="w-full mt-2"
            />
            <p className="text-sm text-gray-500 mt-1">{rateChange > 0 ? '+' : ''}{rateChange} basis points ({(rateChange / 100).toFixed(2)}%)</p>
          </div>
        )}
        {selectedScenario === 'market_drawdown' && (
          <div>
            <label className="text-sm font-medium">Drawdown Percentage</label>
            <input
              type="range" min="5" max="60" value={drawdownPct}
              onChange={(e) => setDrawdownPct(Number(e.target.value))}
              className="w-full mt-2"
            />
            <p className="text-sm text-gray-500 mt-1">-{drawdownPct}% market drawdown</p>
          </div>
        )}
        {selectedScenario === 'sector_rotation' && (
          <p className="text-sm text-gray-500">Tech +10%, Healthcare +5%, Energy -15%, Financials +3%</p>
        )}

        <button
          onClick={handleRun}
          disabled={loading}
          className="mt-4 px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
        >
          {loading ? 'Running...' : 'Run Scenario'}
        </button>
      </div>

      {/* Results */}
      {result && (
        <>
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-white rounded-lg shadow p-4">
              <p className="text-xs text-gray-500 uppercase">Current Value</p>
              <p className="text-xl font-bold">${result.current_value.toLocaleString()}</p>
            </div>
            <div className="bg-white rounded-lg shadow p-4">
              <p className="text-xs text-gray-500 uppercase">Projected Value</p>
              <p className="text-xl font-bold">${result.projected_value.toLocaleString()}</p>
            </div>
            <div className="bg-white rounded-lg shadow p-4">
              <p className="text-xs text-gray-500 uppercase">Change</p>
              <p className={clsx('text-xl font-bold', result.projected_change_pct >= 0 ? 'text-green-600' : 'text-red-600')}>
                {result.projected_change_pct >= 0 ? '+' : ''}{result.projected_change_pct.toFixed(2)}%
              </p>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold mb-4">Impact by Holding</h3>
            <ResponsiveContainer width="100%" height={350}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis unit="%" />
                <Tooltip formatter={(v: number) => `${v.toFixed(2)}%`} />
                <Bar dataKey="change" name="Change %" radius={[4, 4, 0, 0]}>
                  {chartData.map((entry, i) => (
                    <rect key={i} fill={entry.change >= 0 ? '#10b981' : '#ef4444'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  );
}
