import React, { useState, useEffect, useCallback } from "react";
import {
  ArrowLeft,
  FileText,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Clock,
  Edit3,
} from "lucide-react";
import { reviewFinding, getFindingHistory, updateFinding } from "../api/client";
import { SeverityBadge, FindingStatusBadge } from "./StatusBadge";
import { CATEGORY_LABELS } from "../types";
import type { Finding, ReviewAction } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

interface Props {
  finding: Finding;
  onBack: () => void;
}

export default function FindingDetail({ finding, onBack }: Props) {
  const [history, setHistory] = useState<{
    versions: Array<{
      version_number: number;
      title: string;
      severity: string;
      status: string;
      change_reason: string;
      changed_by: string;
      created_at: string;
    }>;
    reviews: Array<{
      action: string;
      reviewer_name: string;
      comments: string | null;
      revision_instructions: string | null;
      version_reviewed: number;
      created_at: string;
    }>;
  } | null>(null);
  const [reviewComment, setReviewComment] = useState("");
  const [revisionInstructions, setRevisionInstructions] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const h = await getFindingHistory(DEAL_ROOM_ID, finding.id);
      setHistory(h);
    } catch {
      /* best-effort */
    }
  }, [finding.id]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleReview = async (action: ReviewAction) => {
    setSubmitting(true);
    try {
      await reviewFinding(DEAL_ROOM_ID, finding.id, {
        action,
        comments: reviewComment || undefined,
        revision_instructions: revisionInstructions || undefined,
      });
      setReviewComment("");
      setRevisionInstructions("");
      await loadHistory();
    } catch (err) {
      alert(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Back button + header */}
      <button
        onClick={onBack}
        className="flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft className="h-4 w-4" /> Back to findings
      </button>

      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2">
              <SeverityBadge severity={finding.severity} />
              <FindingStatusBadge status={finding.status} />
              <span className="text-xs text-gray-400">v{finding.current_version}</span>
            </div>
            <h2 className="mt-2 text-xl font-bold text-gray-900">{finding.title}</h2>
            <p className="mt-1 text-sm text-gray-500">
              {CATEGORY_LABELS[finding.category]} &middot; Created by {finding.created_by}
            </p>
          </div>
        </div>

        {/* Description */}
        <div className="mt-4">
          <h3 className="text-sm font-semibold text-gray-700">Description</h3>
          <p className="mt-1 whitespace-pre-wrap text-sm text-gray-600">{finding.description}</p>
        </div>

        {/* Recommended action */}
        {finding.recommended_action && (
          <div className="mt-4 rounded-lg bg-blue-50 p-3">
            <h3 className="text-xs font-semibold uppercase text-blue-700">Recommended Action</h3>
            <p className="mt-1 text-sm text-blue-800">{finding.recommended_action}</p>
          </div>
        )}

        {/* Financial impact */}
        {(finding.financial_impact_low || finding.financial_impact_high) && (
          <div className="mt-4">
            <h3 className="text-sm font-semibold text-gray-700">Estimated Financial Impact</h3>
            <p className="text-sm text-gray-600">
              ${((finding.financial_impact_low ?? 0) / 1_000_000).toFixed(2)}M &ndash; $
              {((finding.financial_impact_high ?? 0) / 1_000_000).toFixed(2)}M
            </p>
          </div>
        )}
      </div>

      {/* Citation chain */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <h3 className="mb-3 text-sm font-semibold text-gray-900">
          Citations ({finding.citations.length})
        </h3>
        {finding.citations.length === 0 ? (
          <p className="text-sm text-gray-400">No citations attached.</p>
        ) : (
          <div className="space-y-3">
            {finding.citations.map((cite, i) => (
              <div
                key={i}
                className="rounded-lg border border-gray-100 bg-gray-50 p-3"
              >
                <div className="flex items-center gap-2 text-xs text-gray-500">
                  <FileText className="h-3.5 w-3.5" />
                  <span className="font-medium text-gray-700">{cite.filename}</span>
                  <span>&middot; Page {cite.page}</span>
                  {cite.paragraph != null && <span>&middot; Para {cite.paragraph}</span>}
                </div>
                <blockquote className="mt-2 border-l-2 border-legal-200 pl-3 text-sm italic text-gray-600">
                  &ldquo;{cite.exact_quote}&rdquo;
                </blockquote>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Cross-references */}
      {finding.cross_references.length > 0 && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-gray-900">Cross-References</h3>
          <ul className="space-y-2">
            {finding.cross_references.map((cr, i) => (
              <li key={i} className="flex items-center gap-2 text-sm text-gray-600">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                <span className="font-mono text-xs">{cr.related_finding_id.slice(0, 8)}</span>
                <span className="rounded bg-gray-100 px-1.5 py-0.5 text-xs">{cr.relationship}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Attorney review actions */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <h3 className="mb-3 text-sm font-semibold text-gray-900">Attorney Review</h3>
        <textarea
          value={reviewComment}
          onChange={(e) => setReviewComment(e.target.value)}
          placeholder="Comments..."
          rows={2}
          className="w-full rounded-lg border border-gray-300 p-2 text-sm focus:border-legal-600 focus:outline-none"
        />
        {finding.status === "in_review" && (
          <textarea
            value={revisionInstructions}
            onChange={(e) => setRevisionInstructions(e.target.value)}
            placeholder="Revision instructions (if requesting revision)..."
            rows={2}
            className="mt-2 w-full rounded-lg border border-gray-300 p-2 text-sm focus:border-legal-600 focus:outline-none"
          />
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          {finding.status === "draft" && (
            <ActionButton
              label="Submit for Review"
              icon={<Clock className="h-4 w-4" />}
              color="bg-blue-600 hover:bg-blue-700"
              onClick={() => handleReview("submitted")}
              disabled={submitting}
            />
          )}
          {finding.status === "in_review" && (
            <>
              <ActionButton
                label="Approve"
                icon={<CheckCircle className="h-4 w-4" />}
                color="bg-green-600 hover:bg-green-700"
                onClick={() => handleReview("approved")}
                disabled={submitting}
              />
              <ActionButton
                label="Request Revision"
                icon={<Edit3 className="h-4 w-4" />}
                color="bg-amber-600 hover:bg-amber-700"
                onClick={() => handleReview("revision_requested")}
                disabled={submitting || !revisionInstructions.trim()}
              />
              <ActionButton
                label="Reject"
                icon={<XCircle className="h-4 w-4" />}
                color="bg-red-600 hover:bg-red-700"
                onClick={() => handleReview("rejected")}
                disabled={submitting || !reviewComment.trim()}
              />
            </>
          )}
          {finding.status === "approved" && (
            <ActionButton
              label="Finalize"
              icon={<CheckCircle className="h-4 w-4" />}
              color="bg-emerald-600 hover:bg-emerald-700"
              onClick={() => handleReview("finalized")}
              disabled={submitting}
            />
          )}
        </div>
      </div>

      {/* Version / review history */}
      {history && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-gray-900">History</h3>
          <div className="space-y-2">
            {history.reviews.map((r, i) => (
              <div key={i} className="flex items-start gap-3 text-xs">
                <span className="mt-0.5 h-2 w-2 flex-shrink-0 rounded-full bg-legal-600" />
                <div>
                  <span className="font-medium">{r.reviewer_name}</span>{" "}
                  <span className="rounded bg-gray-100 px-1.5 py-0.5">{r.action}</span>
                  {r.comments && <p className="mt-0.5 text-gray-500">{r.comments}</p>}
                  <p className="text-gray-400">{new Date(r.created_at).toLocaleString()}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ActionButton({
  label,
  icon,
  color,
  onClick,
  disabled,
}: {
  label: string;
  icon: React.ReactNode;
  color: string;
  onClick: () => void;
  disabled: boolean;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium text-white disabled:opacity-50 ${color}`}
    >
      {icon}
      {label}
    </button>
  );
}
