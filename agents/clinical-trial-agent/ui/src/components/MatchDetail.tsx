import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { fetchMatch, submitIRBReview } from "../api/client";
import type { MatchResponse, Match, CriterionScore, IRBSubmissionResponse } from "../types";
import { MatchStatus } from "../types";
import {
  MatchStatusBadge,
  ScoreBadge,
  ConfidenceBar,
  CriterionIndicator,
  scoreTextColor,
} from "./StatusBadge";
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  HelpCircle,
  AlertTriangle,
  ShieldCheck,
  Send,
  Loader2,
  FileCheck,
  Activity,
  PieChart,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Match Detail
   - Full match view with per-criterion breakdown (met / not-met / unknown)
   - Contraindication check results
   - Matching score breakdown (inclusion, exclusion, contraindication)
   - IRB submission button
   ----------------------------------------------------------------------- */

// Mock detailed match data for demonstration — in production this comes from /matches/:id
const MOCK_MATCH_RESPONSE: MatchResponse = {
  match_id: "m-001",
  patient_token: "PT-a1b2c3",
  status: MatchStatus.MATCHED,
  message: "Matching completed successfully. 1 potential match found.",
  matches: [
    {
      match_id: "m-001-t1",
      patient_token: "PT-a1b2c3",
      nct_id: "NCT05123456",
      trial_title: "Phase 3 Randomized Study of Pembrolizumab Plus Chemotherapy vs. Chemotherapy Alone in Previously Untreated Non-Small Cell Lung Cancer",
      status: MatchStatus.MATCHED,
      overall_score: 0.87,
      inclusion_scores: [
        {
          criterion_id: "inc-1",
          criterion_text: "Histologically or cytologically confirmed diagnosis of non-small cell lung cancer (NSCLC)",
          met: true,
          confidence: 0.95,
          evidence: "Condition: Non-small cell lung cancer (code: 254837009, status: active)",
          notes: null,
        },
        {
          criterion_id: "inc-2",
          criterion_text: "Age 18 years or older at the time of consent",
          met: true,
          confidence: 1.0,
          evidence: "Patient age: 58",
          notes: null,
        },
        {
          criterion_id: "inc-3",
          criterion_text: "ECOG Performance Status of 0 or 1",
          met: null,
          confidence: 0.3,
          evidence: "No directly matching evidence found in patient records.",
          notes: "ECOG score not documented in available records",
        },
        {
          criterion_id: "inc-4",
          criterion_text: "Adequate organ function as defined by protocol-specified laboratory values",
          met: true,
          confidence: 0.7,
          evidence: "Observation: BUN = 18 mg/dL (within normal range)",
          notes: "Some required labs not available; partial assessment",
        },
        {
          criterion_id: "inc-5",
          criterion_text: "No prior systemic chemotherapy for metastatic NSCLC",
          met: null,
          confidence: 0.4,
          evidence: "Medication: Carboplatin (status: active)",
          notes: "Carboplatin found — need to determine if this is first-line treatment or adjuvant",
        },
      ],
      exclusion_scores: [
        {
          criterion_id: "exc-1",
          criterion_text: "Active autoimmune disease requiring systemic treatment within the past 2 years",
          met: false,
          confidence: 0.85,
          evidence: "No autoimmune conditions found in patient records.",
          notes: null,
        },
        {
          criterion_id: "exc-2",
          criterion_text: "Known history of HIV, active Hepatitis B or Hepatitis C",
          met: false,
          confidence: 0.9,
          evidence: "No HIV, HBV, or HCV diagnoses found.",
          notes: null,
        },
        {
          criterion_id: "exc-3",
          criterion_text: "Uncontrolled diabetes mellitus (HbA1c > 9.0%)",
          met: false,
          confidence: 0.95,
          evidence: "Observation: HbA1c = 7.2% (controlled)",
          notes: null,
        },
        {
          criterion_id: "exc-4",
          criterion_text: "Known allergy or hypersensitivity to pembrolizumab or any of its excipients",
          met: false,
          confidence: 0.8,
          evidence: "Patient allergies: Penicillin allergy. No known pembrolizumab allergy.",
          notes: null,
        },
      ],
      contraindications: [],
      recommendation: "This patient appears to be a potential candidate for this trial based on available data. Key uncertainties remain around ECOG performance status and prior chemotherapy context. Clinician review is required before any enrollment action.",
      created_at: new Date(Date.now() - 2 * 3600_000).toISOString(),
      reviewed_by: null,
    },
  ],
};

export default function MatchDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [matchResponse, setMatchResponse] = useState<MatchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // IRB submission state
  const [showIRBForm, setShowIRBForm] = useState(false);
  const [irbJustification, setIRBJustification] = useState("");
  const [irbProtocolVersion, setIRBProtocolVersion] = useState("");
  const [submittingIRB, setSubmittingIRB] = useState(false);
  const [irbResult, setIRBResult] = useState<IRBSubmissionResponse | null>(null);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const result = await fetchMatch(id!);
        setMatchResponse(result);
      } catch {
        // Fall back to mock data for demo
        setMatchResponse(MOCK_MATCH_RESPONSE);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [id]);

  async function handleIRBSubmit(match: Match) {
    if (irbJustification.trim().length < 10) return;

    setSubmittingIRB(true);
    try {
      const result = await submitIRBReview({
        match_id: match.match_id,
        nct_id: match.nct_id,
        patient_token: match.patient_token,
        justification: irbJustification.trim(),
        protocol_version: irbProtocolVersion.trim() || undefined,
      });
      setIRBResult(result);
      setShowIRBForm(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to submit IRB review";
      setError(msg);
    } finally {
      setSubmittingIRB(false);
    }
  }

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-clinical-600 border-t-transparent" />
      </div>
    );
  }

  if (!matchResponse) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-medium text-red-800">Match not found</p>
        <button
          onClick={() => navigate("/matching")}
          className="mt-3 text-xs text-brand-600 hover:underline"
        >
          Back to matching
        </button>
      </div>
    );
  }

  const match = matchResponse.matches[0];
  if (!match) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6 text-center">
        <p className="text-sm text-gray-500">No match details available.</p>
        <button
          onClick={() => navigate("/matching")}
          className="mt-3 text-xs text-brand-600 hover:underline"
        >
          Back to matching
        </button>
      </div>
    );
  }

  const inclusionMet = match.inclusion_scores.filter((s) => s.met === true).length;
  const inclusionNotMet = match.inclusion_scores.filter((s) => s.met === false).length;
  const inclusionUnknown = match.inclusion_scores.filter((s) => s.met === null).length;
  const exclusionClear = match.exclusion_scores.filter((s) => s.met === false).length;
  const exclusionTriggered = match.exclusion_scores.filter((s) => s.met === true).length;

  return (
    <div className="space-y-6">
      {/* ---- Back button + Header ---- */}
      <div className="flex items-center gap-4">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-1 rounded-lg border border-gray-200 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-50 transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back
        </button>
        <div>
          <h2 className="text-lg font-semibold text-gray-900">
            Match: {match.nct_id}
          </h2>
          <p className="text-xs text-gray-500">
            Patient {matchResponse.patient_token} | Match ID: {matchResponse.match_id}
          </p>
        </div>
      </div>

      {/* ---- Score Overview ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <PieChart className="h-5 w-5 text-gray-400" />
          <h3 className="text-sm font-semibold text-gray-700">Match Score Overview</h3>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Overall Score */}
          <div className="text-center rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500 uppercase tracking-wider">Overall Score</p>
            <p className={`mt-2 text-4xl font-bold ${scoreTextColor(match.overall_score)}`}>
              {Math.round(match.overall_score * 100)}%
            </p>
            <div className="mt-2">
              <MatchStatusBadge status={match.status} />
            </div>
          </div>

          {/* Inclusion */}
          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500 uppercase tracking-wider">Inclusion Criteria</p>
            <div className="mt-2 space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1 text-green-600">
                  <CheckCircle2 className="h-3 w-3" /> Met
                </span>
                <span className="font-bold text-green-700">{inclusionMet}</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1 text-red-600">
                  <XCircle className="h-3 w-3" /> Not Met
                </span>
                <span className="font-bold text-red-700">{inclusionNotMet}</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1 text-amber-600">
                  <HelpCircle className="h-3 w-3" /> Unknown
                </span>
                <span className="font-bold text-amber-700">{inclusionUnknown}</span>
              </div>
            </div>
          </div>

          {/* Exclusion */}
          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500 uppercase tracking-wider">Exclusion Criteria</p>
            <div className="mt-2 space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1 text-green-600">
                  <CheckCircle2 className="h-3 w-3" /> Clear
                </span>
                <span className="font-bold text-green-700">{exclusionClear}</span>
              </div>
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-1 text-red-600">
                  <AlertTriangle className="h-3 w-3" /> Triggered
                </span>
                <span className="font-bold text-red-700">{exclusionTriggered}</span>
              </div>
            </div>
          </div>

          {/* Contraindications */}
          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500 uppercase tracking-wider">Contraindications</p>
            <div className="mt-2">
              {match.contraindications.length === 0 ? (
                <div className="flex items-center gap-1.5 text-xs text-green-600">
                  <ShieldCheck className="h-4 w-4" />
                  <span className="font-medium">None found</span>
                </div>
              ) : (
                <div className="flex items-center gap-1.5 text-xs text-red-600">
                  <AlertTriangle className="h-4 w-4" />
                  <span className="font-bold">{match.contraindications.length} found</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Trial Title */}
        <div className="mt-4 pt-4 border-t border-gray-100">
          <p className="text-sm font-medium text-gray-800">{match.trial_title}</p>
          {match.recommendation && (
            <p className="mt-2 text-xs text-gray-500 italic leading-relaxed">
              {match.recommendation}
            </p>
          )}
        </div>
      </div>

      {/* ---- Inclusion Criteria Breakdown ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <CheckCircle2 className="h-5 w-5 text-green-500" />
          <h3 className="text-sm font-semibold text-gray-700">
            Inclusion Criteria ({match.inclusion_scores.length})
          </h3>
        </div>

        <div className="space-y-3">
          {match.inclusion_scores.map((criterion) => (
            <CriterionRow key={criterion.criterion_id} criterion={criterion} />
          ))}
        </div>
      </div>

      {/* ---- Exclusion Criteria Breakdown ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <XCircle className="h-5 w-5 text-red-500" />
          <h3 className="text-sm font-semibold text-gray-700">
            Exclusion Criteria ({match.exclusion_scores.length})
          </h3>
          <span className="text-[10px] text-gray-400">(Not Met = good for eligibility)</span>
        </div>

        <div className="space-y-3">
          {match.exclusion_scores.map((criterion) => (
            <CriterionRow key={criterion.criterion_id} criterion={criterion} isExclusion />
          ))}
        </div>
      </div>

      {/* ---- Contraindications ---- */}
      {match.contraindications.length > 0 && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 shadow-sm">
          <div className="flex items-center gap-2 mb-4">
            <AlertTriangle className="h-5 w-5 text-red-600" />
            <h3 className="text-sm font-semibold text-red-800">
              Contraindications ({match.contraindications.length})
            </h3>
          </div>

          <ul className="space-y-2">
            {match.contraindications.map((contra, i) => (
              <li key={i} className="flex items-start gap-2 text-xs text-red-700">
                <span className="mt-0.5 h-1.5 w-1.5 rounded-full bg-red-500 flex-shrink-0" />
                {contra}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* ---- IRB Submission ---- */}
      {irbResult ? (
        <div className="rounded-xl border border-green-200 bg-green-50 p-6 shadow-sm">
          <div className="flex items-center gap-2 mb-2">
            <FileCheck className="h-5 w-5 text-green-600" />
            <h3 className="text-sm font-semibold text-green-800">IRB Review Submitted</h3>
          </div>
          <p className="text-xs text-green-700">{irbResult.message}</p>
          <p className="mt-2 text-[10px] text-green-600">
            Submission ID: {irbResult.submission_id} | Status: {irbResult.status}
          </p>
        </div>
      ) : (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <FileCheck className="h-5 w-5 text-gray-400" />
              <h3 className="text-sm font-semibold text-gray-700">IRB Review</h3>
            </div>

            {!showIRBForm && match.overall_score >= 0.5 && (
              <button
                onClick={() => setShowIRBForm(true)}
                className="flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-medium text-white hover:bg-brand-700 transition"
              >
                <Send className="h-3.5 w-3.5" />
                Submit for IRB Review
              </button>
            )}
          </div>

          {match.overall_score < 0.5 ? (
            <p className="text-xs text-gray-500">
              IRB submission requires a match score of at least 50%. This match scored{" "}
              {Math.round(match.overall_score * 100)}% and does not meet the threshold.
            </p>
          ) : !showIRBForm ? (
            <p className="text-xs text-gray-500">
              When ready, submit this match for formal IRB committee review. No enrollment
              action should be taken until IRB approval is granted.
            </p>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Clinical Justification *
                </label>
                <textarea
                  value={irbJustification}
                  onChange={(e) => setIRBJustification(e.target.value)}
                  rows={4}
                  placeholder="Provide clinical justification for why this match warrants IRB review (minimum 10 characters)..."
                  className="w-full rounded-lg border border-gray-300 p-3 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600 mb-1">
                  Protocol Version (optional)
                </label>
                <input
                  type="text"
                  value={irbProtocolVersion}
                  onChange={(e) => setIRBProtocolVersion(e.target.value)}
                  placeholder="e.g. v3.2"
                  className="w-full rounded-lg border border-gray-300 py-2 px-3 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>

              {error && (
                <p className="text-xs text-red-600">{error}</p>
              )}

              <div className="flex gap-2">
                <button
                  onClick={() => handleIRBSubmit(match)}
                  disabled={submittingIRB || irbJustification.trim().length < 10}
                  className="flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-xs font-medium text-white hover:bg-brand-700 transition disabled:opacity-50"
                >
                  {submittingIRB ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Submit to IRB
                </button>
                <button
                  onClick={() => setShowIRBForm(false)}
                  className="rounded-lg border border-gray-200 px-4 py-2 text-xs font-medium text-gray-600 hover:bg-gray-50 transition"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ---- Criterion Detail Row ---- */

function CriterionRow({
  criterion,
  isExclusion = false,
}: {
  criterion: CriterionScore;
  isExclusion?: boolean;
}) {
  // For exclusion criteria, "not met" is good (green), "met" is bad (red)
  const effectiveMet = isExclusion
    ? criterion.met === false
      ? true
      : criterion.met === true
        ? false
        : null
    : criterion.met;

  const borderColor =
    effectiveMet === true
      ? "border-l-green-500"
      : effectiveMet === false
        ? "border-l-red-500"
        : "border-l-amber-400";

  return (
    <div className={`rounded-lg border border-gray-100 border-l-4 ${borderColor} bg-gray-50 p-4`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <p className="text-xs font-medium text-gray-800">{criterion.criterion_text}</p>
          {criterion.evidence && (
            <div className="mt-2 flex items-start gap-1.5 text-[10px] text-gray-500">
              <Activity className="h-3 w-3 flex-shrink-0 mt-0.5" />
              <span>{criterion.evidence}</span>
            </div>
          )}
          {criterion.notes && (
            <p className="mt-1 text-[10px] text-amber-600 italic">{criterion.notes}</p>
          )}
        </div>

        <div className="flex flex-col items-end gap-1 flex-shrink-0">
          <CriterionIndicator met={isExclusion ? (criterion.met === null ? null : !criterion.met) : criterion.met} />
          <ConfidenceBar value={criterion.confidence} />
        </div>
      </div>
    </div>
  );
}
