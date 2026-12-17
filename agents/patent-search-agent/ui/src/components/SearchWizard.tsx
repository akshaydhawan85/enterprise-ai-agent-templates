import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useSearches } from "../hooks/useSearches";
import type { PatentSearch, SearchStrategy } from "../types";

const STRATEGIES: { value: SearchStrategy; label: string; desc: string }[] = [
  { value: "combined", label: "Combined", desc: "Keyword + Semantic + Classification + Citation" },
  { value: "keyword", label: "Keyword", desc: "Boolean keyword search across title/abstract/claims" },
  { value: "semantic", label: "Semantic", desc: "AI-powered meaning-based search" },
  { value: "classification", label: "Classification", desc: "CPC/IPC code-based search" },
  { value: "citation", label: "Citation", desc: "Follow citation chains from known patents" },
];

const DATABASES = ["USPTO", "EPO", "WIPO", "GooglePatents"];

export default function SearchWizard() {
  const navigate = useNavigate();
  const { searches, create, isLoading } = useSearches();
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({
    title: "",
    invention_description: "",
    keywords: "",
    cpc_codes: "",
    strategy: "combined" as SearchStrategy,
    databases: ["USPTO", "EPO"] as string[],
    max_results: 50,
  });

  const handleSubmit = async () => {
    const data = {
      ...form,
      keywords: form.keywords ? form.keywords.split(",").map((s) => s.trim()) : undefined,
      cpc_codes: form.cpc_codes ? form.cpc_codes.split(",").map((s) => s.trim()) : undefined,
    };
    const result = await create(data);
    if (result?.id) navigate(`/searches/${result.id}`);
  };

  const toggleDb = (db: string) => {
    setForm((f) => ({
      ...f,
      databases: f.databases.includes(db) ? f.databases.filter((d) => d !== db) : [...f.databases, db],
    }));
  };

  return (
    <div>
      <h1 className="mb-6 text-2xl font-bold">Prior Art Search</h1>
      <div className="grid grid-cols-3 gap-6">
        {/* Wizard panel */}
        <div className="col-span-2 rounded-lg bg-white p-6 shadow">
          {step === 0 && (
            <div>
              <h2 className="mb-4 text-lg font-semibold">Step 1: Describe Your Invention</h2>
              <input className="mb-3 w-full rounded border p-2" placeholder="Search title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
              <textarea className="mb-3 w-full rounded border p-2" rows={6} placeholder="Detailed invention description..." value={form.invention_description} onChange={(e) => setForm({ ...form, invention_description: e.target.value })} />
              <input className="mb-3 w-full rounded border p-2" placeholder="Keywords (comma-separated)" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} />
              <input className="mb-3 w-full rounded border p-2" placeholder="CPC codes (comma-separated, e.g. H04L9/32)" value={form.cpc_codes} onChange={(e) => setForm({ ...form, cpc_codes: e.target.value })} />
              <button className="rounded bg-patent-600 px-4 py-2 text-white hover:bg-patent-700" onClick={() => setStep(1)} disabled={!form.title || !form.invention_description}>
                Next: Strategy
              </button>
            </div>
          )}
          {step === 1 && (
            <div>
              <h2 className="mb-4 text-lg font-semibold">Step 2: Search Strategy</h2>
              <div className="mb-4 space-y-2">
                {STRATEGIES.map((s) => (
                  <label key={s.value} className={`flex cursor-pointer rounded border p-3 ${form.strategy === s.value ? "border-patent-500 bg-patent-50" : ""}`}>
                    <input type="radio" name="strategy" checked={form.strategy === s.value} onChange={() => setForm({ ...form, strategy: s.value })} className="mr-3 mt-1" />
                    <div><div className="font-medium">{s.label}</div><div className="text-sm text-gray-500">{s.desc}</div></div>
                  </label>
                ))}
              </div>
              <h3 className="mb-2 font-medium">Databases</h3>
              <div className="mb-4 flex gap-3">
                {DATABASES.map((db) => (
                  <label key={db} className="flex items-center gap-1">
                    <input type="checkbox" checked={form.databases.includes(db)} onChange={() => toggleDb(db)} /> {db}
                  </label>
                ))}
              </div>
              <div className="mb-4">
                <label className="block text-sm font-medium">Max Results: {form.max_results}</label>
                <input type="range" min={10} max={200} value={form.max_results} onChange={(e) => setForm({ ...form, max_results: +e.target.value })} className="w-full" />
              </div>
              <div className="flex gap-3">
                <button className="rounded border px-4 py-2" onClick={() => setStep(0)}>Back</button>
                <button className="rounded bg-patent-600 px-4 py-2 text-white hover:bg-patent-700" onClick={handleSubmit} disabled={isLoading}>
                  {isLoading ? "Searching..." : "Launch Search"}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Recent searches sidebar */}
        <div className="rounded-lg bg-white p-4 shadow">
          <h3 className="mb-3 font-semibold">Recent Searches</h3>
          {searches.length === 0 ? (
            <p className="text-sm text-gray-400">No searches yet</p>
          ) : (
            <div className="space-y-2">
              {searches.slice(0, 10).map((s: PatentSearch) => (
                <div key={s.id} className="cursor-pointer rounded border p-2 hover:bg-gray-50" onClick={() => navigate(`/searches/${s.id}`)}>
                  <div className="text-sm font-medium truncate">{s.title}</div>
                  <div className="flex justify-between text-xs text-gray-400">
                    <span className={`rounded px-1 ${s.status === "completed" ? "bg-green-100 text-green-700" : s.status === "running" ? "bg-blue-100 text-blue-700" : "bg-gray-100"}`}>
                      {s.status}
                    </span>
                    <span>{s.result_count} results</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
