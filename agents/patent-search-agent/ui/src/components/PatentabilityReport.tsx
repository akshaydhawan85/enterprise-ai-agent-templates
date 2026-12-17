import React, { useState } from "react";
import { useAnalysis } from "../hooks/useAnalysis";
import type { PatentAnalysis, AnalysisType } from "../types";

const ANALYSIS_TYPES: { value: AnalysisType; label: string; desc: string }[] = [
  { value: "eligibility_101", label: "101 Eligibility", desc: "Alice/Mayo subject matter analysis" },
  { value: "novelty_102", label: "102 Novelty", desc: "Anticipation / prior art comparison" },
  { value: "obviousness_103", label: "103 Obviousness", desc: "Graham v. John Deere framework" },
  { value: "fto", label: "FTO Assessment", desc: "Freedom-to-operate claim mapping" },
  { value: "full_patentability", label: "Full Analysis", desc: "Complete 101 + 102 + 103 analysis" },
];

export default function PatentabilityReport() {
  const { analyses, create, isLoading } = useAnalysis();
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ title: "", analysis_type: "full_patentability" as AnalysisType, invention_description: "" });

  const handleCreate = async () => {
    await create(form);
    setShowCreate(false);
  };

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Patentability Analysis</h1>
        <button className="rounded bg-patent-600 px-4 py-2 text-white hover:bg-patent-700" onClick={() => setShowCreate(true)}>New Analysis</button>
      </div>

      {showCreate && (
        <div className="mb-6 rounded-lg bg-white p-6 shadow">
          <h2 className="mb-4 text-lg font-semibold">Create Analysis</h2>
          <input className="mb-3 w-full rounded border p-2" placeholder="Analysis title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <select className="mb-3 w-full rounded border p-2" value={form.analysis_type} onChange={(e) => setForm({ ...form, analysis_type: e.target.value as AnalysisType })}>
            {ANALYSIS_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label} - {t.desc}</option>)}
          </select>
          <textarea className="mb-3 w-full rounded border p-2" rows={4} placeholder="Invention description..." value={form.invention_description} onChange={(e) => setForm({ ...form, invention_description: e.target.value })} />
          <div className="flex gap-3">
            <button className="rounded bg-patent-600 px-4 py-2 text-white" onClick={handleCreate} disabled={isLoading}>Create</button>
            <button className="rounded border px-4 py-2" onClick={() => setShowCreate(false)}>Cancel</button>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {analyses.map((a: PatentAnalysis) => (
          <div key={a.id} className="rounded-lg bg-white p-4 shadow">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-semibold">{a.title}</h3>
                <div className="flex gap-3 text-sm text-gray-500">
                  <span className="rounded bg-purple-100 px-2 text-purple-700">{a.analysis_type.replace("_", " ")}</span>
                  <span className={a.status === "completed" ? "text-green-600" : "text-blue-600"}>{a.status}</span>
                  {a.confidence_score !== undefined && <span>Confidence: {(a.confidence_score * 100).toFixed(0)}%</span>}
                </div>
              </div>
              <div className="text-right text-sm text-gray-400">{new Date(a.created_at).toLocaleDateString()}</div>
            </div>
            {a.overall_conclusion && <p className="mt-2 text-sm text-gray-600">{a.overall_conclusion}</p>}
            {a.recommendations && a.recommendations.length > 0 && (
              <div className="mt-2 space-y-1">
                {a.recommendations.map((r, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <span className={`rounded px-1 ${r.priority === "high" ? "bg-red-100 text-red-700" : "bg-yellow-100 text-yellow-700"}`}>{r.priority}</span>
                    <span>{r.recommendation}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        {analyses.length === 0 && <p className="text-center text-gray-400">No analyses yet. Create one to get started.</p>}
      </div>
    </div>
  );
}
