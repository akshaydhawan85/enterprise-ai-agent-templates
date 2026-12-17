import React, { useState } from "react";
import { Search, FileText, ToggleLeft, ToggleRight } from "lucide-react";
import { searchDocuments } from "../api/client";

const DEAL_ROOM_ID = localStorage.getItem("deal_room_id") ?? "demo";

type SearchMode = "hybrid" | "vector" | "keyword";

export default function DocumentSearch() {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<SearchMode>("hybrid");
  const [results, setResults] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setError(null);
    try {
      const res = await searchDocuments(DEAL_ROOM_ID, query, mode);
      setResults(res.response);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const cycleMode = () => {
    const modes: SearchMode[] = ["hybrid", "vector", "keyword"];
    const next = modes[(modes.indexOf(mode) + 1) % modes.length];
    setMode(next);
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">Document Search</h2>

      {/* Search bar */}
      <form onSubmit={handleSearch} className="flex gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search clauses, terms, or ask a question..."
            className="w-full rounded-lg border border-gray-300 py-2.5 pl-10 pr-4 text-sm focus:border-legal-600 focus:outline-none focus:ring-1 focus:ring-legal-600"
          />
        </div>

        {/* Mode toggle */}
        <button
          type="button"
          onClick={cycleMode}
          className="flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          {mode === "hybrid" ? (
            <ToggleRight className="h-4 w-4 text-legal-600" />
          ) : (
            <ToggleLeft className="h-4 w-4 text-gray-400" />
          )}
          {mode === "hybrid" ? "Hybrid" : mode === "vector" ? "Semantic" : "Keyword"}
        </button>

        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-legal-700 px-5 py-2 text-sm font-medium text-white hover:bg-legal-800 disabled:opacity-50"
        >
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {/* Mode explanation */}
      <div className="rounded-lg border border-gray-200 bg-white p-4">
        <div className="flex gap-6 text-xs text-gray-500">
          <ModeChip active={mode === "hybrid"} label="Hybrid" desc="Vector + BM25 with RRF" />
          <ModeChip active={mode === "vector"} label="Semantic" desc="pgvector cosine similarity" />
          <ModeChip active={mode === "keyword"} label="Keyword" desc="OpenSearch BM25" />
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Results */}
      {results && (
        <div className="space-y-4">
          <h3 className="text-sm font-semibold text-gray-900">Search Results</h3>
          <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
            <div className="prose prose-sm max-w-none whitespace-pre-wrap text-gray-700">
              {results}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function ModeChip({
  active,
  label,
  desc,
}: {
  active: boolean;
  label: string;
  desc: string;
}) {
  return (
    <div className={`flex items-center gap-2 ${active ? "text-legal-700 font-medium" : ""}`}>
      <span
        className={`inline-block h-2 w-2 rounded-full ${active ? "bg-legal-600" : "bg-gray-300"}`}
      />
      <span>{label}:</span>
      <span className="text-gray-400">{desc}</span>
    </div>
  );
}
