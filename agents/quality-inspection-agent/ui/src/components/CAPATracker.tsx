import React, { useState } from "react";
import { executeTool } from "../api";

const STEPS = ["D1 Team", "D2 Problem", "D3 Containment", "D4 Root Cause", "D5 Corrective", "D6 Implement", "D7 Prevent", "D8 Close"];
const PRIORITIES = ["low", "medium", "high", "critical"];

export default function CAPATracker() {
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState("medium");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleCreate = async () => {
    if (!title.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await executeTool("create_capa", { title, priority });
      setResult(res.result);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const priorityColor = (p: string) =>
    ({ critical: "bg-red-100 text-red-800", high: "bg-orange-100 text-orange-800", medium: "bg-yellow-100 text-yellow-800", low: "bg-green-100 text-green-800" }[p] || "bg-gray-100");

  return (
    <div>
      <h2 className="text-2xl font-bold text-gray-800 mb-6">CAPA Tracker (8D)</h2>

      <div className="bg-white rounded-lg shadow p-6 mb-6">
        <h3 className="font-semibold mb-3">Create New CAPA</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div className="md:col-span-2">
            <label className="block text-sm font-medium text-gray-700 mb-1">Problem Title</label>
            <input value={title} onChange={(e) => setTitle(e.target.value)} className="w-full border rounded-lg p-2 text-sm" placeholder="e.g., Solder bridging on PCB assy 1234" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Priority</label>
            <select value={priority} onChange={(e) => setPriority(e.target.value)} className="w-full border rounded-lg p-2 text-sm">
              {PRIORITIES.map((p) => <option key={p} value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>)}
            </select>
          </div>
        </div>
        <button onClick={handleCreate} disabled={loading || !title.trim()} className="px-6 py-2 bg-quality-600 text-white rounded-lg hover:bg-quality-700 disabled:opacity-50 text-sm font-medium">
          {loading ? "Creating..." : "Create CAPA"}
        </button>
      </div>

      {error && <div className="bg-red-50 text-red-700 p-3 rounded mb-4">{error}</div>}

      {result && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold">CAPA Created</h3>
            <span className={`px-3 py-1 rounded text-xs font-medium ${priorityColor(result.priority)}`}>{result.priority}</span>
          </div>
          <p className="text-sm text-gray-600 mb-2"><strong>Title:</strong> {result.title}</p>
          <p className="text-sm text-gray-600 mb-4"><strong>Due Date:</strong> {result.due_date}</p>

          <h4 className="font-medium text-sm text-gray-700 mb-2">8D Methodology Steps</h4>
          <div className="flex gap-1 mb-4">
            {STEPS.map((step, i) => (
              <div key={step} className={`flex-1 text-center py-2 rounded text-xs font-medium ${i === 0 ? "bg-quality-600 text-white" : "bg-gray-100 text-gray-500"}`}>
                {step}
              </div>
            ))}
          </div>

          {result.next_step && (
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <h5 className="font-medium text-blue-800 mb-2">Next Step: {result.next_step.step}</h5>
              <p className="text-sm text-blue-700 mb-2">{result.next_step.description}</p>
              <ul className="space-y-1">{result.next_step.checklist?.map((item: string, i: number) => (
                <li key={i} className="text-sm text-blue-600 flex items-center gap-2">
                  <input type="checkbox" className="rounded" /> {item}
                </li>
              ))}</ul>
              {result.next_step.tips && <p className="text-xs text-blue-500 mt-2 italic">Tip: {result.next_step.tips}</p>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
