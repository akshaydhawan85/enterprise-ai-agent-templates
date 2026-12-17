import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import type { PayerSummary, PayerRule } from "../types";

export default function PayerRulesView() {
  const [payers, setPayers] = useState<PayerSummary[]>([]);
  const [selectedPayer, setSelectedPayer] = useState<string | null>(null);
  const [rules, setRules] = useState<PayerRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [rulesLoading, setRulesLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listPayerRules()
      .then((res) => {
        setPayers((res as Record<string, unknown>).payers as PayerSummary[]);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleSelectPayer = async (payerId: string) => {
    setSelectedPayer(payerId);
    setRulesLoading(true);
    try {
      const res = await api.getPayerRules(payerId);
      setRules((res as Record<string, unknown>).rules as PayerRule[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRulesLoading(false);
    }
  };

  if (loading) return <div className="text-gray-400">Loading payer rules...</div>;

  if (error) {
    return (
      <div className="bg-gray-800 rounded p-6">
        <h2 className="text-xl font-bold mb-2">Payer Rules</h2>
        <p className="text-gray-400">
          Connect the backend API to see payer rules. Start the FastAPI server on port 8000.
        </p>
      </div>
    );
  }

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Payer Authorization Rules</h2>

      {/* Payer Cards */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        {payers.map((payer) => (
          <button
            key={payer.payer_id}
            onClick={() => handleSelectPayer(payer.payer_id)}
            className={`p-4 rounded-lg text-left transition-colors ${
              selectedPayer === payer.payer_id
                ? "bg-clinical-600 ring-2 ring-clinical-500"
                : "bg-gray-800 hover:bg-gray-700"
            }`}
          >
            <div className="text-lg font-bold">{payer.payer_name}</div>
            <div className="text-sm text-gray-300 mt-1">
              {payer.total_rules} rule{payer.total_rules !== 1 ? "s" : ""}
            </div>
            <div className="text-xs text-gray-400 font-mono mt-1">{payer.payer_id}</div>
          </button>
        ))}
      </div>

      {/* Rules Detail */}
      {selectedPayer && (
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">
            Rules for {payers.find((p) => p.payer_id === selectedPayer)?.payer_name}
          </h3>
          {rulesLoading ? (
            <div className="text-gray-400">Loading rules...</div>
          ) : rules.length === 0 ? (
            <p className="text-gray-400 text-sm">No rules configured for this payer.</p>
          ) : (
            <div className="space-y-4">
              {rules.map((rule) => (
                <div key={rule.id} className="bg-gray-900 rounded-lg p-5">
                  <div className="flex justify-between items-start mb-3">
                    <div>
                      <span className="text-sm font-bold text-white">
                        {rule.service_type.replace(/_/g, " ").toUpperCase()}
                      </span>
                      <span className="ml-2 text-xs bg-gray-700 rounded px-2 py-0.5">
                        {rule.requires_prior_auth ? "PA REQUIRED" : "NO PA"}
                      </span>
                    </div>
                    <span className="text-xs text-gray-500 font-mono">{rule.id.substring(0, 8)}</span>
                  </div>

                  <div className="grid grid-cols-2 gap-4 text-sm">
                    {/* Codes */}
                    {rule.cpt_codes.length > 0 && (
                      <div>
                        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">CPT Codes</p>
                        <div className="flex flex-wrap gap-1">
                          {rule.cpt_codes.map((code) => (
                            <span key={code} className="bg-blue-900/50 text-blue-300 px-2 py-0.5 rounded text-xs font-mono">
                              {code}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                    {rule.icd10_codes.length > 0 && (
                      <div>
                        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">ICD-10 Codes</p>
                        <div className="flex flex-wrap gap-1">
                          {rule.icd10_codes.map((code) => (
                            <span key={code} className="bg-green-900/50 text-green-300 px-2 py-0.5 rounded text-xs font-mono">
                              {code}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Medical Necessity Criteria */}
                    {rule.medical_necessity_criteria.length > 0 && (
                      <div className="col-span-2">
                        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Medical Necessity Criteria</p>
                        <ul className="text-gray-300 space-y-1">
                          {rule.medical_necessity_criteria.map((c, i) => (
                            <li key={i} className="text-xs">- {c}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Step Therapy */}
                    {rule.step_therapy_required && (
                      <div className="col-span-2">
                        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">
                          Step Therapy Required
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {rule.step_therapy_drugs.map((drug) => (
                            <span key={drug} className="bg-purple-900/50 text-purple-300 px-2 py-0.5 rounded text-xs">
                              {drug}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Documentation */}
                    {rule.documentation_required.length > 0 && (
                      <div className="col-span-2">
                        <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Required Documentation</p>
                        <ul className="text-gray-300 space-y-1">
                          {rule.documentation_required.map((d, i) => (
                            <li key={i} className="text-xs">- {d}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Additional Details */}
                    <div className="col-span-2 flex gap-6 text-xs text-gray-400">
                      {rule.quantity_limit && <span>Qty Limit: {rule.quantity_limit}</span>}
                      <span>Turnaround: {rule.turnaround_hours}h</span>
                      {rule.notes && <span>{rule.notes}</span>}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
