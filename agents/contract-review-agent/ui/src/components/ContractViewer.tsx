import React, { useEffect, useState } from "react";
import { getContract } from "../api";
import type { ContractDetail, Clause, RISK_BG_COLORS } from "../types";

interface Props {
  contractId: string;
  onLoaded: (c: ContractDetail) => void;
}

export function ContractViewer({ contractId, onLoaded }: Props) {
  const [contract, setContract] = useState<ContractDetail | null>(null);
  const [selectedClause, setSelectedClause] = useState<Clause | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getContract(contractId)
      .then((data) => {
        const c = data as ContractDetail;
        setContract(c);
        onLoaded(c);
      })
      .finally(() => setLoading(false));
  }, [contractId, onLoaded]);

  if (loading) return <p className="text-gray-500">Loading contract...</p>;
  if (!contract) return <p className="text-red-500">Contract not found</p>;

  const riskBadge = contract.aggregate_risk_level;

  return (
    <div className="flex gap-6 h-[calc(100vh-8rem)]">
      {/* Left: Original Text */}
      <div className="flex-1 overflow-auto border rounded-lg bg-white p-4">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold">{contract.filename}</h2>
          <div className="flex items-center gap-2 text-sm">
            <span className="px-2 py-0.5 rounded bg-slate-100">{contract.contract_type.toUpperCase()}</span>
            <span className="px-2 py-0.5 rounded bg-slate-100">{contract.status}</span>
            {riskBadge && (
              <span className={`px-2 py-0.5 rounded font-medium ${
                riskBadge === "critical" ? "bg-red-100 text-red-800" :
                riskBadge === "high" ? "bg-orange-100 text-orange-800" :
                riskBadge === "medium" ? "bg-amber-100 text-amber-800" :
                "bg-green-100 text-green-800"
              }`}>
                {riskBadge.toUpperCase()} RISK
              </span>
            )}
          </div>
        </div>
        <pre className="whitespace-pre-wrap text-sm leading-relaxed font-sans text-gray-700">
          {contract.original_text}
        </pre>
      </div>

      {/* Right: Clause Annotations */}
      <div className="w-80 overflow-auto border rounded-lg bg-white p-4 space-y-3">
        <h3 className="font-semibold text-sm text-gray-600 uppercase tracking-wide">
          Clauses ({contract.clauses.length})
        </h3>
        {contract.clauses.map((clause) => (
          <button
            key={clause.id}
            onClick={() => setSelectedClause(clause)}
            className={`block w-full text-left p-2 rounded border text-xs transition hover:bg-blue-50 ${
              selectedClause?.id === clause.id ? "border-blue-500 bg-blue-50" : "border-gray-200"
            }`}
          >
            <div className="flex justify-between items-center">
              <span className="font-medium">{clause.title.slice(0, 40)}</span>
              <span className="text-gray-400">{clause.section_number}</span>
            </div>
            <span className="text-gray-500 mt-1 block">
              {clause.clause_type.replace(/_/g, " ")} &middot; {(clause.confidence * 100).toFixed(0)}%
            </span>
          </button>
        ))}
        {selectedClause && (
          <div className="mt-4 p-3 bg-gray-50 rounded text-xs">
            <h4 className="font-semibold mb-1">{selectedClause.title}</h4>
            <p className="text-gray-600">{selectedClause.text.slice(0, 300)}...</p>
          </div>
        )}
      </div>
    </div>
  );
}
