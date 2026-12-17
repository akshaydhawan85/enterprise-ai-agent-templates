import { useState } from "react";
import { Search, AlertCircle, BookOpen } from "lucide-react";
import type { ResearchResponse, RiskLevel } from "../types";
import { submitResearch } from "../api/client";
import { RiskBadge } from "./StatusBadge";

export default function TaxResearch() {
  const [query, setQuery] = useState("");
  const [jurisdictions, setJurisdictions] = useState("US-FED");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ResearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const codes = jurisdictions
        .split(",")
        .map((c) => c.trim().toUpperCase())
        .filter(Boolean);
      const res = await submitResearch({
        query,
        jurisdiction_codes: codes,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Tax Research</h1>
        <p className="mt-1 text-sm text-gray-500">
          Submit a tax question. The agent researches IRC, OECD guidelines,
          bilateral treaties, and jurisdiction-specific statutes.
        </p>
      </div>

      {/* Input form */}
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border bg-white p-6 shadow-sm"
      >
        <label className="block text-sm font-medium text-gray-700">
          Research Question
        </label>
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          rows={4}
          className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          placeholder="e.g. What are the GILTI implications for a US parent with a Singapore manufacturing subsidiary?"
        />

        <div className="mt-4 flex items-end gap-4">
          <div className="flex-1">
            <label className="block text-sm font-medium text-gray-700">
              Jurisdictions
            </label>
            <input
              value={jurisdictions}
              onChange={(e) => setJurisdictions(e.target.value)}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              placeholder="US-FED, UK, DE"
            />
            <p className="mt-0.5 text-xs text-gray-400">
              Comma-separated codes: US-FED, US-CA, UK, DE, SG
            </p>
          </div>

          <button
            type="submit"
            disabled={loading || query.length < 10}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Search className="h-4 w-4" />
            {loading ? "Researching..." : "Research"}
          </button>
        </div>
      </form>

      {/* Error */}
      {error && (
        <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
          {error}
        </div>
      )}

      {/* Result */}
      {result && (
        <div className="space-y-4">
          {/* Meta bar */}
          <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-white px-5 py-3 shadow-sm">
            <span className="text-xs text-gray-500">
              ID: {result.id.slice(0, 8)}
            </span>
            <RiskBadge level={result.risk_level as RiskLevel} />
            {result.jurisdiction_codes.map((c) => (
              <span
                key={c}
                className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700"
              >
                {c}
              </span>
            ))}
          </div>

          {/* Analysis */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="border-b px-5 py-3">
              <h2 className="text-sm font-semibold text-gray-900">Analysis</h2>
            </div>
            <div className="analysis-prose max-h-[32rem] overflow-y-auto px-5 py-4">
              {result.analysis}
            </div>
          </div>

          {/* Citations */}
          {result.citations.length > 0 && (
            <div className="rounded-xl border bg-white shadow-sm">
              <div className="border-b px-5 py-3">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-gray-900">
                  <BookOpen className="h-4 w-4" />
                  Authority Citations ({result.citations.length})
                </h2>
              </div>
              <div className="divide-y text-sm">
                {result.citations.map((c, i) => (
                  <div key={i} className="px-5 py-3">
                    <p className="font-medium text-gray-800">
                      [{i + 1}] {c.citation_ref}
                    </p>
                    {c.title && (
                      <p className="text-gray-500">{c.title}</p>
                    )}
                    <p className="mt-0.5 text-xs text-gray-400">
                      {c.authority_type} &middot; {c.jurisdiction}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
