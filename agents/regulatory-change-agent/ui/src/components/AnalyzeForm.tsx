import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { submitAnalysis } from "../api/client";
import { Jurisdiction, Authority } from "../types";
import type { AnalyzeRequest, AnalyzeResponse } from "../types";
import { Send, CheckCircle, Loader2, X } from "lucide-react";

/* -----------------------------------------------------------------------
   Submit a new regulation for AI-powered impact analysis.
   Form fields: title, jurisdiction, authority, URL or text, focus areas, user.
   Returns 202 with assessment_id. Shows success state with navigation.
   ----------------------------------------------------------------------- */

const JURISDICTION_OPTIONS = Object.values(Jurisdiction);
const AUTHORITY_OPTIONS = Object.values(Authority);

const FOCUS_AREA_SUGGESTIONS = [
  "Wealth Management",
  "Trading",
  "Investment Banking",
  "Risk Management",
  "Operations",
  "Technology",
  "Data Privacy",
  "Anti-Money Laundering",
  "Consumer Protection",
  "Capital Markets",
];

export default function AnalyzeForm() {
  const navigate = useNavigate();

  const [form, setForm] = useState<AnalyzeRequest>({
    title: "",
    jurisdiction: Jurisdiction.US,
    authority: Authority.SEC,
    regulation_url: "",
    regulation_text: "",
    focus_areas: [],
    user: "",
  });

  const [inputMode, setInputMode] = useState<"url" | "text">("url");
  const [focusInput, setFocusInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  function updateField<K extends keyof AnalyzeRequest>(
    key: K,
    value: AnalyzeRequest[K],
  ) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function addFocusArea(area: string) {
    const trimmed = area.trim();
    if (!trimmed || (form.focus_areas ?? []).includes(trimmed)) return;
    updateField("focus_areas", [...(form.focus_areas ?? []), trimmed]);
    setFocusInput("");
  }

  function removeFocusArea(area: string) {
    updateField(
      "focus_areas",
      (form.focus_areas ?? []).filter((a) => a !== area),
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);

    if (!form.title.trim()) {
      setError("Title is required.");
      return;
    }
    if (!form.user.trim()) {
      setError("Submitting user is required.");
      return;
    }
    if (inputMode === "url" && !form.regulation_url?.trim()) {
      setError("Regulation URL is required when using URL mode.");
      return;
    }
    if (inputMode === "text" && !form.regulation_text?.trim()) {
      setError("Regulation text is required when using text mode.");
      return;
    }

    const payload: AnalyzeRequest = {
      ...form,
      regulation_url: inputMode === "url" ? form.regulation_url : undefined,
      regulation_text: inputMode === "text" ? form.regulation_text : undefined,
      focus_areas:
        (form.focus_areas ?? []).length > 0 ? form.focus_areas : undefined,
    };

    try {
      setSubmitting(true);
      const res = await submitAnalysis(payload);
      setResult(res);
    } catch (err: unknown) {
      if (typeof err === "object" && err !== null && "response" in err) {
        const axErr = err as { response?: { data?: { detail?: string } } };
        setError(
          axErr.response?.data?.detail ?? "Analysis submission failed.",
        );
      } else {
        setError("Network error. Is the backend running?");
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (result) {
    return (
      <div className="mx-auto max-w-2xl">
        <div className="rounded-xl border border-green-200 bg-green-50 p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-green-100">
            <CheckCircle className="h-6 w-6 text-green-600" />
          </div>
          <h2 className="mt-4 text-lg font-semibold text-green-800">
            Analysis Initiated
          </h2>
          <p className="mt-2 text-sm text-green-700">{result.message}</p>
          <p className="mt-1 text-xs text-green-600">
            Assessment ID:{" "}
            <code className="rounded bg-green-100 px-1.5 py-0.5 font-mono">
              {result.assessment_id}
            </code>
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <button
              onClick={() => {
                setResult(null);
                setForm({
                  title: "",
                  jurisdiction: Jurisdiction.US,
                  authority: Authority.SEC,
                  regulation_url: "",
                  regulation_text: "",
                  focus_areas: [],
                  user: form.user,
                });
              }}
              className="rounded-lg border border-green-300 bg-white px-4 py-2 text-sm font-medium text-green-700 hover:bg-green-50"
            >
              Submit Another
            </button>
            <button
              onClick={() =>
                navigate(`/assessments/${result.assessment_id}`)
              }
              className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
            >
              View Assessment
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Error banner */}
        {error && (
          <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3">
            <AlertIcon />
            <p className="flex-1 text-sm text-red-700">{error}</p>
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-red-400 hover:text-red-600"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Title + Jurisdiction/Authority */}
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-semibold text-gray-700">
            Regulation Details
          </h2>

          <div className="mt-4 space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-600">
                Title <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                value={form.title}
                onChange={(e) => updateField("title", e.target.value)}
                placeholder="e.g., SEC Final Rule on Climate-Related Disclosures"
                className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                maxLength={500}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Jurisdiction
                </label>
                <select
                  value={form.jurisdiction}
                  onChange={(e) =>
                    updateField(
                      "jurisdiction",
                      e.target.value as Jurisdiction,
                    )
                  }
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  {JURISDICTION_OPTIONS.map((j) => (
                    <option key={j} value={j}>
                      {j}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Authority
                </label>
                <select
                  value={form.authority}
                  onChange={(e) =>
                    updateField("authority", e.target.value as Authority)
                  }
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  {AUTHORITY_OPTIONS.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* Source: URL or Text */}
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-semibold text-gray-700">
            Regulation Source
          </h2>

          <div className="mt-3 flex gap-2">
            <button
              type="button"
              onClick={() => setInputMode("url")}
              className={`rounded-lg px-4 py-1.5 text-xs font-medium transition ${
                inputMode === "url"
                  ? "bg-brand-600 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              URL
            </button>
            <button
              type="button"
              onClick={() => setInputMode("text")}
              className={`rounded-lg px-4 py-1.5 text-xs font-medium transition ${
                inputMode === "text"
                  ? "bg-brand-600 text-white"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
              }`}
            >
              Paste Text
            </button>
          </div>

          <div className="mt-4">
            {inputMode === "url" ? (
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Regulation URL <span className="text-red-500">*</span>
                </label>
                <input
                  type="url"
                  value={form.regulation_url ?? ""}
                  onChange={(e) =>
                    updateField("regulation_url", e.target.value)
                  }
                  placeholder="https://www.sec.gov/rules/final/..."
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
            ) : (
              <div>
                <label className="block text-xs font-medium text-gray-600">
                  Regulation Text <span className="text-red-500">*</span>
                </label>
                <textarea
                  value={form.regulation_text ?? ""}
                  onChange={(e) =>
                    updateField("regulation_text", e.target.value)
                  }
                  rows={8}
                  placeholder="Paste the full or partial regulation text here..."
                  className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                />
              </div>
            )}
          </div>
        </div>

        {/* Focus Areas */}
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-semibold text-gray-700">Focus Areas</h2>
          <p className="mt-1 text-xs text-gray-400">
            Optionally specify business areas for the AI to focus its analysis
            on.
          </p>

          <div className="mt-3 flex flex-wrap gap-2">
            {(form.focus_areas ?? []).map((area) => (
              <span
                key={area}
                className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700"
              >
                {area}
                <button
                  type="button"
                  onClick={() => removeFocusArea(area)}
                  className="ml-0.5 text-brand-400 hover:text-brand-600"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>

          <div className="mt-3 flex gap-2">
            <input
              type="text"
              value={focusInput}
              onChange={(e) => setFocusInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addFocusArea(focusInput);
                }
              }}
              placeholder="Type a focus area and press Enter"
              className="flex-1 rounded-lg border border-gray-300 px-3 py-1.5 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
            <button
              type="button"
              onClick={() => addFocusArea(focusInput)}
              className="rounded-lg bg-gray-100 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-200"
            >
              Add
            </button>
          </div>

          <div className="mt-3">
            <p className="text-[10px] font-medium uppercase tracking-wider text-gray-400">
              Suggestions
            </p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {FOCUS_AREA_SUGGESTIONS.filter(
                (s) => !(form.focus_areas ?? []).includes(s),
              ).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => addFocusArea(s)}
                  className="rounded-full border border-gray-200 bg-white px-2.5 py-0.5 text-[11px] text-gray-500 hover:border-brand-300 hover:text-brand-600"
                >
                  + {s}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Submitting User */}
        <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-semibold text-gray-700">Submitter</h2>
          <div className="mt-3">
            <label className="block text-xs font-medium text-gray-600">
              Your Username <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={form.user}
              onChange={(e) => updateField("user", e.target.value)}
              placeholder="e.g., john.smith"
              className="mt-1 block w-full max-w-xs rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>
        </div>

        {/* Submit */}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-6 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-brand-700 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Submitting...
              </>
            ) : (
              <>
                <Send className="h-4 w-4" />
                Submit for Analysis
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}

function AlertIcon() {
  return (
    <svg
      className="mt-0.5 h-4 w-4 flex-shrink-0 text-red-500"
      fill="none"
      viewBox="0 0 24 24"
      strokeWidth={1.5}
      stroke="currentColor"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z"
      />
    </svg>
  );
}
