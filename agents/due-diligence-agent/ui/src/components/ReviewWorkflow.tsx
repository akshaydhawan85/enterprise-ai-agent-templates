import React, { useState, useCallback, useEffect } from "react";
import {
  Eye,
  CheckCircle,
  XCircle,
  Edit3,
  Clock,
  ChevronRight,
  ArrowRight,
} from "lucide-react";
import { listFindings, reviewFinding } from "../api/client";
import { SeverityBadge, FindingStatusBadge } from "./StatusBadge";
import { CATEGORY_LABELS } from "../types";
import type { Finding, FindingStatus, ReviewAction } from "../types";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

const WORKFLOW_STAGES: { status: FindingStatus; label: string; color: string }[] = [
  { status: "draft", label: "Draft", color: "bg-gray-300" },
  { status: "in_review", label: "In Review", color: "bg-blue-500" },
  { status: "approved", label: "Approved", color: "bg-green-500" },
  { status: "final", label: "Final", color: "bg-emerald-600" },
];

export default function ReviewWorkflow() {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedStage, setSelectedStage] = useState<FindingStatus>("in_review");

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listFindings(DEAL_ROOM_ID);
      setFindings(data);
    } catch {
      /* best-effort */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15_000);
    return () => clearInterval(interval);
  }, [fetchData]);

  const stageFindings = findings.filter((f) => f.status === selectedStage);

  const stageCounts: Record<string, number> = {};
  for (const f of findings) {
    stageCounts[f.status] = (stageCounts[f.status] ?? 0) + 1;
  }

  const handleQuickAction = async (findingId: string, action: ReviewAction, comments = "") => {
    try {
      await reviewFinding(DEAL_ROOM_ID, findingId, { action, comments });
      await fetchData();
    } catch (err) {
      alert(err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">Attorney Review Queue</h2>

      {/* Workflow pipeline */}
      <div className="flex items-center gap-1 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        {WORKFLOW_STAGES.map((stage, i) => (
          <React.Fragment key={stage.status}>
            <button
              onClick={() => setSelectedStage(stage.status)}
              className={`flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${
                selectedStage === stage.status
                  ? "bg-legal-700 text-white"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              <span className={`h-2.5 w-2.5 rounded-full ${stage.color}`} />
              {stage.label}
              <span className="ml-1 rounded-full bg-white/20 px-1.5 py-0.5 text-xs">
                {stageCounts[stage.status] ?? 0}
              </span>
            </button>
            {i < WORKFLOW_STAGES.length - 1 && (
              <ArrowRight className="h-4 w-4 flex-shrink-0 text-gray-300" />
            )}
          </React.Fragment>
        ))}

        {/* Also show rejected/needs_revision counts */}
        <div className="ml-auto flex gap-3 text-xs text-gray-500">
          <span>
            Needs Revision:{" "}
            <strong className="text-amber-600">{stageCounts["needs_revision"] ?? 0}</strong>
          </span>
          <span>
            Rejected: <strong className="text-red-600">{stageCounts["rejected"] ?? 0}</strong>
          </span>
        </div>
      </div>

      {/* Selected stage list */}
      {loading ? (
        <div className="py-12 text-center text-gray-400">Loading review queue...</div>
      ) : stageFindings.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-gray-200 bg-white py-12">
          <Eye className="mb-2 h-8 w-8 text-gray-300" />
          <p className="text-sm text-gray-400">
            No findings in {WORKFLOW_STAGES.find((s) => s.status === selectedStage)?.label} stage.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {stageFindings.map((f) => (
            <ReviewCard
              key={f.id}
              finding={f}
              onAction={handleQuickAction}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function ReviewCard({
  finding,
  onAction,
}: {
  finding: Finding;
  onAction: (id: string, action: ReviewAction, comments?: string) => Promise<void>;
}) {
  const [expanded, setExpanded] = useState(false);
  const [comments, setComments] = useState("");
  const [revisionInstructions, setRevisionInstructions] = useState("");

  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between p-4 text-left"
      >
        <div className="flex items-center gap-3">
          <SeverityBadge severity={finding.severity} />
          <div>
            <h4 className="text-sm font-semibold text-gray-900">{finding.title}</h4>
            <p className="text-xs text-gray-500">
              {CATEGORY_LABELS[finding.category]} &middot; v{finding.current_version} &middot;{" "}
              {finding.created_by}
            </p>
          </div>
        </div>
        <ChevronRight
          className={`h-4 w-4 text-gray-400 transition-transform ${
            expanded ? "rotate-90" : ""
          }`}
        />
      </button>

      {expanded && (
        <div className="border-t border-gray-100 p-4">
          <p className="text-sm text-gray-600">{finding.description}</p>

          {finding.recommended_action && (
            <p className="mt-2 text-sm text-blue-700">
              <strong>Recommended:</strong> {finding.recommended_action}
            </p>
          )}

          {/* Citations */}
          {finding.citations.length > 0 && (
            <div className="mt-3">
              <p className="text-xs font-medium text-gray-500">Citations:</p>
              {finding.citations.slice(0, 3).map((c, i) => (
                <p key={i} className="mt-1 text-xs text-gray-500">
                  {c.filename} p.{c.page}: &ldquo;{c.exact_quote.slice(0, 100)}...&rdquo;
                </p>
              ))}
            </div>
          )}

          {/* Review form */}
          <div className="mt-4 space-y-2">
            <textarea
              value={comments}
              onChange={(e) => setComments(e.target.value)}
              placeholder="Attorney comments..."
              rows={2}
              className="w-full rounded border border-gray-300 p-2 text-sm focus:border-legal-600 focus:outline-none"
            />
            {finding.status === "in_review" && (
              <textarea
                value={revisionInstructions}
                onChange={(e) => setRevisionInstructions(e.target.value)}
                placeholder="Revision instructions (required if requesting revision)..."
                rows={2}
                className="w-full rounded border border-gray-300 p-2 text-sm focus:border-legal-600 focus:outline-none"
              />
            )}
            <div className="flex flex-wrap gap-2">
              {finding.status === "draft" && (
                <SmallAction
                  label="Submit"
                  icon={<Clock className="h-3.5 w-3.5" />}
                  color="bg-blue-600"
                  onClick={() => onAction(finding.id, "submitted", comments)}
                />
              )}
              {finding.status === "in_review" && (
                <>
                  <SmallAction
                    label="Approve"
                    icon={<CheckCircle className="h-3.5 w-3.5" />}
                    color="bg-green-600"
                    onClick={() => onAction(finding.id, "approved", comments)}
                  />
                  <SmallAction
                    label="Needs Revision"
                    icon={<Edit3 className="h-3.5 w-3.5" />}
                    color="bg-amber-600"
                    onClick={() => onAction(finding.id, "revision_requested", comments)}
                    disabled={!revisionInstructions.trim()}
                  />
                  <SmallAction
                    label="Reject"
                    icon={<XCircle className="h-3.5 w-3.5" />}
                    color="bg-red-600"
                    onClick={() => onAction(finding.id, "rejected", comments)}
                    disabled={!comments.trim()}
                  />
                </>
              )}
              {finding.status === "approved" && (
                <SmallAction
                  label="Finalize"
                  icon={<CheckCircle className="h-3.5 w-3.5" />}
                  color="bg-emerald-600"
                  onClick={() => onAction(finding.id, "finalized", comments)}
                />
              )}
              {finding.status === "needs_revision" && (
                <SmallAction
                  label="Re-Submit"
                  icon={<Clock className="h-3.5 w-3.5" />}
                  color="bg-blue-600"
                  onClick={() => onAction(finding.id, "submitted", comments)}
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function SmallAction({
  label,
  icon,
  color,
  onClick,
  disabled = false,
}: {
  label: string;
  icon: React.ReactNode;
  color: string;
  onClick: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-medium text-white disabled:opacity-40 ${color}`}
    >
      {icon}
      {label}
    </button>
  );
}
