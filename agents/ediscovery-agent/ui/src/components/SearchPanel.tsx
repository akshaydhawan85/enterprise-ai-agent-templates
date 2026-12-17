import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { searchDocuments } from "../api";
import type { SearchRequest, SearchResponse } from "../types";
import { Search, Filter } from "lucide-react";
import clsx from "clsx";

export default function SearchPanel() {
  const { matterId } = useParams<{ matterId: string }>();
  const [query, setQuery] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<SearchRequest>({ page: 1, page_size: 50 });
  const [results, setResults] = useState<SearchResponse | null>(null);

  const searchMut = useMutation({
    mutationFn: (params: SearchRequest) => searchDocuments(matterId!, params).then((r) => r.data),
    onSuccess: setResults,
  });

  const handleSearch = () => {
    searchMut.mutate({ ...filters, query: query || undefined });
  };

  return (
    <div>
      <h2 className="text-xl font-bold mb-4">Document Search</h2>

      {/* Search bar */}
      <div className="flex gap-2 mb-4">
        <div className="flex-1 relative">
          <Search size={16} className="absolute left-3 top-2.5 text-gray-400" />
          <input
            type="text"
            placeholder="Search documents..."
            className="w-full border rounded-lg pl-9 pr-3 py-2 text-sm"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          />
        </div>
        <button onClick={() => setShowFilters(!showFilters)} className="flex items-center gap-1 border rounded-lg px-3 py-2 text-sm hover:bg-gray-50">
          <Filter size={14} /> Filters
        </button>
        <button onClick={handleSearch} className="bg-navy-900 text-white px-4 py-2 rounded-lg text-sm">
          Search
        </button>
      </div>

      {/* Filters */}
      {showFilters && (
        <div className="bg-white rounded-lg shadow p-4 mb-4 grid grid-cols-3 gap-3 text-sm">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Status</label>
            <select className="w-full border rounded px-2 py-1 text-xs" onChange={(e) => setFilters({ ...filters, status: e.target.value ? [e.target.value] : undefined })}>
              <option value="">All</option>
              <option value="pending_review">Pending Review</option>
              <option value="reviewed">Reviewed</option>
              <option value="produced">Produced</option>
              <option value="withheld">Withheld</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Relevance</label>
            <select className="w-full border rounded px-2 py-1 text-xs" onChange={(e) => setFilters({ ...filters, relevance_codes: e.target.value ? [e.target.value] : undefined })}>
              <option value="">All</option>
              <option value="relevant">Relevant</option>
              <option value="not_relevant">Not Relevant</option>
              <option value="hot">Hot</option>
              <option value="further_review">Further Review</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Privilege</label>
            <select className="w-full border rounded px-2 py-1 text-xs" onChange={(e) => setFilters({ ...filters, privilege_codes: e.target.value ? [e.target.value] : undefined })}>
              <option value="">All</option>
              <option value="not_privileged">Not Privileged</option>
              <option value="attorney_client">Attorney-Client</option>
              <option value="work_product">Work Product</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Date From</label>
            <input type="date" className="w-full border rounded px-2 py-1 text-xs" onChange={(e) => setFilters({ ...filters, date_from: e.target.value || undefined })} />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Date To</label>
            <input type="date" className="w-full border rounded px-2 py-1 text-xs" onChange={(e) => setFilters({ ...filters, date_to: e.target.value || undefined })} />
          </div>
          <div className="flex items-end gap-2">
            <label className="flex items-center gap-1 text-xs">
              <input type="checkbox" onChange={(e) => setFilters({ ...filters, is_hot: e.target.checked || undefined })} /> Hot Only
            </label>
            <label className="flex items-center gap-1 text-xs">
              <input type="checkbox" onChange={(e) => setFilters({ ...filters, is_duplicate: e.target.checked ? false : undefined })} /> Exclude Duplicates
            </label>
          </div>
        </div>
      )}

      {/* Results */}
      {searchMut.isPending && <p className="text-gray-500">Searching...</p>}
      {results && (
        <div>
          <p className="text-sm text-gray-500 mb-2">{results.total} documents found (page {results.page})</p>
          <div className="bg-white rounded-lg shadow divide-y">
            {results.documents.map((doc) => (
              <Link
                key={doc.id}
                to={`/matters/${matterId}/documents/${doc.id}`}
                className="flex items-center gap-4 p-3 hover:bg-gray-50"
              >
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{doc.file_name}</p>
                  {doc.email_subject && <p className="text-xs text-gray-500 truncate">{doc.email_subject}</p>}
                  <div className="flex gap-2 mt-1 text-[10px] text-gray-400">
                    <span>{doc.file_extension}</span>
                    <span>{doc.file_size_bytes ? `${(doc.file_size_bytes / 1024).toFixed(0)} KB` : ""}</span>
                    <span>{doc.email_from}</span>
                  </div>
                </div>
                <div className="flex gap-1">
                  {doc.relevance_code && (
                    <span className={clsx("text-[10px] px-2 py-0.5 rounded", doc.relevance_code === "hot" ? "bg-red-100 text-red-700" : doc.relevance_code === "relevant" ? "bg-green-100 text-green-700" : "bg-gray-100")}>
                      {doc.relevance_code}
                    </span>
                  )}
                  {doc.privilege_code && doc.privilege_code !== "not_privileged" && (
                    <span className="text-[10px] px-2 py-0.5 rounded bg-purple-100 text-purple-700">{doc.privilege_code.replace("_", " ")}</span>
                  )}
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
