import { useEffect, useState, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import {
  fetchAssessment,
  fetchAuditTrail,
  fetchActionItems,
  approveAssessment,
} from "../api/client";
import type {
  AssessmentOut,
  AuditEntryOut,
  ActionItemOut,
  ApproveRequest,
} from "../types";
import { AssessmentStatus } from "../types";
import {
  AssessmentStatusBadge,
  ImpactBadge,
  ConfidenceBar,
  PriorityBadge,
  ActionStatusBadge,
} from "./StatusBadge";
import { usePolling } from "../hooks/usePolling";
import {
  ArrowLeft,
  CheckCircle,
  XCircle,
  Loader2,
  X,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Full assessment detail view:
   - Impact score + status header
   - Reasoning chain (numbered steps with evidence and confidence bars)
   - Action items table
   - Audit trail for this assessment
   - Approve / Reject buttons with comment modal (for PENDING_REVIEW)
   ----------------------------------------------------------------------- */

export default function AssessmentDetail() {
  const { id } = useParams<{ id: string }>();
  const [assessment, setAssessment] = useState<AssessmentOut | null>(null);
  const [auditEntries, setAuditEntries] = useState<AuditEntryOut[]>([]);
  const [actionItems, setActionItems] = useState<ActionItemOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Approval modal state
  const [showApproveModal, setShowApproveModal] = useState(false);
  const [approveAction, setApproveAction] = useState<"approve" | "reject">(
    "approve",
  );
  const [reviewer, setReviewer] = useState("");
  const [comment, setComment] = useState("");
  const [approving, setApproving] = useState(false);
  const [approveError, setApproveError] = useState<string | null>(null);
  const [approveSuccess, setApproveSuccess] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!id) return;
    try {
      const [assessRes, auditRes] = await Promise.all([
        fetchAssessment(id),
        fetchAuditTrail("assessment", id),
      ]);
      setAssessment(assessRes);
      setAuditEntries(auditRes);
      setError(null);

      // Try to fetch action items (endpoint may not exist yet)
      try {
        const items = await fetchActionItems(id);
        setActionItems(items);
      } catch {
        // Action items endpoint not available, leave empty
      }
    } catch (err: unknown) {
      const msg =
        err instanceof Error ? err.message : "Failed to load assessment";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Poll while status is DRAFT (analysis may be in progress)
  usePolling(loadData, 3000, assessment?.status === AssessmentStatus.DRAFT);

  function openApproveModal(action: "approve" | "reject") {
    setApproveAction(action);
    setShowApproveModal(true);
    setApproveError(null);
    setApproveSuccess(null);
    setReviewer("");
    setComment("");
  }

  async function handleApprove() {
    if (!id || !reviewer.trim()) {
      setApproveError("Reviewer username is required.");
      return;
    }
    setApproveError(null);
    setApproveSuccess(null);
    setApproving(true);

    try {
      const req: ApproveRequest = {
        reviewer: reviewer.trim(),
        comment:
          (approveAction === "reject" ? "[REJECTED] " : "") +
          (comment.trim() || undefined || ""),
      };
      const res = await approveAssessment(id, req);
      setApproveSuccess(res.message);
      setShowApproveModal(false);
      await loadData();
    } catch (err: unknown) {
      if (typeof err === "object" && err !== null && "response" in err) {
        const axErr = err as { response?: { data?: { detail?: string } } };
        setApproveError(
          axErr.response?.data?.detail ?? "Approval failed.",
        );
      } else {
        setApproveError("Network error.");
      }
    } finally {
      setApproving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-600 border-t-transparent" />
      </div>
    );
  }

  if (error || !assessment) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">
          Error loading assessment
        </p>
        <p className="mt-1 text-xs text-red-600">{error ?? "Not found"}</p>
        <Link
          to="/assessments"
          className="mt-3 inline-block text-xs text-brand-600 hover:underline"
        >
          Back to assessments
        </Link>
      </div>
    );
  }

  const impactColor =
    assessment.impact_score <= 2
      ? "border-green-300 bg-green-50"
      : assessment.impact_score === 3
        ? "border-yellow-300 bg-yellow-50"
        : assessment.impact_score === 4
          ? "border-orange-300 bg-orange-50"
          : "border-red-300 bg-red-50";

  const isPendingReview =
    assessment.status === AssessmentStatus.PENDING_REVIEW;

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link
        to="/assessments"
        className="inline-flex items-center gap-1 text-xs text-gray-500 hover:text-brand-600"
      >
        <ArrowLeft className="h-4 w-4" />
        All Assessments
      </Link>

      {/* Success banner */}
      {approveSuccess && (
        <div className="rounded-lg border border-green-200 bg-green-50 px-4 py-3">
          <p className="text-sm text-green-700">{approveSuccess}</p>
        </div>
      )}

      {/* ---- Header Card ---- */}
      <div className={`rounded-xl border-2 p-6 ${impactColor}`}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-gray-900">
              {assessment.business_area}
            </h2>
            <p className="mt-1 font-mono text-xs text-gray-500">
              ID: {assessment.id}
            </p>
            <p className="text-xs text-gray-500">
              Regulation ID: {assessment.regulation_id}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <ImpactBadge score={assessment.impact_score} />
            <AssessmentStatusBadge status={assessment.status} />
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div>
            <p className="text-[10px] font-medium uppercase tracking-wider text-gray-500">
              Created By
            </p>
            <p className="mt-0.5 text-sm font-medium text-gray-800">
              {assessment.created_by}
            </p>
          </div>
          <div>
            <p className="text-[10px] font-medium uppercase tracking-wider text-gray-500">
              Reviewed By
            </p>
            <p className="mt-0.5 text-sm font-medium text-gray-800">
              {assessment.reviewed_by ?? "Not yet reviewed"}
            </p>
          </div>
          <div>
            <p className="text-[10px] font-medium uppercase tracking-wider text-gray-500">
              Created
            </p>
            <p className="mt-0.5 text-sm text-gray-800">
              {new Date(assessment.created_at).toLocaleString()}
            </p>
          </div>
          <div>
            <p className="text-[10px] font-medium uppercase tracking-wider text-gray-500">
              Updated
            </p>
            <p className="mt-0.5 text-sm text-gray-800">
              {new Date(assessment.updated_at).toLocaleString()}
            </p>
          </div>
        </div>

        {/* Approve / Reject buttons */}
        {isPendingReview && (
          <div className="mt-5 flex gap-3 border-t border-gray-200/50 pt-4">
            <button
              onClick={() => openApproveModal("approve")}
              className="inline-flex items-center gap-2 rounded-lg bg-green-600 px-5 py-2 text-sm font-medium text-white hover:bg-green-700"
            >
              <CheckCircle className="h-4 w-4" />
              Approve
            </button>
            <button
              onClick={() => openApproveModal("reject")}
              className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-5 py-2 text-sm font-medium text-white hover:bg-red-700"
            >
              <XCircle className="h-4 w-4" />
              Reject
            </button>
          </div>
        )}
      </div>

      {/* ---- Reasoning Chain ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h3 className="text-sm font-semibold text-gray-700">
          Reasoning Chain
          <span className="ml-2 text-xs font-normal text-gray-400">
            {assessment.reasoning_chain.length} step
            {assessment.reasoning_chain.length !== 1 ? "s" : ""}
          </span>
        </h3>

        {assessment.reasoning_chain.length === 0 ? (
          <div className="mt-4 flex items-center gap-3 rounded-lg bg-gray-50 p-4">
            <div className="h-5 w-5 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
            <p className="text-sm text-gray-500">
              Analysis in progress. This page will update automatically.
            </p>
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            {assessment.reasoning_chain
              .sort((a, b) => a.step - b.step)
              .map((step) => (
                <div
                  key={step.step}
                  className="relative border-l-2 border-brand-200 pl-6"
                >
                  {/* Step number dot */}
                  <div className="absolute -left-[9px] top-0 flex h-4 w-4 items-center justify-center rounded-full bg-brand-600 text-[10px] font-bold text-white">
                    {step.step}
                  </div>

                  <div>
                    <p className="text-sm font-medium text-gray-800">
                      {step.description}
                    </p>
                    {step.evidence && (
                      <div className="mt-2 rounded-lg bg-gray-50 p-3">
                        <p className="text-[10px] font-medium uppercase tracking-wider text-gray-400">
                          Evidence
                        </p>
                        <p className="mt-1 whitespace-pre-wrap text-xs text-gray-600">
                          {step.evidence}
                        </p>
                      </div>
                    )}
                    <div className="mt-2">
                      <ConfidenceBar value={step.confidence} />
                    </div>
                  </div>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* ---- Action Items ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h3 className="text-sm font-semibold text-gray-700">
          Action Items
          <span className="ml-2 text-xs font-normal text-gray-400">
            {actionItems.length} item{actionItems.length !== 1 ? "s" : ""}
          </span>
        </h3>

        {actionItems.length === 0 ? (
          <p className="mt-4 text-xs text-gray-400">
            No action items recorded for this assessment.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-gray-100 text-gray-500">
                  <th className="pb-2 pr-4 font-medium">Description</th>
                  <th className="pb-2 pr-4 font-medium">Owner</th>
                  <th className="pb-2 pr-4 font-medium">Deadline</th>
                  <th className="pb-2 pr-4 font-medium">Priority</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {actionItems.map((item) => {
                  const isOverdue =
                    item.deadline &&
                    new Date(item.deadline) < new Date() &&
                    item.status !== "completed" &&
                    item.status !== "cancelled";
                  return (
                    <tr key={item.id} className="hover:bg-gray-50">
                      <td className="max-w-sm py-2.5 pr-4 text-gray-800">
                        {item.description}
                      </td>
                      <td className="py-2.5 pr-4 text-gray-600">
                        {item.owner}
                      </td>
                      <td
                        className={`py-2.5 pr-4 ${isOverdue ? "font-semibold text-red-600" : "text-gray-600"}`}
                      >
                        {new Date(item.deadline).toLocaleDateString()}
                        {isOverdue && (
                          <span className="ml-1 text-[10px] uppercase">
                            overdue
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 pr-4">
                        <PriorityBadge priority={item.priority} />
                      </td>
                      <td className="py-2.5">
                        <ActionStatusBadge status={item.status} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ---- Audit Trail ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h3 className="text-sm font-semibold text-gray-700">
          Audit Trail
          <span className="ml-2 text-xs font-normal text-gray-400">
            {auditEntries.length} entr
            {auditEntries.length !== 1 ? "ies" : "y"}
          </span>
        </h3>

        {auditEntries.length === 0 ? (
          <p className="mt-4 text-xs text-gray-400">
            No audit entries recorded yet.
          </p>
        ) : (
          <div className="mt-4 space-y-4">
            {auditEntries.map((entry, idx) => (
              <div
                key={entry.id}
                className="relative border-l-2 border-gray-200 pl-6"
              >
                <div className="absolute -left-[5px] top-1 h-2.5 w-2.5 rounded-full bg-gray-400" />
                <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
                  <span className="rounded bg-gray-100 px-2 py-0.5 font-mono text-xs font-medium text-gray-700">
                    {entry.action}
                  </span>
                  <span className="text-xs text-gray-600">
                    by {entry.actor}
                  </span>
                  <span className="text-xs text-gray-400">
                    {new Date(entry.timestamp).toLocaleString()}
                  </span>
                </div>
                <div className="mt-1 flex gap-3 text-[10px] font-mono text-gray-400">
                  <span title={entry.current_hash}>
                    Hash: {entry.current_hash.slice(0, 16)}...
                  </span>
                  {entry.previous_hash && (
                    <span title={entry.previous_hash}>
                      Prev: {entry.previous_hash.slice(0, 16)}...
                    </span>
                  )}
                  {!entry.previous_hash && idx === 0 && (
                    <span className="italic">genesis</span>
                  )}
                </div>
                {entry.details && (
                  <p className="mt-1 max-w-lg truncate text-xs text-gray-500">
                    {JSON.stringify(entry.details)}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ---- Approve/Reject Modal ---- */}
      {showApproveModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="mx-4 w-full max-w-md rounded-xl border border-gray-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-900">
                {approveAction === "approve"
                  ? "Approve Assessment"
                  : "Reject Assessment"}
              </h3>
              <button
                onClick={() => setShowApproveModal(false)}
                className="rounded-md p-1 text-gray-400 hover:text-gray-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <p className="mt-2 text-xs text-gray-500">
              Four-eyes approval: the reviewer must be a different person from
              the creator ({assessment.created_by}).
              {assessment.impact_score >= 4 &&
                " High-impact assessments require a senior reviewer."}
            </p>

            {approveError && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2">
                <p className="text-xs text-red-700">{approveError}</p>
              </div>
            )}

            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Reviewer Username <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  value={reviewer}
                  onChange={(e) => setReviewer(e.target.value)}
                  placeholder="e.g., compliance_head"
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                  autoFocus
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Comment{" "}
                  {approveAction === "reject" ? (
                    <span className="text-red-500">*</span>
                  ) : (
                    "(optional)"
                  )}
                </label>
                <textarea
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  rows={3}
                  placeholder={
                    approveAction === "reject"
                      ? "Reason for rejection..."
                      : "Approval notes..."
                  }
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
            </div>

            <div className="mt-5 flex justify-end gap-3">
              <button
                onClick={() => setShowApproveModal(false)}
                className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                onClick={handleApprove}
                disabled={
                  approving ||
                  !reviewer.trim() ||
                  (approveAction === "reject" && !comment.trim())
                }
                className={`inline-flex items-center gap-2 rounded-lg px-5 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50 ${
                  approveAction === "approve"
                    ? "bg-green-600 hover:bg-green-700"
                    : "bg-red-600 hover:bg-red-700"
                }`}
              >
                {approving && <Loader2 className="h-4 w-4 animate-spin" />}
                {approveAction === "approve" ? "Approve" : "Reject"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
