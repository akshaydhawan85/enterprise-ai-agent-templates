import React, { useState } from "react";
import { executeTool } from "../api";

const INDUSTRIES = ["general", "mechanical", "electronics", "pharmaceutical", "automotive"];

export default function DefectLogger() {
  const [description, setDescription] = useState("");
  const [industry, setIndustry] = useState("general");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleClassify = async () => {
    if (!description.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await executeTool("classify_defect", { description, industry });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const severityColor = (s: string) =>
    ({ critical: "bg-red-100 text-red-800", major: "bg-orange-100 text-orange-800", minor: "bg-yellow-100 text-yellow-800", observation: "bg-gray-100 text-gray-800" }[s] || "bg-gray-100");

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Defect Logger & Classifier</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="md:col-span-2">
            <label className="block text-sm font-medium text-gray-700 mb-1">Defect Description</label>
            <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)}
              className="w-full border rounded-lg p-3 text-sm" placeholder="Describe the defect observed (e.g., 'solder bridge between pins 3 and 4 on U12')" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Industry</label>
            <select value={industry} onChange={(e) => setIndustry(e.target.value)} className="w-full border rounded-lg p-3 text-sm">
              {INDUSTRIES.map((i) => <option key={i} value={i}>{i.charAt(0).toUpperCase() + i.slice(1)}</option>)}
            </select>
          </div>
        </div>
        <button onClick={handleClassify} disabled={loading || !description.trim()}
          className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 transition text-sm font-medium">
          {loading ? "Classifying..." : "Classify Defect"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold mb-4">Classification Result</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            <div><p className="text-xs text-gray-500">Defect Code</p><p className="font-mono font-bold">{result.defect_code}</p></div>
            <div><p className="text-xs text-gray-500">Name</p><p className="font-medium">{result.defect_name}</p></div>
            <div><p className="text-xs text-gray-500">Severity</p>
              <span className={`inline-block px-2 py-1 rounded text-xs font-medium ${severityColor(result.severity)}`}>{result.severity}</span>
            </div>
            <div><p className="text-xs text-gray-500">Confidence</p><p className="font-medium">{(result.confidence * 100).toFixed(0)}%</p></div>
          </div>
          <div className="mb-4">
            <p className="text-xs text-gray-500">Root Cause Category</p>
            <p className="text-sm">{result.root_cause_category}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500 mb-2">Recommended Actions</p>
            <ul className="space-y-1">
              {result.recommended_actions?.map((a: string, i: number) => (
                <li key={i} className="text-sm text-gray-700 flex items-start gap-2">
                  <span className="text-quality-500 mt-0.5">-</span>{a}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
