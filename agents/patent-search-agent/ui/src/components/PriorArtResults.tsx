import React, { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getSearch } from "../api";
import type { PatentResult } from "../types";

export default function PriorArtResults() {
  const { id } = useParams<{ id: string }>();
  const { data, isLoading, error } = useQuery({ queryKey: ["search", id], queryFn: () => getSearch(id!), refetchInterval: (q) => q.state.data?.status === "running" ? 3000 : false });
  const [sortBy, setSortBy] = useState<"relevance" | "date" | "keyword">("relevance");
  const [filter, setFilter] = useState("");

  if (isLoading) return <div className="p-8">Loading search results...</div>;
  if (error) return <div className="p-8 text-red-600">Error: {(error as Error).message}</div>;
  if (!data) return null;

  const results = (data.results || [])
    .filter((r: PatentResult) => !filter || r.title.toLowerCase().includes(filter.toLowerCase()) || r.patent_number.includes(filter))
    .sort((a: PatentResult, b: PatentResult) => {
      if (sortBy === "relevance") return b.relevance_score - a.relevance_score;
      if (sortBy === "keyword") return b.keyword_score - a.keyword_score;
      return new Date(b.filing_date || 0).getTime() - new Date(a.filing_date || 0).getTime();
    });

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{data.title}</h1>
          <p className="text-sm text-gray-500">
            Status: <span className={data.status === "completed" ? "text-green-600" : "text-blue-600"}>{data.status}</span>
            {" "} | {data.result_count} results | Strategy: {data.strategy}
          </p>
        </div>
        <Link to="/searches" className="rounded border px-3 py-1 text-sm hover:bg-gray-50">Back to Searches</Link>
      </div>

      <div className="mb-4 flex gap-3">
        <input className="flex-1 rounded border px-3 py-1" placeholder="Filter results..." value={filter} onChange={(e) => setFilter(e.target.value)} />
        <select className="rounded border px-3 py-1" value={sortBy} onChange={(e) => setSortBy(e.target.value as any)}>
          <option value="relevance">Sort: Relevance</option>
          <option value="keyword">Sort: Keyword Score</option>
          <option value="date">Sort: Filing Date</option>
        </select>
      </div>

      <div className="space-y-3">
        {results.map((r: PatentResult) => (
          <div key={r.id} className="rounded-lg bg-white p-4 shadow hover:shadow-md">
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm text-patent-600">{r.patent_number}</span>
                  {r.is_expired && <span className="rounded bg-gray-200 px-1 text-xs">Expired</span>}
                  {r.jurisdiction && <span className="rounded bg-blue-100 px-1 text-xs text-blue-700">{r.jurisdiction}</span>}
                </div>
                <h3 className="mt-1 font-semibold">{r.title}</h3>
                {r.abstract && <p className="mt-1 text-sm text-gray-600 line-clamp-2">{r.abstract}</p>}
                <div className="mt-2 flex gap-4 text-xs text-gray-400">
                  {r.assignee && <span>Assignee: {r.assignee}</span>}
                  {r.filing_date && <span>Filed: {new Date(r.filing_date).toLocaleDateString()}</span>}
                  {r.source_database && <span>Source: {r.source_database}</span>}
                </div>
                {r.cpc_codes && r.cpc_codes.length > 0 && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    {r.cpc_codes.slice(0, 5).map((c) => <span key={c} className="rounded bg-gray-100 px-1 text-xs">{c}</span>)}
                  </div>
                )}
              </div>
              <div className="ml-4 text-right">
                <div className="text-lg font-bold text-patent-600">{(r.relevance_score * 100).toFixed(1)}%</div>
                <div className="space-y-0.5 text-xs text-gray-400">
                  <div>Keyword: {(r.keyword_score * 100).toFixed(0)}%</div>
                  <div>Semantic: {(r.semantic_score * 100).toFixed(0)}%</div>
                  <div>CPC: {(r.classification_score * 100).toFixed(0)}%</div>
                  <div>Citation: {(r.citation_score * 100).toFixed(0)}%</div>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {results.length === 0 && data.status === "completed" && (
        <div className="mt-8 text-center text-gray-400">No results found. Try adjusting your search criteria.</div>
      )}
    </div>
  );
}
