import React, { useState } from "react";
import { api } from "../api/client";
import StatusBadge from "./StatusBadge";

export default function DecisionPanel() {
  const [applicationId, setApplicationId] = useState("");
  const [status, setStatus] = useState("approved");
  const [riskRating, setRiskRating] = useState("acceptable");
  const [approvedAmount, setApprovedAmount] = useState("");
  const [conditions, setConditions] = useState("");
  const [declineReasons, setDeclineReasons] = useState("");
  const [decidedBy, setDecidedBy] = useState("analyst");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const payload: Record<string, unknown> = {
        application_id: applicationId,
        status,
        risk_rating: riskRating,
        decided_by: decidedBy,
      };
      if (approvedAmount) payload.approved_amount = parseFloat(approvedAmount);
      if (conditions) payload.conditions = conditions.split("\n").filter(Boolean);
      if (declineReasons) payload.decline_reasons = declineReasons.split("\n").filter(Boolean);

      const res = await api.createDecision(payload);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create decision");
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async () => {
    if (!result?.id) return;
    setLoading(true);
    try {
      const res = await api.approveDecision(result.id as string, {
        approved_by: "vp_credit_officer",
        committee_notes: "Approved per credit committee review.",
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setLoading(false);
    }
  };

  const inputClass = "w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm text-gray-100 focus:outline-none focus:ring-2 focus:ring-credit-500";

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Credit Decision</h2>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <form onSubmit={handleCreate} className="bg-gray-800 rounded-lg p-6 border border-gray-700 space-y-4">
          <h3 className="text-lg font-semibold text-credit-400">Create Decision</h3>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Application ID *</label>
            <input value={applicationId} onChange={(e) => setApplicationId(e.target.value)} required className={inputClass} placeholder="paste application ID" />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Decision</label>
            <select value={status} onChange={(e) => setStatus(e.target.value)} className={inputClass}>
              <option value="approved">Approve</option>
              <option value="conditionally_approved">Conditionally Approve</option>
              <option value="declined">Decline</option>
              <option value="pending">Pending (send to committee)</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Risk Rating</label>
            <select value={riskRating} onChange={(e) => setRiskRating(e.target.value)} className={inputClass}>
              <option value="excellent">Excellent</option>
              <option value="good">Good</option>
              <option value="acceptable">Acceptable</option>
              <option value="watchlist">Watchlist</option>
              <option value="substandard">Substandard</option>
              <option value="doubtful">Doubtful</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Approved Amount ($)</label>
            <input type="number" value={approvedAmount} onChange={(e) => setApprovedAmount(e.target.value)} className={inputClass} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Conditions (one per line)</label>
            <textarea value={conditions} onChange={(e) => setConditions(e.target.value)} rows={3} className={inputClass} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Decline Reasons (one per line)</label>
            <textarea value={declineReasons} onChange={(e) => setDeclineReasons(e.target.value)} rows={2} className={inputClass} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Decided By</label>
            <input value={decidedBy} onChange={(e) => setDecidedBy(e.target.value)} className={inputClass} />
          </div>

          {error && <p className="text-red-400 text-sm">{error}</p>}

          <button type="submit" disabled={loading} className="bg-credit-600 hover:bg-credit-700 disabled:bg-gray-600 text-white px-5 py-2 rounded-lg text-sm">
            {loading ? "Processing..." : "Create Decision"}
          </button>
        </form>

        {result && (
          <div className="bg-gray-800 rounded-lg p-6 border border-gray-700 space-y-4">
            <h3 className="text-lg font-semibold text-credit-400">Decision Result</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between"><span className="text-gray-400">ID</span><span className="font-mono text-xs">{String(result.id)}</span></div>
              <div className="flex justify-between"><span className="text-gray-400">Status</span><StatusBadge value={result.status as string} /></div>
              <div className="flex justify-between"><span className="text-gray-400">Risk Rating</span>{result.risk_rating && <StatusBadge value={result.risk_rating as string} type="rating" />}</div>
              <div className="flex justify-between"><span className="text-gray-400">Approval Level</span><span>{String(result.approval_level || "N/A")}</span></div>
              <div className="flex justify-between"><span className="text-gray-400">Approved By</span><span>{String(result.approved_by || "Pending")}</span></div>
              {(result.conditions as string[])?.length > 0 && (
                <div>
                  <p className="text-gray-400 mb-1">Conditions:</p>
                  <ul className="list-disc pl-5 text-gray-300">
                    {(result.conditions as string[]).map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                </div>
              )}
            </div>

            {result.status === "pending" && (
              <button onClick={handleApprove} disabled={loading} className="bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-lg text-sm">
                Committee Approve
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
