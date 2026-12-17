import { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import { fetchPendingReviews, approveAssessment } from "../api/client";
import type { AssessmentOut, ApproveRequest } from "../types";
import { AssessmentStatusBadge, ImpactBadge } from "./StatusBadge";
import {
  CheckCircle,
  XCircle,
  Loader2,
  Filter,
  Inbox,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Pending four-eyes reviews with inline approve/reject actions.
   Supports filtering by reviewer username.
   ----------------------------------------------------------------------- */

export default function ReviewQueue() {
  const [reviews, setReviews] = useState<AssessmentOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reviewerFilter, setReviewerFilter] = useState("");

  // Inline approval state per assessment
  const [activeApproval, setActiveApproval] = useState<{
    id: string;
    action: "approve" | "reject";
  } | null>(null);
  const [approvalReviewer, setApprovalReviewer] = useState("");
  const [approvalComment, setApprovalComment] = useState("");
  const [approvalLoading, setApprovalLoading] = useState(false);
  const [approvalError, setApprovalError] = useState<string | null>(null);

  const loadReviews = useCallback(async () => {
    try {
      setLoading(true);
      const data = await fetchPendingReviews(
        reviewerFilter.trim() || undefined,
      );
      setReviews(data);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load reviews");
    } finally {
      setLoading(false);
    }
  }, [reviewerFilter]);

  useEffect(() => {
    loadReviews();
  }, [loadReviews]);

  async function handleAction(assessmentId: string) {
    if (!approvalReviewer.trim()) {
      setApprovalError("Reviewer username is required.");
      return;
    }
    if (activeApproval?.action === "reject" && !approvalComment.trim()) {
      setApprovalError("Comment is required for rejection.");
      return;
    }

    setApprovalLoading(true);
    setApprovalError(null);

    try {
      const req: ApproveRequest = {
        reviewer: approvalReviewer.trim(),
        comment:
          (activeApproval?.action === "reject" ? "[REJECTED] " : "") +
          (approvalComment.trim() || ""),
      };
      await approveAssessment(assessmentId, req);
      setActiveApproval(null);
      setApprovalReviewer("");
      setApprovalComment("");
      await loadReviews();
    } catch (err: unknown) {
      if (typeof err === "object" && err !== null && "response" in err) {
        const axErr = err as { response?: { data?: { detail?: string } } };
        setApprovalError(
          axErr.response?.data?.detail ?? "Action failed.",
        );
      } else {
        setApprovalError("Network error.");
      }
    } finally {
      setApprovalLoading(false);
    }
  }

  if (loading && reviews.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-600 border-t-transparent" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">Error</p>
        <p className="mt-1 text-xs text-red-600">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Filter bar */}
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-gray-400" />
          <label className="text-xs font-medium text-gray-600">
            Filter by reviewer:
          </label>
          <input
            type="text"
            value={reviewerFilter}
            onChange={(e) => setReviewerFilter(e.target.value)}
            placeholder="Username (excludes own)"
            className="w-48 rounded-lg border border-gray-300 px-3 py-1.5 text-xs shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
          <button
            onClick={loadReviews}
            className="rounded-lg bg-gray-100 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-200"
          >
            Apply
          </button>
        </div>
        <span className="text-xs text-gray-400">
          {reviews.length} pending review{reviews.length !== 1 ? "s" : ""}
        </span>
      </div>

      {/* Review cards */}
      {reviews.length === 0 ? (
        <div className="rounded-xl border border-gray-200 bg-white p-12 text-center shadow-sm">
          <Inbox className="mx-auto h-12 w-12 text-gray-300" />
          <p className="mt-4 text-sm font-medium text-gray-700">
            No pending reviews
          </p>
          <p className="mt-1 text-xs text-gray-400">
            All assessments have been reviewed. Check back later.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {reviews.map((assessment) => (
            <div
              key={assessment.id}
              className="rounded-xl border border-gray-200 bg-white shadow-sm"
            >
              <div className="flex items-start justify-between p-5">
                <div className="flex-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <Link
                      to={`/assessments/${assessment.id}`}
                      className="text-sm font-semibold text-brand-600 hover:underline"
                    >
                      {assessment.business_area}
                    </Link>
                    <ImpactBadge score={assessment.impact_score} />
                    <AssessmentStatusBadge status={assessment.status} />
                  </div>

                  <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-gray-500">
                    <span>
                      Created by:{" "}
                      <strong className="text-gray-700">
                        {assessment.created_by}
                      </strong>
                    </span>
                    <span>
                      {new Date(assessment.created_at).toLocaleDateString()}
                    </span>
                    <span className="font-mono text-gray-400">
                      {assessment.id.slice(0, 8)}...
                    </span>
                  </div>

                  {assessment.impact_score >= 4 && (
                    <p className="mt-2 text-[10px] font-medium uppercase tracking-wider text-red-600">
                      High-impact: requires senior reviewer
                    </p>
                  )}

                  {/* Reasoning summary */}
                  {assessment.reasoning_chain.length > 0 && (
                    <div className="mt-3 rounded-lg bg-gray-50 p-3">
                      <p className="text-[10px] font-medium uppercase tracking-wider text-gray-400">
                        Reasoning ({assessment.reasoning_chain.length} steps)
                      </p>
                      <p className="mt-1 text-xs text-gray-600">
                        {assessment.reasoning_chain[0]?.description}
                        {assessment.reasoning_chain.length > 1 && (
                          <span className="text-gray-400">
                            {" "}
                            ... +{assessment.reasoning_chain.length - 1} more
                          </span>
                        )}
                      </p>
                    </div>
                  )}
                </div>

                <div className="ml-4 flex flex-shrink-0 gap-2">
                  {activeApproval?.id === assessment.id ? (
                    <button
                      onClick={() => {
                        setActiveApproval(null);
                        setApprovalError(null);
                      }}
                      className="rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-50"
                    >
                      Cancel
                    </button>
                  ) : (
                    <>
                      <button
                        onClick={() => {
                          setActiveApproval({
                            id: assessment.id,
                            action: "approve",
                          });
                          setApprovalError(null);
                          setApprovalReviewer("");
                          setApprovalComment("");
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-green-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-green-700"
                      >
                        <CheckCircle className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        onClick={() => {
                          setActiveApproval({
                            id: assessment.id,
                            action: "reject",
                          });
                          setApprovalError(null);
                          setApprovalReviewer("");
                          setApprovalComment("");
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-4 py-1.5 text-xs font-medium text-white hover:bg-red-700"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Inline approval form */}
              {activeApproval?.id === assessment.id && (
                <div className="border-t border-gray-100 bg-gray-50 p-5">
                  <p className="mb-3 text-xs font-semibold text-gray-700">
                    {activeApproval.action === "approve"
                      ? "Approve"
                      : "Reject"}{" "}
                    this assessment
                  </p>
                  {approvalError && (
                    <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2">
                      <p className="text-xs text-red-700">{approvalError}</p>
                    </div>
                  )}
                  <div className="flex flex-wrap items-end gap-3">
                    <div className="min-w-[200px] flex-1">
                      <label className="block text-xs font-medium text-gray-600">
                        Your Username <span className="text-red-500">*</span>
                      </label>
                      <input
                        type="text"
                        value={approvalReviewer}
                        onChange={(e) =>
                          setApprovalReviewer(e.target.value)
                        }
                        placeholder="reviewer_username"
                        className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-1.5 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                      />
                    </div>
                    <div className="min-w-[200px] flex-1">
                      <label className="block text-xs font-medium text-gray-600">
                        Comment{" "}
                        {activeApproval.action === "reject"
                          ? "(required)"
                          : "(optional)"}
                      </label>
                      <input
                        type="text"
                        value={approvalComment}
                        onChange={(e) =>
                          setApprovalComment(e.target.value)
                        }
                        placeholder={
                          activeApproval.action === "reject"
                            ? "Reason for rejection"
                            : "Optional notes"
                        }
                        className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-1.5 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                      />
                    </div>
                    <button
                      onClick={() => handleAction(assessment.id)}
                      disabled={approvalLoading || !approvalReviewer.trim()}
                      className={`inline-flex items-center gap-2 rounded-lg px-5 py-1.5 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50 ${
                        activeApproval.action === "approve"
                          ? "bg-green-600 hover:bg-green-700"
                          : "bg-red-600 hover:bg-red-700"
                      }`}
                    >
                      {approvalLoading && (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      )}
                      Confirm
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
