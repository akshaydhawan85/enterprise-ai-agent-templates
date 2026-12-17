import { useState } from "react";
import { searchRegulations } from "../api/client";
import { Jurisdiction, Authority } from "../types";
import type { RegulationOut, RegulationSearchParams } from "../types";
import {
  Search,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  X,
  FileText,
} from "lucide-react";

/* -----------------------------------------------------------------------
   Search regulations by jurisdiction, authority, topic, and date range.
   Results displayed as expandable cards showing regulation details.
   ----------------------------------------------------------------------- */

export default function RegulationSearch() {
  const [params, setParams] = useState<RegulationSearchParams>({
    jurisdiction: undefined,
    authority: undefined,
    topic: "",
    date_from: "",
    date_to: "",
  });
  const [results, setResults] = useState<RegulationOut[]>([]);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  function updateParam<K extends keyof RegulationSearchParams>(
    key: K,
    value: RegulationSearchParams[K],
  ) {
    setParams((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    setSearched(true);

    try {
      const clean: RegulationSearchParams = {};
      if (params.jurisdiction) clean.jurisdiction = params.jurisdiction;
      if (params.authority) clean.authority = params.authority;
      if (params.topic?.trim()) clean.topic = params.topic.trim();
      if (params.date_from) clean.date_from = params.date_from;
      if (params.date_to) clean.date_to = params.date_to;

      const data = await searchRegulations(clean);
      setResults(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  function handleClear() {
    setParams({
      jurisdiction: undefined,
      authority: undefined,
      topic: "",
      date_from: "",
      date_to: "",
    });
    setResults([]);
    setSearched(false);
    setError(null);
  }

  return (
    <div className="space-y-6">
      {/* Search form */}
      <form
        onSubmit={handleSearch}
        className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
      >
        <h2 className="text-sm font-semibold text-gray-700">Search Filters</h2>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-gray-600">
              Jurisdiction
            </label>
            <select
              value={params.jurisdiction ?? ""}
              onChange={(e) =>
                updateParam(
                  "jurisdiction",
                  e.target.value
                    ? (e.target.value as Jurisdiction)
                    : undefined,
                )
              }
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              <option value="">All jurisdictions</option>
              {Object.values(Jurisdiction).map((j) => (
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
              value={params.authority ?? ""}
              onChange={(e) =>
                updateParam(
                  "authority",
                  e.target.value ? (e.target.value as Authority) : undefined,
                )
              }
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              <option value="">All authorities</option>
              {Object.values(Authority).map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-600">
              Topic
            </label>
            <input
              type="text"
              value={params.topic ?? ""}
              onChange={(e) => updateParam("topic", e.target.value)}
              placeholder="e.g., climate disclosure"
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-600">
              Date From
            </label>
            <input
              type="date"
              value={params.date_from ?? ""}
              onChange={(e) => updateParam("date_from", e.target.value)}
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-600">
              Date To
            </label>
            <input
              type="date"
              value={params.date_to ?? ""}
              onChange={(e) => updateParam("date_to", e.target.value)}
              className="mt-1 block w-full rounded-lg border border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>
        </div>

        <div className="mt-5 flex gap-3">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-5 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            Search
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="inline-flex items-center gap-1.5 rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
          >
            <X className="h-4 w-4" />
            Clear
          </button>
        </div>
      </form>

      {/* Error */}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      {/* Results as cards */}
      {searched && !loading && (
        <div>
          <p className="mb-3 text-xs text-gray-500">
            {results.length} regulation{results.length !== 1 ? "s" : ""} found
          </p>

          {results.length === 0 ? (
            <div className="rounded-xl border border-gray-200 bg-white p-12 text-center shadow-sm">
              <Search className="mx-auto h-12 w-12 text-gray-300" />
              <p className="mt-4 text-sm text-gray-500">
                No regulations match your search criteria.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {results.map((reg) => {
                const isExpanded = expandedId === reg.id;
                return (
                  <div
                    key={reg.id}
                    className="rounded-xl border border-gray-200 bg-white shadow-sm"
                  >
                    <button
                      onClick={() =>
                        setExpandedId(isExpanded ? null : reg.id)
                      }
                      className="flex w-full items-center justify-between px-5 py-4 text-left hover:bg-gray-50"
                    >
                      <div className="flex-1">
                        <div className="flex flex-wrap items-center gap-3">
                          <FileText className="h-4 w-4 flex-shrink-0 text-gray-400" />
                          <p className="text-sm font-medium text-gray-900">
                            {reg.title}
                          </p>
                          <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-medium text-brand-700">
                            {reg.jurisdiction}
                          </span>
                          <span className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-medium text-gray-600">
                            {reg.authority}
                          </span>
                        </div>
                        <div className="mt-1 flex gap-4 pl-7 text-xs text-gray-400">
                          <span>
                            Created:{" "}
                            {new Date(reg.created_at).toLocaleDateString()}
                          </span>
                          {reg.effective_date && (
                            <span>
                              Effective:{" "}
                              {new Date(
                                reg.effective_date,
                              ).toLocaleDateString()}
                            </span>
                          )}
                        </div>
                      </div>
                      {isExpanded ? (
                        <ChevronUp className="h-5 w-5 flex-shrink-0 text-gray-400" />
                      ) : (
                        <ChevronDown className="h-5 w-5 flex-shrink-0 text-gray-400" />
                      )}
                    </button>

                    {isExpanded && (
                      <div className="border-t border-gray-100 bg-gray-50 px-5 py-4">
                        <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
                          <div>
                            <p className="font-medium text-gray-500">ID</p>
                            <p className="mt-0.5 font-mono text-gray-700">
                              {reg.id}
                            </p>
                          </div>
                          {reg.full_text_url && (
                            <div>
                              <p className="font-medium text-gray-500">
                                Source URL
                              </p>
                              <a
                                href={reg.full_text_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="mt-0.5 inline-flex items-center gap-1 break-all text-brand-600 hover:underline"
                              >
                                {reg.full_text_url}
                                <ExternalLink className="h-3 w-3 flex-shrink-0" />
                              </a>
                            </div>
                          )}
                        </div>
                        {reg.summary && (
                          <div className="mt-3">
                            <p className="text-xs font-medium text-gray-500">
                              Summary
                            </p>
                            <p className="mt-1 whitespace-pre-wrap text-xs text-gray-700">
                              {reg.summary}
                            </p>
                          </div>
                        )}
                        {reg.sections &&
                          Object.keys(reg.sections).length > 0 && (
                            <div className="mt-3">
                              <p className="text-xs font-medium text-gray-500">
                                Sections
                              </p>
                              <pre className="mt-1 max-h-48 overflow-auto rounded-lg bg-white p-3 text-[11px] text-gray-600">
                                {JSON.stringify(reg.sections, null, 2)}
                              </pre>
                            </div>
                          )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
