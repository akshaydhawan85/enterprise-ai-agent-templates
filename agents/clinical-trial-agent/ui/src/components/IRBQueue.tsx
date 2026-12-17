import { useState } from "react";
import { Link } from "react-router-dom";
import type { IRBSubmission } from "../types";
import { IRBDecision } from "../types";
import { IRBDecisionBadge, ScoreBadge } from "./StatusBadge";
import {
  ClipboardCheck,
  CheckCircle2,
  XCircle,
  MessageSquare,
  Clock,
  User,
  Filter,
  ChevronDown,
  ChevronUp,
  FileCheck,
  AlertTriangle,
} from "lucide-react";

/* -----------------------------------------------------------------------
   IRB Review Queue
   - Pending IRB reviews with match details
   - Approve / Reject / Request-info actions
   - Filter by status, sort by date
   ----------------------------------------------------------------------- */

// Mock IRB submissions for demonstration
interface ExtendedIRBSubmission extends IRBSubmission {
  trial_title: string;
  match_score: number;
  justification_preview: string;
}

const MOCK_SUBMISSIONS: ExtendedIRBSubmission[] = [
  {
    submission_id: "irb-001",
    match_id: "m-001",
    patient_token: "PT-a1b2c3",
    nct_id: "NCT05123456",
    submitted_by: "dr.chen",
    submitted_at: new Date(Date.now() - 2 * 3600_000).toISOString(),
    decision: IRBDecision.PENDING,
    decision_at: null,
    decision_by: null,
    comments: null,
    protocol_version: "v3.2",
    trial_title: "Phase 3 Study of Pembrolizumab in NSCLC",
    match_score: 0.87,
    justification_preview: "Patient presents with confirmed NSCLC, meets 4 of 5 inclusion criteria with high confidence. HbA1c controlled. No contraindications identified. Recommend formal IRB review for enrollment consideration.",
  },
  {
    submission_id: "irb-002",
    match_id: "m-003",
    patient_token: "PT-g7h8i9",
    nct_id: "NCT05345678",
    submitted_by: "dr.patel",
    submitted_at: new Date(Date.now() - 24 * 3600_000).toISOString(),
    decision: IRBDecision.PENDING,
    decision_at: null,
    decision_by: null,
    comments: null,
    protocol_version: "v2.0",
    trial_title: "Breast Cancer Immunotherapy Combination",
    match_score: 0.93,
    justification_preview: "Excellent match score. Patient is post-lumpectomy with Stage II breast cancer. All inclusion criteria met. No exclusion criteria triggered. No drug interactions with current medications.",
  },
  {
    submission_id: "irb-003",
    match_id: "m-006",
    patient_token: "PT-p6q7r8",
    nct_id: "NCT05234567",
    submitted_by: "dr.chen",
    submitted_at: new Date(Date.now() - 48 * 3600_000).toISOString(),
    decision: IRBDecision.APPROVED,
    decision_at: new Date(Date.now() - 12 * 3600_000).toISOString(),
    decision_by: "irb.chair.williams",
    comments: "Approved. Patient is an appropriate candidate. Ensure informed consent is documented per protocol v1.5.",
    protocol_version: "v1.5",
    trial_title: "Diabetes Prevention with Semaglutide",
    match_score: 0.78,
    justification_preview: "Patient with uncontrolled T2DM (HbA1c 8.1%). Meets all inclusion criteria. Current metformin regimen compatible with trial protocol. No contraindications.",
  },
  {
    submission_id: "irb-004",
    match_id: "m-007",
    patient_token: "PT-s9t0u1",
    nct_id: "NCT05456789",
    submitted_by: "crc.johnson",
    submitted_at: new Date(Date.now() - 72 * 3600_000).toISOString(),
    decision: IRBDecision.REJECTED,
    decision_at: new Date(Date.now() - 36 * 3600_000).toISOString(),
    decision_by: "irb.chair.williams",
    comments: "Rejected. Exclusion criterion for prior CAR-T therapy was marked 'unknown' but medical records indicate prior treatment at outside facility. Reclassify and resubmit with complete treatment history.",
    protocol_version: "v4.1",
    trial_title: "Novel CAR-T Therapy for Lymphoma",
    match_score: 0.65,
    justification_preview: "Patient with refractory lymphoma. Good inclusion match but some uncertainty around prior CAR-T therapy history.",
  },
  {
    submission_id: "irb-005",
    match_id: "m-008",
    patient_token: "PT-v2w3x4",
    nct_id: "NCT05567890",
    submitted_by: "dr.patel",
    submitted_at: new Date(Date.now() - 96 * 3600_000).toISOString(),
    decision: IRBDecision.MODIFICATIONS_REQUIRED,
    decision_at: new Date(Date.now() - 48 * 3600_000).toISOString(),
    decision_by: "irb.member.garcia",
    comments: "Additional cognitive assessment (MoCA) required before approval. Current MMSE score of 18 is borderline for trial eligibility. Please re-evaluate and resubmit.",
    protocol_version: "v2.3",
    trial_title: "Alzheimer's Disease Biomarker Trial",
    match_score: 0.71,
    justification_preview: "Patient with confirmed Alzheimer's diagnosis. MMSE score 18 is within range. Requesting formal review for enrollment in biomarker study.",
  },
];

export default function IRBQueue() {
  const [statusFilter, setStatusFilter] = useState<IRBDecision | "all">("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Action handlers (in production, these would call the backend)
  const [actionResults, setActionResults] = useState<
    Record<string, { action: string; timestamp: string }>
  >({});

  function handleAction(submissionId: string, action: string) {
    setActionResults((prev) => ({
      ...prev,
      [submissionId]: {
        action,
        timestamp: new Date().toISOString(),
      },
    }));
  }

  const filtered =
    statusFilter === "all"
      ? MOCK_SUBMISSIONS
      : MOCK_SUBMISSIONS.filter((s) => s.decision === statusFilter);

  const pendingCount = MOCK_SUBMISSIONS.filter(
    (s) => s.decision === IRBDecision.PENDING,
  ).length;

  return (
    <div className="space-y-6">
      {/* ---- Header + Filters ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-2">
            <ClipboardCheck className="h-5 w-5 text-gray-400" />
            <h2 className="text-sm font-semibold text-gray-700">
              IRB Review Queue
            </h2>
            {pendingCount > 0 && (
              <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-700">
                {pendingCount} pending
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Filter className="h-3.5 w-3.5 text-gray-400" />
            <select
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as IRBDecision | "all")
              }
              className="rounded-lg border border-gray-300 py-1.5 px-3 text-xs bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              <option value="all">All Statuses</option>
              <option value={IRBDecision.PENDING}>Pending</option>
              <option value={IRBDecision.APPROVED}>Approved</option>
              <option value={IRBDecision.REJECTED}>Rejected</option>
              <option value={IRBDecision.MODIFICATIONS_REQUIRED}>
                Modifications Required
              </option>
            </select>
          </div>
        </div>
      </div>

      {/* ---- Submissions List ---- */}
      {filtered.length === 0 ? (
        <div className="rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
          <ClipboardCheck className="mx-auto h-8 w-8 text-gray-300" />
          <p className="mt-2 text-sm text-gray-500">
            No IRB submissions match the selected filter.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filtered.map((submission) => {
            const isExpanded = expandedId === submission.submission_id;
            const hasAction = actionResults[submission.submission_id];

            return (
              <div
                key={submission.submission_id}
                className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden"
              >
                {/* Submission Header */}
                <div
                  className="p-5 cursor-pointer hover:bg-gray-50 transition"
                  onClick={() =>
                    setExpandedId(isExpanded ? null : submission.submission_id)
                  }
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-brand-600">
                          {submission.nct_id}
                        </span>
                        <IRBDecisionBadge decision={submission.decision} />
                        <ScoreBadge score={submission.match_score} />
                      </div>
                      <p className="mt-1 text-sm font-medium text-gray-800">
                        {submission.trial_title}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-3 text-xs text-gray-500">
                        <span className="flex items-center gap-1">
                          <User className="h-3 w-3" />
                          Patient: <span className="font-mono">{submission.patient_token}</span>
                        </span>
                        <span className="flex items-center gap-1">
                          <FileCheck className="h-3 w-3" />
                          Submitted by: {submission.submitted_by}
                        </span>
                        <span className="flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {new Date(submission.submitted_at).toLocaleDateString()} at{" "}
                          {new Date(submission.submitted_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                        {submission.protocol_version && (
                          <span className="text-gray-400">
                            Protocol: {submission.protocol_version}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex-shrink-0">
                      {isExpanded ? (
                        <ChevronUp className="h-4 w-4 text-gray-400" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-gray-400" />
                      )}
                    </div>
                  </div>
                </div>

                {/* Expanded Detail */}
                {isExpanded && (
                  <div className="border-t border-gray-100 bg-gray-50 p-5 space-y-4">
                    {/* Justification */}
                    <div>
                      <h4 className="text-xs font-semibold text-gray-600 mb-1">
                        Clinical Justification
                      </h4>
                      <p className="text-xs text-gray-700 leading-relaxed">
                        {submission.justification_preview}
                      </p>
                    </div>

                    {/* IRB Comments (if any) */}
                    {submission.comments && (
                      <div className={`rounded-lg p-3 ${
                        submission.decision === IRBDecision.APPROVED
                          ? "bg-green-50 border border-green-200"
                          : submission.decision === IRBDecision.REJECTED
                            ? "bg-red-50 border border-red-200"
                            : "bg-blue-50 border border-blue-200"
                      }`}>
                        <h4 className="text-xs font-semibold text-gray-700 mb-1">
                          IRB Committee Response
                        </h4>
                        <p className="text-xs text-gray-700 leading-relaxed">
                          {submission.comments}
                        </p>
                        {submission.decision_by && (
                          <p className="mt-1 text-[10px] text-gray-500">
                            Decided by: {submission.decision_by} on{" "}
                            {submission.decision_at
                              ? new Date(submission.decision_at).toLocaleString()
                              : "N/A"}
                          </p>
                        )}
                      </div>
                    )}

                    {/* Match Detail Link */}
                    <div className="flex items-center gap-3">
                      <Link
                        to={`/matches/${submission.match_id}`}
                        className="rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-brand-600 hover:border-brand-300 transition"
                      >
                        View Full Match Details
                      </Link>
                    </div>

                    {/* Action Buttons (for pending submissions) */}
                    {submission.decision === IRBDecision.PENDING && !hasAction && (
                      <div className="pt-3 border-t border-gray-200">
                        <h4 className="text-xs font-semibold text-gray-600 mb-3">
                          IRB Committee Actions
                        </h4>
                        <div className="flex flex-wrap gap-2">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleAction(submission.submission_id, "approved");
                            }}
                            className="flex items-center gap-1.5 rounded-lg bg-green-600 px-4 py-2 text-xs font-medium text-white hover:bg-green-700 transition"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleAction(submission.submission_id, "rejected");
                            }}
                            className="flex items-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-xs font-medium text-white hover:bg-red-700 transition"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleAction(submission.submission_id, "info_requested");
                            }}
                            className="flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-700 transition"
                          >
                            <MessageSquare className="h-3.5 w-3.5" />
                            Request Info
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Action confirmation */}
                    {hasAction && (
                      <div className={`rounded-lg p-3 ${
                        hasAction.action === "approved"
                          ? "bg-green-50 border border-green-200"
                          : hasAction.action === "rejected"
                            ? "bg-red-50 border border-red-200"
                            : "bg-blue-50 border border-blue-200"
                      }`}>
                        <div className="flex items-center gap-1.5 text-xs font-medium">
                          {hasAction.action === "approved" && (
                            <><CheckCircle2 className="h-3.5 w-3.5 text-green-600" /> <span className="text-green-700">Approved</span></>
                          )}
                          {hasAction.action === "rejected" && (
                            <><XCircle className="h-3.5 w-3.5 text-red-600" /> <span className="text-red-700">Rejected</span></>
                          )}
                          {hasAction.action === "info_requested" && (
                            <><MessageSquare className="h-3.5 w-3.5 text-blue-600" /> <span className="text-blue-700">Additional Information Requested</span></>
                          )}
                        </div>
                        <p className="mt-1 text-[10px] text-gray-500">
                          Action recorded at {new Date(hasAction.timestamp).toLocaleString()}
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* ---- Info Banner ---- */}
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-5">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 flex-shrink-0 text-amber-600 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-amber-800">
              Important IRB Review Notice
            </p>
            <p className="mt-1 text-xs text-amber-700">
              No enrollment action should be taken until IRB approval is formally granted.
              AI-generated match scores are for clinician decision support only and do not
              constitute enrollment recommendations. All decisions must be reviewed by the
              IRB committee per institutional policy.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
