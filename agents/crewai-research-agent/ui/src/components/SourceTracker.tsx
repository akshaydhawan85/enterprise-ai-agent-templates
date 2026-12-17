import React, { useEffect, useState, useCallback } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api";
import type { Source, CrewExecution } from "../types";

export default function SourceTracker() {
  const { projectId } = useParams<{ projectId: string }>();
  const [sources, setSources] = useState<Source[]>([]);
  const [executions, setExecutions] = useState<CrewExecution[]>([]);
  const [selectedExecution, setSelectedExecution] = useState<string>("");
  const [loading, setLoading] = useState(true);

  const loadExecutions = useCallback(async () => {
    if (!projectId) return;
    const execs = await api.listExecutions(projectId);
    setExecutions(execs);
    if (execs.length > 0) {
      setSelectedExecution(execs[0].id);
    }
    setLoading(false);
  }, [projectId]);

  const loadSources = useCallback(async () => {
    if (!projectId || !selectedExecution) return;
    const srcs = await api.getExecutionSources(projectId, selectedExecution);
    setSources(srcs);
  }, [projectId, selectedExecution]);

  useEffect(() => {
    loadExecutions();
  }, [loadExecutions]);

  useEffect(() => {
    if (selectedExecution) loadSources();
  }, [selectedExecution, loadSources]);

  if (loading) return <p className="text-gray-500">Loading...</p>;

  const credibilityColor = (score: number | null) => {
    if (score === null) return "text-gray-400";
    if (score >= 0.8) return "text-green-600";
    if (score >= 0.6) return "text-yellow-600";
    return "text-red-600";
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-2">Source Tracker</h1>
      <p className="text-gray-500 text-sm mb-6">Track sources and citations used by research agents.</p>

      {/* Execution selector */}
      {executions.length > 0 && (
        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-1">Crew Execution</label>
          <select
            value={selectedExecution}
            onChange={(e) => setSelectedExecution(e.target.value)}
            className="border rounded px-3 py-2 w-full max-w-md"
          >
            {executions.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.crew_type.replace(/_/g, " ")} - {new Date(ex.created_at).toLocaleString()} ({ex.status})
              </option>
            ))}
          </select>
        </div>
      )}

      {/* Source table */}
      {sources.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-8 text-center">
          <p className="text-gray-500">No sources recorded for this execution.</p>
        </div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="px-4 py-3 font-medium text-gray-700">Source</th>
                <th className="px-4 py-3 font-medium text-gray-700">Type</th>
                <th className="px-4 py-3 font-medium text-gray-700">Credibility</th>
                <th className="px-4 py-3 font-medium text-gray-700">Retrieved</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {sources.map((src) => (
                <tr key={src.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <p className="font-medium text-gray-900">{src.title}</p>
                    {src.url && (
                      <a href={src.url} className="text-xs text-brand-600 hover:underline" target="_blank" rel="noreferrer">
                        {src.url}
                      </a>
                    )}
                    {src.snippet && <p className="text-xs text-gray-500 mt-1 line-clamp-2">{src.snippet}</p>}
                  </td>
                  <td className="px-4 py-3">
                    <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">{src.source_type}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`font-medium ${credibilityColor(src.credibility_score)}`}>
                      {src.credibility_score != null ? `${(src.credibility_score * 100).toFixed(0)}%` : "--"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-500">{new Date(src.retrieved_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
