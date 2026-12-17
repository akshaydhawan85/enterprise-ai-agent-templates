import React, { useState } from "react";
import type { Clause, ClauseCategory } from "../types";

interface Props {
  clauses: Clause[];
}

const CATEGORY_COLORS: Record<string, string> = {
  commercial: "bg-blue-100 text-blue-800",
  ip: "bg-purple-100 text-purple-800",
  liability: "bg-red-100 text-red-800",
  term: "bg-cyan-100 text-cyan-800",
  confidentiality: "bg-indigo-100 text-indigo-800",
  data: "bg-teal-100 text-teal-800",
  governance: "bg-gray-100 text-gray-800",
  employment: "bg-orange-100 text-orange-800",
  general: "bg-slate-100 text-slate-800",
};

export function ClausePanel({ clauses }: Props) {
  const [filter, setFilter] = useState<string>("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const categories = Array.from(new Set(clauses.map((c) => c.category)));
  const filtered = filter === "all" ? clauses : clauses.filter((c) => c.category === filter);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Extracted Clauses ({clauses.length})</h2>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="border rounded px-2 py-1 text-sm"
        >
          <option value="all">All Categories</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>{cat.charAt(0).toUpperCase() + cat.slice(1)}</option>
          ))}
        </select>
      </div>

      <div className="space-y-2">
        {filtered.map((clause) => (
          <div
            key={clause.id}
            className="border rounded-lg bg-white p-3 hover:shadow-sm transition"
          >
            <div
              className="flex items-center justify-between cursor-pointer"
              onClick={() => setExpandedId(expandedId === clause.id ? null : clause.id)}
            >
              <div className="flex items-center gap-2">
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${CATEGORY_COLORS[clause.category] || CATEGORY_COLORS.general}`}>
                  {clause.category}
                </span>
                <span className="font-medium text-sm">{clause.title}</span>
                {clause.section_number && (
                  <span className="text-xs text-gray-400">S{clause.section_number}</span>
                )}
              </div>
              <div className="flex items-center gap-2 text-xs text-gray-500">
                <span>{clause.clause_type.replace(/_/g, " ")}</span>
                <span className="px-1.5 py-0.5 bg-gray-100 rounded">
                  {(clause.confidence * 100).toFixed(0)}%
                </span>
              </div>
            </div>
            {expandedId === clause.id && (
              <div className="mt-3 pt-3 border-t">
                <p className="text-sm text-gray-700 whitespace-pre-wrap">{clause.text}</p>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
