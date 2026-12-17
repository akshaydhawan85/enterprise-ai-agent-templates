import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";
import type { AuthRequest, Review, AppealLetter, AuditEntry } from "../types";

interface Props {
  authId: string | null;
  onBack: () => void;
  onGenerateAppeal: (authId: string) => void;
}

interface DetailData {
  auth_request: AuthRequest;
  reviews: Review[];
  appeals: AppealLetter[];
  audit_trail: AuditEntry[];
}

export default function AuthDetail({ authId, onBack, onGenerateAppeal }: Props) {
  const [data, setData] = useState<DetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [checkingStatus, setCheckingStatus] = useState(false);

  useEffect(() => {
    if (!authId) return;
    setLoading(true);
    api
      .getAuthRequest(authId)
      .then((res) => {
        setData(res as unknown as DetailData);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)))
      .finally(() => setLoading(false));
  }, [authId]);

  const handleSubmit = async () => {
    if (!authId) return;
    setSubmitting(true);
    try {
      await api.submitAuthRequest(authId);
      const updated = await api.getAuthRequest(authId);
      setData(updated as unknown as DetailData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submit failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCheckStatus = async () => {
    if (!authId) return;
    setCheckingStatus(true);
    try {
      await api.checkAuthStatus(authId);
      const updated = await api.getAuthRequest(authId);
      setData(updated as unknown as DetailData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Status check failed");
    } finally {
      setCheckingStatus(false);
    }
  };

  if (!authId) {
    return (
      <div className="bg-gray-800 rounded p-6">
        <p className="text-gray-400">Select an auth request from the dashboard to view details.</p>
        <button onClick={onBack} className="text-clinical-500 hover:underline mt-4 text-sm">
          &larr; Back to Dashboard
        </button>
      </div>
    );
  }

  if (loading) return <div className="text-gray-400">Loading auth request details...</div>;
  if (error) {
    return (
      <div className="bg-red-900/50 border border-red-700 rounded p-4">
        <p className="text-red-300">{error}</p>
        <button onClick={onBack} className="text-clinical-500 hover:underline mt-2 text-sm">
          &larr; Back to Dashboard
        </button>
      </div>
    );
  }
  if (!data) return null;

  const auth = data.auth_request;
  const reviews = data.reviews || [];
  const appeals = data.appeals || [];
  const auditEntries = data.audit_trail || [];

  return (
    <div>
      <button onClick={onBack} className="text-sm text-clinical-500 hover:underline mb-4">
        &larr; Back to Dashboard
      </button>

      <div className="flex items-center gap-4 mb-6">
        <h2 className="text-2xl font-bold">Auth Request</h2>
        <StatusBadge type="auth" value={auth.status} />
        <StatusBadge type="urgency" value={auth.urgency} />
        {auth.payer_decision && <StatusBadge type="decision" value={auth.payer_decision} />}
      </div>

      <div className="text-sm text-gray-400 mb-6 font-mono">ID: {auth.id}</div>

      {/* Action Buttons */}
      <div className="flex gap-3 mb-6">
        {(auth.status === "draft" || auth.status === "appeal") && (
          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:bg-gray-600"
          >
            {submitting ? "Submitting..." : "Submit to Payer"}
          </button>
        )}
        {auth.status === "submitted" && (
          <button
            onClick={handleCheckStatus}
            disabled={checkingStatus}
            className="px-4 py-2 bg-yellow-600 text-white rounded hover:bg-yellow-700 disabled:bg-gray-600"
          >
            {checkingStatus ? "Checking..." : "Check Payer Status"}
          </button>
        )}
        {auth.status === "denied" && (
          <button
            onClick={() => onGenerateAppeal(auth.id)}
            className="px-4 py-2 bg-purple-600 text-white rounded hover:bg-purple-700"
          >
            Generate Appeal
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Patient Info */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Patient</h3>
          <div className="space-y-2 text-sm">
            <DetailRow label="Name" value={`${auth.patient.first_name} ${auth.patient.last_name}`} />
            <DetailRow label="DOB" value={auth.patient.date_of_birth} />
            <DetailRow label="Gender" value={auth.patient.gender || "--"} />
            <DetailRow label="MRN" value={auth.patient.mrn || "--"} />
          </div>
        </div>

        {/* Coverage */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Insurance Coverage</h3>
          <div className="space-y-2 text-sm">
            <DetailRow label="Payer" value={auth.coverage.payer_name} />
            <DetailRow label="Payer ID" value={auth.coverage.payer_id} />
            <DetailRow label="Member ID" value={auth.coverage.member_id} />
            <DetailRow label="Group" value={auth.coverage.group_number || "--"} />
            <DetailRow label="Plan Type" value={auth.coverage.plan_type || "--"} />
            <DetailRow label="In-Network" value={auth.coverage.in_network ? "Yes" : "No"} />
          </div>
        </div>

        {/* Diagnoses */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Diagnoses</h3>
          {auth.diagnoses.length === 0 ? (
            <p className="text-gray-400 text-sm">No diagnoses recorded</p>
          ) : (
            <div className="space-y-2">
              {auth.diagnoses.map((dx, i) => (
                <div key={i} className="flex justify-between text-sm">
                  <span className="font-mono text-clinical-500">{dx.icd10_code}</span>
                  <span className="text-gray-300">{dx.description}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Procedures / Medications */}
        <div className="bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Procedures & Medications</h3>
          {auth.procedures.length > 0 && (
            <div className="mb-3">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Procedures</p>
              {auth.procedures.map((proc, i) => (
                <div key={i} className="flex justify-between text-sm">
                  <span className="font-mono text-blue-400">{proc.cpt_code}</span>
                  <span className="text-gray-300">{proc.description}</span>
                </div>
              ))}
            </div>
          )}
          {auth.medications.length > 0 && (
            <div>
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Medications</p>
              {auth.medications.map((med, i) => (
                <div key={i} className="text-sm text-gray-300">
                  {med.name} {med.dosage && `(${med.dosage})`}
                </div>
              ))}
            </div>
          )}
          {auth.procedures.length === 0 && auth.medications.length === 0 && (
            <p className="text-gray-400 text-sm">No procedures or medications recorded</p>
          )}
        </div>

        {/* Medical Necessity */}
        {auth.medical_necessity && (
          <div className="bg-gray-800 rounded-lg p-6">
            <h3 className="text-lg font-semibold mb-4">Medical Necessity Assessment</h3>
            <div className="space-y-3">
              <div className="flex items-center gap-3">
                <span className="text-gray-400 text-sm">Score:</span>
                <StatusBadge type="mn-score" value={String(auth.medical_necessity.score)} />
              </div>
              <DetailRow label="Recommendation" value={auth.medical_necessity.recommendation} />
              {auth.medical_necessity.guideline_source && (
                <DetailRow label="Guideline" value={auth.medical_necessity.guideline_source} />
              )}
              {auth.medical_necessity.criteria_met.length > 0 && (
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Criteria Met</p>
                  <ul className="text-sm text-green-400 space-y-1">
                    {auth.medical_necessity.criteria_met.map((c, i) => (
                      <li key={i}>+ {c}</li>
                    ))}
                  </ul>
                </div>
              )}
              {auth.medical_necessity.criteria_not_met.length > 0 && (
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Criteria Not Met</p>
                  <ul className="text-sm text-red-400 space-y-1">
                    {auth.medical_necessity.criteria_not_met.map((c, i) => (
                      <li key={i}>- {c}</li>
                    ))}
                  </ul>
                </div>
              )}
              {auth.medical_necessity.clinical_rationale && (
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Clinical Rationale</p>
                  <p className="text-sm text-gray-300">{auth.medical_necessity.clinical_rationale}</p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Rule Match */}
        {auth.rule_match && (
          <div className="bg-gray-800 rounded-lg p-6">
            <h3 className="text-lg font-semibold mb-4">Payer Rule Match</h3>
            <div className="space-y-2 text-sm">
              <DetailRow label="Prior Auth Required" value={auth.rule_match.requires_prior_auth ? "Yes" : "No"} />
              <DetailRow label="Overall Pass" value={auth.rule_match.overall_pass ? "Yes" : "No"} />
              <DetailRow label="Action" value={auth.rule_match.recommended_action || "--"} />
              {auth.rule_match.step_therapy && (
                <div className="mt-2">
                  <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Step Therapy</p>
                  <DetailRow
                    label="Compliant"
                    value={auth.rule_match.step_therapy.compliant ? "Yes" : "No"}
                  />
                  {auth.rule_match.step_therapy.missing_drugs.length > 0 && (
                    <p className="text-red-400 text-xs mt-1">
                      Missing: {auth.rule_match.step_therapy.missing_drugs.join(", ")}
                    </p>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Payer Reference */}
        {auth.payer_reference_number && (
          <div className="bg-gray-800 rounded-lg p-6">
            <h3 className="text-lg font-semibold mb-4">Payer Response</h3>
            <div className="space-y-2 text-sm">
              <DetailRow label="Reference #" value={auth.payer_reference_number} />
              {auth.payer_decision && <DetailRow label="Decision" value={auth.payer_decision} />}
              {auth.denial_reasons.length > 0 && (
                <div>
                  <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Denial Reasons</p>
                  <ul className="text-sm text-red-400 space-y-1">
                    {auth.denial_reasons.map((r, i) => (
                      <li key={i}>{r.replace(/_/g, " ")}</li>
                    ))}
                  </ul>
                </div>
              )}
              <DetailRow label="Appeal Count" value={String(auth.appeal_count)} />
            </div>
          </div>
        )}

        {/* Clinical Notes */}
        {auth.clinical_notes && (
          <div className="bg-gray-800 rounded-lg p-6 col-span-2">
            <h3 className="text-lg font-semibold mb-4">Clinical Notes</h3>
            <p className="text-sm text-gray-300 whitespace-pre-wrap">{auth.clinical_notes}</p>
          </div>
        )}

        {/* Agent Reasoning */}
        {auth.agent_reasoning && (
          <div className="bg-gray-800 rounded-lg p-6 col-span-2">
            <h3 className="text-lg font-semibold mb-4">Agent Reasoning</h3>
            <div className="bg-gray-900 rounded p-4 font-mono text-sm text-gray-300 whitespace-pre-wrap max-h-80 overflow-y-auto">
              {auth.agent_reasoning}
            </div>
          </div>
        )}
      </div>

      {/* Reviews */}
      {reviews.length > 0 && (
        <div className="mt-6 bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Reviews ({reviews.length})</h3>
          <div className="space-y-4">
            {reviews.map((review) => (
              <div key={review.id} className="bg-gray-900 rounded p-4">
                <div className="flex justify-between items-center mb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium">{review.reviewer}</span>
                    <span className="text-xs bg-gray-700 rounded px-2 py-0.5">{review.action}</span>
                  </div>
                  <span className="text-xs text-gray-500">
                    {new Date(review.timestamp).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm text-gray-300">{review.reasoning}</p>
                {review.confidence_score > 0 && (
                  <p className="text-xs text-gray-500 mt-1">
                    Confidence: {(review.confidence_score * 100).toFixed(0)}%
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Appeals */}
      {appeals.length > 0 && (
        <div className="mt-6 bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Appeals ({appeals.length})</h3>
          <div className="space-y-4">
            {appeals.map((appeal) => (
              <div key={appeal.id} className="bg-gray-900 rounded p-4">
                <div className="flex justify-between items-center mb-2">
                  <span className="text-sm font-medium">Appeal #{appeal.appeal_number}</span>
                  <span className="text-xs text-gray-500">
                    {new Date(appeal.generated_at).toLocaleString()}
                  </span>
                </div>
                <div className="text-sm text-gray-300 whitespace-pre-wrap max-h-40 overflow-y-auto">
                  {appeal.full_letter.substring(0, 500)}
                  {appeal.full_letter.length > 500 && "..."}
                </div>
                {appeal.peer_reviewed_references.length > 0 && (
                  <details className="mt-2">
                    <summary className="text-xs text-gray-500 cursor-pointer">
                      References ({appeal.peer_reviewed_references.length})
                    </summary>
                    <ul className="mt-1 text-xs text-gray-400 space-y-1">
                      {appeal.peer_reviewed_references.map((ref, i) => (
                        <li key={i}>{ref}</li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Audit Trail */}
      {auditEntries.length > 0 && (
        <div className="mt-6 bg-gray-800 rounded-lg p-6">
          <h3 className="text-lg font-semibold mb-4">Audit Trail ({auditEntries.length})</h3>
          <div className="space-y-2">
            {auditEntries.map((entry) => (
              <div key={entry.id} className="flex items-center gap-4 text-sm py-1 border-b border-gray-700/50">
                <span className="text-gray-500 w-40">{new Date(entry.timestamp).toLocaleString()}</span>
                <span className="font-mono text-xs bg-gray-700 rounded px-2 py-0.5">{entry.action}</span>
                <span className="text-gray-400">{entry.actor}</span>
                {entry.entry_hash && (
                  <span className="text-xs text-gray-600 font-mono ml-auto">
                    {entry.entry_hash.substring(0, 12)}...
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <span className="text-gray-400">{label}</span>
      <span className="text-gray-200">{value}</span>
    </div>
  );
}
