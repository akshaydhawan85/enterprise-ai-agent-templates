import { useState, useEffect, useCallback } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { submitMatch, fetchMatch } from "../api/client";
import type { MatchRequest, MatchResponse } from "../types";
import { MatchStatus } from "../types";
import { usePolling } from "../hooks/usePolling";
import { ScoreBadge, MatchStatusBadge } from "./StatusBadge";
import {
  GitCompareArrows,
  User,
  FlaskConical,
  MapPin,
  Loader2,
  CheckCircle2,
  XCircle,
  Clock,
  ArrowRight,
  AlertTriangle,
  ShieldCheck,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Matching Form
   - Select patient (by token) + optional condition/location filters
   - Submit for AI matching -> polls for result
   - Shows processing steps and results with eligibility criteria checklist
   ----------------------------------------------------------------------- */

const US_STATES = [
  "", "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
  "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
  "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
  "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
  "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
];

// Processing step labels shown during matching
const PROCESSING_STEPS = [
  "Verifying patient consent for research use...",
  "De-identifying patient data (Safe Harbor method)...",
  "Retrieving patient clinical summary from FHIR...",
  "Searching ClinicalTrials.gov for matching trials...",
  "Assessing eligibility criteria per trial...",
  "Checking contraindications and drug interactions...",
  "Computing weighted match scores...",
  "Preparing results for clinician review...",
];

export default function MatchingForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [form, setForm] = useState<MatchRequest>({
    patient_id: searchParams.get("patient") ?? "",
    condition_query: "",
    location_state: "",
    max_results: 10,
  });

  const [submitting, setSubmitting] = useState(false);
  const [matchId, setMatchId] = useState<string | null>(null);
  const [matchResult, setMatchResult] = useState<MatchResponse | null>(null);
  const [processingStep, setProcessingStep] = useState(0);
  const [error, setError] = useState<string | null>(null);

  // Animate processing steps during matching
  useEffect(() => {
    if (!submitting && !matchId) return;
    if (matchResult && matchResult.status !== MatchStatus.PENDING) return;

    const id = setInterval(() => {
      setProcessingStep((prev) => (prev + 1) % PROCESSING_STEPS.length);
    }, 2500);

    return () => clearInterval(id);
  }, [submitting, matchId, matchResult]);

  // Poll for match results when we have a matchId
  const pollMatch = useCallback(async () => {
    if (!matchId) return;
    try {
      const result = await fetchMatch(matchId);
      setMatchResult(result);
    } catch {
      // Keep polling — backend may not be ready yet
    }
  }, [matchId]);

  const isPolling =
    !!matchId &&
    (!matchResult || matchResult.status === MatchStatus.PENDING);

  usePolling(pollMatch, 3000, isPolling);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMatchResult(null);
    setMatchId(null);
    setProcessingStep(0);

    if (!form.patient_id.trim()) {
      setError("Patient ID or token is required.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await submitMatch({
        patient_id: form.patient_id.trim(),
        condition_query: form.condition_query?.trim() || null,
        location_state: form.location_state?.trim() || null,
        max_results: form.max_results,
      });
      setMatchId(result.match_id);
      setMatchResult(result);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to submit match request";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  }

  const isDone =
    matchResult &&
    matchResult.status !== MatchStatus.PENDING;

  return (
    <div className="space-y-6">
      {/* ---- Match Form ---- */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <GitCompareArrows className="h-5 w-5 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-700">
            Patient-Trial Matching
          </h2>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {/* Patient ID */}
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Patient ID / Token *
              </label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={form.patient_id}
                  onChange={(e) => setForm({ ...form, patient_id: e.target.value })}
                  placeholder="e.g. PT-a1b2c3 or MRN-12345"
                  required
                  className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
              <p className="mt-1 text-[10px] text-gray-400">
                Internal patient ID will be de-identified automatically
              </p>
            </div>

            {/* Condition query */}
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Primary Condition (optional)
              </label>
              <div className="relative">
                <FlaskConical className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={form.condition_query ?? ""}
                  onChange={(e) => setForm({ ...form, condition_query: e.target.value })}
                  placeholder="e.g. non-small cell lung cancer"
                  className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
              <p className="mt-1 text-[10px] text-gray-400">
                Narrows trial search to specific condition
              </p>
            </div>

            {/* Location */}
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Preferred Location (optional)
              </label>
              <div className="relative">
                <MapPin className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
                <select
                  value={form.location_state ?? ""}
                  onChange={(e) =>
                    setForm({ ...form, location_state: e.target.value || null })
                  }
                  className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="">Any US State</option>
                  {US_STATES.filter(Boolean).map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Max Results */}
            <div>
              <label className="block text-xs font-medium text-gray-600 mb-1">
                Max Results
              </label>
              <input
                type="number"
                min={1}
                max={50}
                value={form.max_results}
                onChange={(e) =>
                  setForm({ ...form, max_results: Math.max(1, Math.min(50, Number(e.target.value))) })
                }
                className="w-full rounded-lg border border-gray-300 py-2.5 px-4 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
              />
            </div>
          </div>

          {/* Consent notice */}
          <div className="flex items-start gap-2 rounded-lg bg-blue-50 border border-blue-200 p-3 text-xs text-blue-700">
            <ShieldCheck className="h-4 w-4 flex-shrink-0 mt-0.5 text-blue-600" />
            <span>
              Patient consent for research use will be verified before processing.
              All data is de-identified via Safe Harbor method before AI analysis.
              No PHI is sent to the language model.
            </span>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-lg bg-red-50 border border-red-200 p-3 text-xs text-red-700">
              <AlertTriangle className="h-4 w-4 flex-shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting || isPolling}
            className="flex items-center gap-2 rounded-lg bg-clinical-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-clinical-700 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <GitCompareArrows className="h-4 w-4" />
            )}
            {submitting ? "Submitting..." : "Run AI Matching"}
          </button>
        </form>
      </div>

      {/* ---- Processing Status ---- */}
      {(submitting || isPolling) && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3 mb-4">
            <Loader2 className="h-5 w-5 animate-spin text-brand-600" />
            <h3 className="text-sm font-semibold text-gray-700">
              Processing Match Request...
            </h3>
          </div>

          <div className="space-y-2">
            {PROCESSING_STEPS.map((step, i) => {
              const isComplete = i < processingStep;
              const isCurrent = i === processingStep;
              return (
                <div
                  key={i}
                  className={`flex items-center gap-2 text-xs transition-all ${
                    isComplete
                      ? "text-green-600"
                      : isCurrent
                        ? "text-brand-600 font-medium"
                        : "text-gray-300"
                  }`}
                >
                  {isComplete ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-green-500" />
                  ) : isCurrent ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Clock className="h-3.5 w-3.5" />
                  )}
                  {step}
                </div>
              );
            })}
          </div>

          {matchId && (
            <p className="mt-3 text-[10px] text-gray-400">
              Match ID: {matchId}
            </p>
          )}
        </div>
      )}

      {/* ---- Results ---- */}
      {isDone && matchResult && (
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-green-500" />
              <h3 className="text-sm font-semibold text-gray-700">
                Matching Complete
              </h3>
            </div>
            <MatchStatusBadge status={matchResult.status} />
          </div>

          {matchResult.message && (
            <p className="mb-4 text-xs text-gray-500">{matchResult.message}</p>
          )}

          <div className="mb-4 flex items-center gap-4 text-xs text-gray-500">
            <span>
              Patient Token: <span className="font-mono font-medium text-gray-700">{matchResult.patient_token}</span>
            </span>
            <span>
              Match ID: <span className="font-mono text-gray-700">{matchResult.match_id}</span>
            </span>
          </div>

          {/* Match Results */}
          {matchResult.matches.length === 0 ? (
            <div className="rounded-lg bg-gray-50 p-6 text-center">
              <XCircle className="mx-auto h-8 w-8 text-gray-300" />
              <p className="mt-2 text-sm text-gray-500">
                No matching trials found for this patient.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-xs font-medium text-gray-600">
                {matchResult.matches.length} trial match{matchResult.matches.length !== 1 ? "es" : ""} found
              </p>
              {matchResult.matches.map((match) => (
                <div
                  key={match.match_id}
                  className="rounded-lg border border-gray-100 bg-gray-50 p-4 hover:border-gray-200 transition"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-brand-600">
                          {match.nct_id}
                        </span>
                        <ScoreBadge score={match.overall_score} />
                        <MatchStatusBadge status={match.status} />
                      </div>
                      <p className="mt-1 text-sm font-medium text-gray-800">
                        {match.trial_title ?? "Untitled Trial"}
                      </p>
                      {match.recommendation && (
                        <p className="mt-1 text-xs text-gray-500 italic">
                          {match.recommendation}
                        </p>
                      )}
                    </div>
                    <button
                      onClick={() => navigate(`/matches/${match.match_id}`)}
                      className="flex items-center gap-1 rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-xs font-medium text-brand-600 hover:border-brand-300 transition"
                    >
                      Details <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>

                  {/* Quick criterion summary */}
                  <div className="mt-3 flex flex-wrap gap-3 text-[10px]">
                    <span className="flex items-center gap-1 text-green-600">
                      <CheckCircle2 className="h-3 w-3" />
                      {match.inclusion_scores.filter((s) => s.met === true).length} inclusion met
                    </span>
                    <span className="flex items-center gap-1 text-red-600">
                      <XCircle className="h-3 w-3" />
                      {match.inclusion_scores.filter((s) => s.met === false).length} not met
                    </span>
                    <span className="flex items-center gap-1 text-amber-600">
                      <Clock className="h-3 w-3" />
                      {match.inclusion_scores.filter((s) => s.met === null).length} unknown
                    </span>
                    {match.contraindications.length > 0 && (
                      <span className="flex items-center gap-1 text-red-700 font-medium">
                        <AlertTriangle className="h-3 w-3" />
                        {match.contraindications.length} contraindication{match.contraindications.length !== 1 ? "s" : ""}
                      </span>
                    )}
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
