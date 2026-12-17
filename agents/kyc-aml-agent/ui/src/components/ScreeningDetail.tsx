import React from "react";
import StatusBadge from "./StatusBadge";
import type { ScreeningResult } from "../types";

interface Props {
  result: ScreeningResult;
}

export default function ScreeningDetail({ result }: Props) {
  const { customer, sanctions_matches, pep_matches, adverse_media_hits, transaction_analysis, risk_breakdown } = result;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Screening: {customer.full_name}</h2>
        {risk_breakdown && <StatusBadge type="risk" value={risk_breakdown.risk_level} />}
      </div>

      {/* Risk Score Overview */}
      {risk_breakdown && (
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Risk Assessment</h3>
          <div className="flex items-center gap-6 mb-4">
            <div className="text-5xl font-bold text-white">{risk_breakdown.overall_score}</div>
            <div>
              <div className="text-sm text-gray-400">Overall Risk Score (0-100)</div>
              <StatusBadge type="risk" value={risk_breakdown.risk_level} />
            </div>
          </div>

          {/* Score Breakdown Table */}
          <table className="w-full text-sm mt-4">
            <thead>
              <tr className="text-gray-400 border-b border-gray-700">
                <th className="text-left py-2">Factor</th>
                <th className="text-right py-2">Score</th>
                <th className="text-right py-2">Weight</th>
                <th className="text-right py-2">Weighted</th>
              </tr>
            </thead>
            <tbody>
              {[
                { label: "Sanctions", score: risk_breakdown.sanctions_score, weight: risk_breakdown.weights.sanctions },
                { label: "PEP", score: risk_breakdown.pep_score, weight: risk_breakdown.weights.pep },
                { label: "Adverse Media", score: risk_breakdown.adverse_media_score, weight: risk_breakdown.weights.adverse_media },
                { label: "Transactions", score: risk_breakdown.transaction_score, weight: risk_breakdown.weights.transaction },
                { label: "Geography", score: risk_breakdown.geography_score, weight: risk_breakdown.weights.geography },
                { label: "Industry", score: risk_breakdown.industry_score, weight: risk_breakdown.weights.industry },
              ].map((row) => (
                <tr key={row.label} className="border-b border-gray-700/50">
                  <td className="py-2">{row.label}</td>
                  <td className="py-2 text-right font-mono">{row.score}</td>
                  <td className="py-2 text-right font-mono">{(row.weight * 100).toFixed(0)}%</td>
                  <td className="py-2 text-right font-mono">{(row.score * row.weight).toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {/* Risk Factors */}
          {risk_breakdown.factors.length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-semibold text-gray-400 mb-2">Risk Factors</h4>
              <ul className="space-y-1 text-sm text-gray-300">
                {risk_breakdown.factors.map((f, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-red-400 mt-0.5">*</span>
                    {f}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="mt-4 p-3 bg-gray-700/50 rounded text-sm">
            <strong>Recommended Action:</strong> {risk_breakdown.recommended_action}
          </div>
        </div>
      )}

      {/* Sanctions Matches */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Sanctions Screening ({sanctions_matches.length} matches)</h3>
        {sanctions_matches.length === 0 ? (
          <p className="text-gray-400 text-sm">No sanctions matches found.</p>
        ) : (
          <div className="space-y-3">
            {sanctions_matches.map((m, i) => (
              <div key={i} className="border border-red-800/50 rounded p-3 bg-red-900/10">
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-medium">{m.matched_name}</div>
                    <div className="text-xs text-gray-400">{m.list_type} | {m.list_entry_id}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold">{(m.match_score * 100).toFixed(0)}%</div>
                    <div className="text-xs text-gray-400">confidence</div>
                  </div>
                </div>
                {m.program && <div className="text-sm mt-1 text-gray-300">Program: {m.program}</div>}
                {m.remarks && <div className="text-sm mt-1 text-gray-400">{m.remarks}</div>}
                {m.aliases.length > 0 && <div className="text-xs mt-1 text-gray-500">Aliases: {m.aliases.join(", ")}</div>}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* PEP Matches */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">PEP Screening ({pep_matches.length} matches)</h3>
        {pep_matches.length === 0 ? (
          <p className="text-gray-400 text-sm">No PEP matches found.</p>
        ) : (
          <div className="space-y-3">
            {pep_matches.map((m, i) => (
              <div key={i} className="border border-yellow-800/50 rounded p-3 bg-yellow-900/10">
                <div className="flex justify-between">
                  <div>
                    <div className="font-medium">{m.matched_name}</div>
                    <div className="text-sm text-gray-300">{m.position}</div>
                    <div className="text-xs text-gray-400">{m.country} | {m.level} | {m.status}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold">{(m.match_score * 100).toFixed(0)}%</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Adverse Media */}
      <div className="bg-gray-800 rounded-lg p-6">
        <h3 className="text-lg font-semibold mb-4">Adverse Media ({adverse_media_hits.length} articles)</h3>
        {adverse_media_hits.length === 0 ? (
          <p className="text-gray-400 text-sm">No adverse media found.</p>
        ) : (
          <div className="space-y-3">
            {adverse_media_hits.map((h, i) => (
              <div key={i} className="border border-gray-700 rounded p-3">
                <div className="font-medium">{h.title}</div>
                <div className="text-xs text-gray-400 mt-1">{h.source} | {h.published_date} | Relevance: {(h.relevance_score * 100).toFixed(0)}%</div>
                <div className="text-sm text-gray-300 mt-2">{h.snippet}</div>
                <div className="flex gap-2 mt-2">
                  {h.categories.map((c) => (
                    <span key={c} className="text-xs bg-gray-700 px-2 py-0.5 rounded">{c}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Transaction Analysis */}
      {transaction_analysis && (
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Transaction Analysis</h3>
          <div className="grid grid-cols-3 gap-4 text-sm">
            <Stat label="Total Transactions" value={String(transaction_analysis.total_transactions)} />
            <Stat label="Total Volume" value={`$${transaction_analysis.total_volume_usd.toLocaleString()}`} />
            <Stat label="Average Transaction" value={`$${transaction_analysis.average_transaction_usd.toLocaleString()}`} />
            <Stat label="Max Transaction" value={`$${transaction_analysis.max_transaction_usd.toLocaleString()}`} />
            <Stat label="Unique Counterparties" value={String(transaction_analysis.unique_counterparties)} />
            <Stat label="High-Risk Country Txns" value={String(transaction_analysis.high_risk_country_transactions)} />
          </div>
          {transaction_analysis.flags.length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-semibold text-gray-400 mb-2">Flags</h4>
              <div className="flex gap-2 flex-wrap">
                {transaction_analysis.flags.map((f) => (
                  <span key={f} className="text-xs bg-red-900/50 text-red-300 px-2 py-1 rounded">{f.replace(/_/g, " ")}</span>
                ))}
              </div>
            </div>
          )}
          {transaction_analysis.details && (
            <p className="mt-3 text-sm text-gray-300">{transaction_analysis.details}</p>
          )}
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-gray-700/50 rounded p-3">
      <div className="text-gray-400 text-xs">{label}</div>
      <div className="font-mono font-bold mt-1">{value}</div>
    </div>
  );
}
