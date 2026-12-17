import React from "react";
import type { TransactionPattern } from "../types";

/**
 * Transaction pattern viewer — displays velocity, geography distribution,
 * and counterparty analysis as tables (no charting library dependency).
 */

const SAMPLE_DATA: TransactionPattern = {
  customer_id: "demo",
  total_transactions: 47,
  total_volume_usd: 342890.50,
  average_transaction_usd: 7295.54,
  max_transaction_usd: 49800.00,
  unique_counterparties: 12,
  high_risk_country_transactions: 8,
  flags: ["structuring", "high_risk_geography"],
  velocity_anomaly_score: 0.42,
  geographic_risk_score: 0.65,
  counterparty_risk_score: 0.38,
  details: "Detected 3 potential structuring patterns with transactions clustered below $10,000 threshold. 8 transactions involving high-risk jurisdictions: IR, KP.",
};

export default function TransactionView() {
  const txn = SAMPLE_DATA;

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Transaction Analysis</h2>

      <div className="bg-gray-800 rounded-lg p-6 mb-6">
        <h3 className="text-lg font-semibold mb-4">Summary Statistics</h3>
        <div className="grid grid-cols-4 gap-4">
          <MetricCard label="Total Transactions" value={String(txn.total_transactions)} />
          <MetricCard label="Total Volume" value={`$${txn.total_volume_usd.toLocaleString()}`} />
          <MetricCard label="Avg Transaction" value={`$${txn.average_transaction_usd.toLocaleString()}`} />
          <MetricCard label="Max Transaction" value={`$${txn.max_transaction_usd.toLocaleString()}`} />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-6">
        {/* Velocity Analysis */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Velocity Analysis</h3>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Metric</th>
                <th className="text-right py-2">Value</th>
                <th className="text-right py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-gray-700/50">
                <td className="py-2">Velocity Anomaly Score</td>
                <td className="py-2 text-right font-mono">{txn.velocity_anomaly_score.toFixed(2)}</td>
                <td className="py-2 text-right">
                  <span className={`text-xs px-2 py-0.5 rounded ${
                    txn.velocity_anomaly_score > 0.5 ? "bg-red-900/50 text-red-300" : "bg-yellow-900/50 text-yellow-300"
                  }`}>
                    {txn.velocity_anomaly_score > 0.5 ? "HIGH" : "MODERATE"}
                  </span>
                </td>
              </tr>
              <tr className="border-b border-gray-700/50">
                <td className="py-2">Geographic Risk Score</td>
                <td className="py-2 text-right font-mono">{txn.geographic_risk_score.toFixed(2)}</td>
                <td className="py-2 text-right">
                  <span className="text-xs px-2 py-0.5 rounded bg-red-900/50 text-red-300">HIGH</span>
                </td>
              </tr>
              <tr className="border-b border-gray-700/50">
                <td className="py-2">Counterparty Risk Score</td>
                <td className="py-2 text-right font-mono">{txn.counterparty_risk_score.toFixed(2)}</td>
                <td className="py-2 text-right">
                  <span className="text-xs px-2 py-0.5 rounded bg-yellow-900/50 text-yellow-300">MODERATE</span>
                </td>
              </tr>
              <tr>
                <td className="py-2">Unique Counterparties</td>
                <td className="py-2 text-right font-mono">{txn.unique_counterparties}</td>
                <td className="py-2 text-right">
                  <span className="text-xs px-2 py-0.5 rounded bg-gray-700 text-gray-300">NORMAL</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        {/* Geographic Distribution */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Geographic Distribution</h3>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Category</th>
                <th className="text-right py-2">Count</th>
                <th className="text-right py-2">Percentage</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-gray-700/50">
                <td className="py-2">Domestic Transactions</td>
                <td className="py-2 text-right font-mono">{txn.total_transactions - txn.high_risk_country_transactions}</td>
                <td className="py-2 text-right font-mono">
                  {(((txn.total_transactions - txn.high_risk_country_transactions) / txn.total_transactions) * 100).toFixed(0)}%
                </td>
              </tr>
              <tr className="border-b border-gray-700/50 text-red-300">
                <td className="py-2">High-Risk Jurisdiction</td>
                <td className="py-2 text-right font-mono">{txn.high_risk_country_transactions}</td>
                <td className="py-2 text-right font-mono">
                  {((txn.high_risk_country_transactions / txn.total_transactions) * 100).toFixed(0)}%
                </td>
              </tr>
              <tr>
                <td className="py-2 font-semibold">Total</td>
                <td className="py-2 text-right font-mono font-semibold">{txn.total_transactions}</td>
                <td className="py-2 text-right font-mono font-semibold">100%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* Flags and Details */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Detected Flags</h3>
        {txn.flags.length > 0 ? (
          <div className="space-y-3">
            {txn.flags.map((flag) => (
              <div key={flag} className="flex items-center gap-3 bg-red-900/20 border border-red-800/50 rounded p-3">
                <span className="text-red-400 font-bold text-lg">!</span>
                <div>
                  <div className="font-medium text-red-300">{flag.replace(/_/g, " ").toUpperCase()}</div>
                  <div className="text-xs text-gray-400">
                    {flag === "structuring" && "Transactions structured below $10,000 CTR reporting threshold"}
                    {flag === "high_risk_geography" && "Transactions with counterparties in FATF high-risk jurisdictions"}
                    {flag === "rapid_movement" && "Rapid inflow/outflow pattern detected"}
                    {flag === "layering" && "Complex layering of transactions through multiple accounts"}
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-gray-400 text-sm">No suspicious flags detected.</p>
        )}

        {txn.details && (
          <div className="mt-4 p-3 bg-gray-700/50 rounded text-sm text-gray-300">
            {txn.details}
          </div>
        )}
      </div>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-gray-700/50 rounded-lg p-4">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-xl font-bold mt-1 font-mono">{value}</div>
    </div>
  );
}
