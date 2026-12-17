import React, { useState } from 'react';
import clsx from 'clsx';
import type { TaxHarvestOpportunity, TaxHarvestingSummary } from '../types';

interface Props {
  portfolioId: string | null;
}

// Demo data for UI rendering
const DEMO_SUMMARY: TaxHarvestingSummary = {
  portfolio_id: 'demo',
  total_harvestable_losses: 45200,
  estimated_tax_savings: 16724,
  ytd_realized_gains: 32000,
  ytd_realized_losses: 8500,
  remaining_loss_deduction: 3000,
  opportunities: [
    { lot_id: '1', symbol: 'INTC', acquisition_date: '2024-06-15', quantity: 500, cost_per_share: 45.20, current_price: 28.50, unrealized_loss: -8350, is_long_term: false, estimated_tax_savings: 3089.50, wash_sale_risk: false, wash_sale_window_end: null, substitute_securities: ['AMD', 'TSM'] },
    { lot_id: '2', symbol: 'BABA', acquisition_date: '2023-03-01', quantity: 200, cost_per_share: 120.00, current_price: 82.30, unrealized_loss: -7540, is_long_term: true, estimated_tax_savings: 1508.00, wash_sale_risk: false, wash_sale_window_end: null, substitute_securities: ['JD', 'PDD'] },
    { lot_id: '3', symbol: 'SPY', acquisition_date: '2024-11-01', quantity: 100, cost_per_share: 580.00, current_price: 510.20, unrealized_loss: -6980, is_long_term: false, estimated_tax_savings: 2582.60, wash_sale_risk: true, wash_sale_window_end: '2025-01-15', substitute_securities: ['IVV', 'VOO', 'SPLG'] },
    { lot_id: '4', symbol: 'NKE', acquisition_date: '2024-02-10', quantity: 300, cost_per_share: 105.50, current_price: 76.80, unrealized_loss: -8610, is_long_term: false, estimated_tax_savings: 3185.70, wash_sale_risk: false, wash_sale_window_end: null, substitute_securities: ['LULU', 'UAA'] },
    { lot_id: '5', symbol: 'DIS', acquisition_date: '2023-08-20', quantity: 250, cost_per_share: 112.00, current_price: 55.20, unrealized_loss: -14200, is_long_term: true, estimated_tax_savings: 2840.00, wash_sale_risk: false, wash_sale_window_end: null, substitute_securities: ['NFLX', 'CMCSA'] },
  ],
};

export default function TaxHarvesting({ portfolioId }: Props) {
  const [summary] = useState<TaxHarvestingSummary>(DEMO_SUMMARY);
  const [selectedLots, setSelectedLots] = useState<Set<string>>(new Set());

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;

  const toggleLot = (id: string) => {
    setSelectedLots((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const selectedSavings = summary.opportunities
    .filter((o) => selectedLots.has(o.lot_id))
    .reduce((sum, o) => sum + o.estimated_tax_savings, 0);

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Tax-Loss Harvesting</h2>

      {/* Summary cards */}
      <div className="grid grid-cols-4 gap-4">
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Harvestable Losses</p>
          <p className="text-xl font-bold text-red-600 mt-1">${summary.total_harvestable_losses.toLocaleString()}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Est. Tax Savings</p>
          <p className="text-xl font-bold text-green-600 mt-1">${summary.estimated_tax_savings.toLocaleString()}</p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500 uppercase">YTD Realised G/L</p>
          <p className="text-xl font-bold mt-1">
            ${(summary.ytd_realized_gains - summary.ytd_realized_losses).toLocaleString()}
          </p>
        </div>
        <div className="bg-white rounded-lg shadow p-4">
          <p className="text-xs text-gray-500 uppercase">Selected Savings</p>
          <p className="text-xl font-bold text-primary-600 mt-1">${selectedSavings.toLocaleString()}</p>
        </div>
      </div>

      {/* Opportunities */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="px-6 py-4 border-b flex justify-between items-center">
          <h3 className="text-lg font-semibold">Harvesting Opportunities</h3>
          <button className="px-3 py-1.5 bg-primary-600 text-white text-sm rounded hover:bg-primary-700">
            Harvest Selected ({selectedLots.size})
          </button>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
            <tr>
              <th className="px-4 py-3 text-center w-10" />
              <th className="px-4 py-3 text-left">Symbol</th>
              <th className="px-4 py-3 text-right">Qty</th>
              <th className="px-4 py-3 text-right">Cost/Share</th>
              <th className="px-4 py-3 text-right">Price</th>
              <th className="px-4 py-3 text-right">Loss</th>
              <th className="px-4 py-3 text-right">Tax Savings</th>
              <th className="px-4 py-3 text-center">Term</th>
              <th className="px-4 py-3 text-center">Wash Sale</th>
              <th className="px-4 py-3 text-left">Substitutes</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {summary.opportunities.map((opp) => (
              <tr key={opp.lot_id} className={clsx('hover:bg-gray-50', selectedLots.has(opp.lot_id) && 'bg-blue-50')}>
                <td className="px-4 py-2 text-center">
                  <input type="checkbox" checked={selectedLots.has(opp.lot_id)} onChange={() => toggleLot(opp.lot_id)} className="rounded" />
                </td>
                <td className="px-4 py-2 font-mono font-medium">{opp.symbol}</td>
                <td className="px-4 py-2 text-right font-mono">{opp.quantity}</td>
                <td className="px-4 py-2 text-right font-mono">${opp.cost_per_share.toFixed(2)}</td>
                <td className="px-4 py-2 text-right font-mono">${opp.current_price.toFixed(2)}</td>
                <td className="px-4 py-2 text-right font-mono text-red-600">${opp.unrealized_loss.toLocaleString()}</td>
                <td className="px-4 py-2 text-right font-mono text-green-600">${opp.estimated_tax_savings.toLocaleString()}</td>
                <td className="px-4 py-2 text-center">
                  <span className={clsx('px-2 py-0.5 rounded text-xs', opp.is_long_term ? 'bg-blue-100 text-blue-700' : 'bg-yellow-100 text-yellow-700')}>
                    {opp.is_long_term ? 'LT' : 'ST'}
                  </span>
                </td>
                <td className="px-4 py-2 text-center">
                  {opp.wash_sale_risk ? (
                    <span className="px-2 py-0.5 bg-red-100 text-red-700 rounded text-xs">RISK</span>
                  ) : (
                    <span className="px-2 py-0.5 bg-green-100 text-green-700 rounded text-xs">CLEAR</span>
                  )}
                </td>
                <td className="px-4 py-2 text-gray-600 font-mono text-xs">{opp.substitute_securities.join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
