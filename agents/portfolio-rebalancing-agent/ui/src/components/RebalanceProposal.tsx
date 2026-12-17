import React, { useEffect, useState } from 'react';
import { proposeRebalance, approveProposal, executeProposal, listProposals } from '../api';
import type { RebalanceProposal as Proposal } from '../types';
import clsx from 'clsx';

interface Props {
  portfolioId: string | null;
}

export default function RebalanceProposal({ portfolioId }: Props) {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [generating, setGenerating] = useState(false);
  const [selected, setSelected] = useState<Proposal | null>(null);

  useEffect(() => {
    if (!portfolioId) return;
    listProposals(portfolioId).then((res) => setProposals(res.data)).catch(() => {});
  }, [portfolioId]);

  const handleGenerate = async () => {
    if (!portfolioId) return;
    setGenerating(true);
    try {
      const res = await proposeRebalance(portfolioId);
      setSelected(res.data);
      setProposals((prev) => [res.data, ...prev]);
    } finally {
      setGenerating(false);
    }
  };

  const handleApprove = async (id: string) => {
    const res = await approveProposal(id);
    setProposals((prev) => prev.map((p) => (p.id === id ? res.data : p)));
    if (selected?.id === id) setSelected(res.data);
  };

  const handleExecute = async (id: string) => {
    const res = await executeProposal(id);
    setProposals((prev) => prev.map((p) => (p.id === id ? res.data : p)));
    if (selected?.id === id) setSelected(res.data);
  };

  if (!portfolioId) return <div className="text-center py-20 text-gray-400">Select a portfolio</div>;

  const proposal = selected || proposals[0];
  const trades = proposal?.proposed_trades || [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Rebalancing Proposals</h2>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
        >
          {generating ? 'Generating...' : 'Generate Proposal'}
        </button>
      </div>

      {proposal && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-5 gap-4">
            <SummaryCard label="Status" value={proposal.status} />
            <SummaryCard label="Est. Costs" value={`$${proposal.estimated_costs.toLocaleString()}`} />
            <SummaryCard label="Tax Liability" value={`$${proposal.estimated_tax_liability.toLocaleString()}`} />
            <SummaryCard label="Tax Savings" value={`$${proposal.estimated_tax_savings.toLocaleString()}`} />
            <SummaryCard label="Trades" value={`${trades.length}`} />
          </div>

          {/* Action buttons */}
          <div className="flex gap-3">
            {proposal.status === 'proposed' && (
              <button onClick={() => handleApprove(proposal.id)} className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700">
                Approve
              </button>
            )}
            {proposal.status === 'approved' && (
              <button onClick={() => handleExecute(proposal.id)} className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
                Execute
              </button>
            )}
          </div>

          {/* Trade list */}
          <div className="bg-white rounded-lg shadow overflow-hidden">
            <div className="px-6 py-4 border-b">
              <h3 className="text-lg font-semibold">Proposed Trades</h3>
            </div>
            <table className="w-full text-sm">
              <thead className="bg-gray-50 text-gray-500 uppercase text-xs">
                <tr>
                  <th className="px-4 py-3 text-left">Symbol</th>
                  <th className="px-4 py-3 text-center">Side</th>
                  <th className="px-4 py-3 text-right">Qty</th>
                  <th className="px-4 py-3 text-right">Price</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3 text-right">Commission</th>
                  <th className="px-4 py-3 text-right">Tax Impact</th>
                  <th className="px-4 py-3 text-center">Priority</th>
                  <th className="px-4 py-3 text-left">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {trades.map((trade, i) => (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="px-4 py-2 font-mono font-medium">{trade.symbol}</td>
                    <td className="px-4 py-2 text-center">
                      <span className={clsx('px-2 py-0.5 rounded text-xs font-bold uppercase', trade.side === 'buy' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700')}>
                        {trade.side}
                      </span>
                    </td>
                    <td className="px-4 py-2 text-right font-mono">{trade.quantity.toLocaleString()}</td>
                    <td className="px-4 py-2 text-right font-mono">${trade.estimated_price.toFixed(2)}</td>
                    <td className="px-4 py-2 text-right font-mono">${trade.estimated_amount.toLocaleString()}</td>
                    <td className="px-4 py-2 text-right font-mono">${trade.estimated_commission.toFixed(2)}</td>
                    <td className="px-4 py-2 text-right font-mono">${(trade.tax_impact || 0).toFixed(2)}</td>
                    <td className="px-4 py-2 text-center">
                      <span className={clsx('px-2 py-0.5 rounded text-xs', {
                        'bg-red-100 text-red-700': trade.priority <= 2,
                        'bg-yellow-100 text-yellow-700': trade.priority === 3,
                        'bg-gray-100 text-gray-600': trade.priority >= 4,
                      })}>
                        P{trade.priority}
                      </span>
                    </td>
                    <td className="px-4 py-2 text-gray-600 truncate max-w-[200px]">{trade.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Proposal history */}
      {proposals.length > 1 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold mb-3">History</h3>
          <div className="space-y-2">
            {proposals.map((p) => (
              <button
                key={p.id}
                onClick={() => setSelected(p)}
                className={clsx('w-full text-left px-4 py-2 rounded border text-sm', selected?.id === p.id ? 'border-primary-500 bg-primary-50' : 'border-gray-200 hover:bg-gray-50')}
              >
                <span className="font-mono text-xs text-gray-400">{p.id.slice(0, 8)}</span>
                <span className="mx-2">{p.status}</span>
                <span className="text-gray-500">{new Date(p.created_at).toLocaleDateString()}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <p className="text-xs text-gray-500 uppercase">{label}</p>
      <p className="text-lg font-bold mt-1 capitalize">{value}</p>
    </div>
  );
}
