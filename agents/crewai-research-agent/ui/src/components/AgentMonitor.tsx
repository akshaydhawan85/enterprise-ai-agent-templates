import React, { useEffect, useState, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import * as api from "../api";
import type { CrewStatus, AgentLog } from "../types";

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-gray-100 text-gray-700",
  running: "bg-blue-100 text-blue-700 animate-pulse",
  completed: "bg-green-100 text-green-700",
  failed: "bg-red-100 text-red-700",
};

export default function AgentMonitor() {
  const { projectId, executionId } = useParams<{ projectId: string; executionId: string }>();
  const [status, setStatus] = useState<CrewStatus | null>(null);
  const [error, setError] = useState("");

  const poll = useCallback(async () => {
    if (!projectId || !executionId) return;
    try {
      const data = await api.getExecutionStatus(projectId, executionId);
      setStatus(data);
    } catch (err) {
      setError("Failed to load execution status");
    }
  }, [projectId, executionId]);

  useEffect(() => {
    poll();
    const interval = setInterval(() => {
      if (status?.execution.status === "pending" || status?.execution.status === "running" || !status) {
        poll();
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [poll, status?.execution.status]);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!status) return <p className="text-gray-500">Loading execution...</p>;

  const { execution, agent_logs } = status;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Agent Monitor</h1>
          <p className="text-sm text-gray-500 mt-1">
            {execution.crew_type.replace(/_/g, " ")} crew &middot; {execution.process_type} process
          </p>
        </div>
        <div className="flex items-center space-x-3">
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${STATUS_STYLES[execution.status] || ""}`}>
            {execution.status}
          </span>
          {(execution.status === "pending" || execution.status === "running") && (
            <button
              onClick={async () => {
                if (projectId && executionId) {
                  await api.cancelExecution(projectId, executionId);
                  poll();
                }
              }}
              className="text-sm text-red-600 border border-red-300 px-3 py-1 rounded hover:bg-red-50"
            >
              Cancel
            </button>
          )}
        </div>
      </div>

      {/* Execution metadata */}
      <div className="bg-white rounded-lg shadow p-5 mb-6">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
          <div>
            <span className="text-gray-500">Started</span>
            <p className="font-medium">{execution.started_at ? new Date(execution.started_at).toLocaleString() : "--"}</p>
          </div>
          <div>
            <span className="text-gray-500">Completed</span>
            <p className="font-medium">
              {execution.completed_at ? new Date(execution.completed_at).toLocaleString() : "--"}
            </p>
          </div>
          <div>
            <span className="text-gray-500">Duration</span>
            <p className="font-medium">
              {execution.execution_time_seconds != null ? `${execution.execution_time_seconds.toFixed(1)}s` : "--"}
            </p>
          </div>
          <div>
            <span className="text-gray-500">Tokens Used</span>
            <p className="font-medium">
              {execution.total_tokens_used != null ? execution.total_tokens_used.toLocaleString() : "--"}
            </p>
          </div>
        </div>
        {execution.error_message && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded text-sm text-red-700">
            {execution.error_message}
          </div>
        )}
      </div>

      {/* Agent activity log */}
      <h2 className="font-semibold text-lg mb-3">Agent Activity</h2>
      {agent_logs.length === 0 ? (
        <p className="text-gray-500 text-sm">
          {execution.status === "running"
            ? "Agents are working... results will appear here."
            : "No agent activity recorded yet."}
        </p>
      ) : (
        <div className="space-y-4">
          {agent_logs.map((log: AgentLog, idx: number) => (
            <div key={log.id} className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center space-x-2">
                  <span className="w-6 h-6 bg-brand-100 text-brand-700 rounded-full flex items-center justify-center text-xs font-bold">
                    {idx + 1}
                  </span>
                  <h3 className="font-medium text-gray-900">{log.agent_role}</h3>
                </div>
                <span className="text-xs text-gray-400">{new Date(log.timestamp).toLocaleTimeString()}</span>
              </div>
              <p className="text-sm text-gray-500 mb-2">{log.task_description}</p>
              {log.output && (
                <pre className="text-xs bg-gray-50 rounded p-3 overflow-x-auto max-h-60 whitespace-pre-wrap">
                  {log.output}
                </pre>
              )}
              <div className="flex space-x-4 mt-2 text-xs text-gray-400">
                {log.tokens_used != null && <span>Tokens: {log.tokens_used.toLocaleString()}</span>}
                {log.execution_time_seconds != null && <span>Time: {log.execution_time_seconds.toFixed(1)}s</span>}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Result summary */}
      {execution.status === "completed" && execution.result_summary && (
        <div className="mt-6">
          <h2 className="font-semibold text-lg mb-3">Final Output</h2>
          <div className="bg-white rounded-lg shadow p-5">
            <pre className="text-sm whitespace-pre-wrap">{execution.result_summary}</pre>
          </div>
          <Link
            to={`/projects/${projectId}/reports`}
            className="inline-block mt-4 bg-brand-600 text-white px-4 py-2 rounded hover:bg-brand-700"
          >
            View Reports
          </Link>
        </div>
      )}
    </div>
  );
}
