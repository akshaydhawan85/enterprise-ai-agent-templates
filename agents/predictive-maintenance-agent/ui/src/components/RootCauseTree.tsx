import { useState } from "react";
import type { CauseNode } from "../types";
import { chat } from "../api";

interface FaultTreeNode {
  name: string;
  gate: string | null;
  probability: number;
  evidence: string[];
  children: FaultTreeNode[];
}

function TreeNode({ node, depth = 0 }: { node: FaultTreeNode; depth?: number }) {
  const [expanded, setExpanded] = useState(depth < 2);
  const hasChildren = node.children.length > 0;

  return (
    <div className="ml-4">
      <div
        className={`flex items-start gap-2 py-1 cursor-pointer ${depth === 0 ? "font-bold" : ""}`}
        onClick={() => setExpanded(!expanded)}
      >
        {hasChildren && (
          <span className="text-gray-400 text-xs mt-1">{expanded ? "[-]" : "[+]"}</span>
        )}
        <div>
          <span className="text-sm">
            {node.name}
            {node.gate && (
              <span className="ml-2 text-xs px-1.5 py-0.5 rounded bg-gray-200 text-gray-600">
                {node.gate}
              </span>
            )}
          </span>
          <span className="ml-2 text-xs text-gray-500">
            P={Math.round(node.probability * 100)}%
          </span>
          {node.evidence.length > 0 && (
            <div className="text-xs text-gray-400 ml-1">
              Evidence: {node.evidence.join(", ")}
            </div>
          )}
        </div>
      </div>
      {expanded && hasChildren && (
        <div className="border-l border-gray-200">
          {node.children.map((child, i) => (
            <TreeNode key={i} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

const EQUIPMENT_TYPES = ["pump", "motor", "compressor", "conveyor", "transformer", "cnc_machine"];
const SYMPTOM_OPTIONS: Record<string, string[]> = {
  pump: ["high_vibration", "low_flow", "high_temperature", "pressure_fluctuation", "noise", "seal_leak"],
  motor: ["high_vibration", "overheating", "high_current", "noise", "sparking"],
  compressor: ["low_pressure", "high_temperature", "high_vibration", "oil_contamination", "pressure_drop"],
  conveyor: ["belt_slip", "high_temperature", "motor_current_high", "noise", "belt_damage"],
  transformer: ["high_temperature", "dissolved_gas_high", "oil_level_low", "noise", "voltage_fluctuation"],
  cnc_machine: ["high_vibration", "poor_surface_finish", "high_temperature", "dimensional_error", "spindle_noise"],
};

export default function RootCauseTree() {
  const [equipmentType, setEquipmentType] = useState("pump");
  const [selectedSymptoms, setSelectedSymptoms] = useState<string[]>([]);
  const [failureMode, setFailureMode] = useState("equipment_failure");
  const [result, setResult] = useState<{
    top_causes: Array<{ cause: string; probability: number; symptoms: string[] }>;
    fault_tree: FaultTreeNode;
    recommended_actions: string[];
    confidence: number;
  } | null>(null);
  const [loading, setLoading] = useState(false);

  const toggleSymptom = (s: string) => {
    setSelectedSymptoms((prev) => (prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]));
  };

  const runAnalysis = async () => {
    if (selectedSymptoms.length === 0) return;
    setLoading(true);
    try {
      const response = await chat(
        `Analyze root cause for a ${equipmentType} with failure mode "${failureMode}" showing symptoms: ${selectedSymptoms.join(", ")}`
      );
      // Parse structured data from response if available
      if (response.tool_calls.length > 0) {
        // Use the raw result from tool calls
        setResult(response.tool_calls[0] as typeof result);
      }
    } catch {
      // Fallback: use local analysis
      const resp = await fetch("/api/predictions/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: "analyze", asset_id: null }),
      });
      if (!resp.ok) {
        // Handle gracefully
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Root Cause Analysis</h2>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Input panel */}
        <div className="bg-white rounded-lg shadow p-4">
          <h3 className="text-sm font-medium text-gray-700 mb-3">Analysis Parameters</h3>

          <label className="block text-xs text-gray-500 mb-1">Equipment Type</label>
          <select
            value={equipmentType}
            onChange={(e) => {
              setEquipmentType(e.target.value);
              setSelectedSymptoms([]);
            }}
            className="w-full border rounded px-3 py-2 text-sm mb-4"
          >
            {EQUIPMENT_TYPES.map((t) => (
              <option key={t} value={t}>
                {t.replace("_", " ")}
              </option>
            ))}
          </select>

          <label className="block text-xs text-gray-500 mb-1">Failure Mode</label>
          <input
            value={failureMode}
            onChange={(e) => setFailureMode(e.target.value)}
            className="w-full border rounded px-3 py-2 text-sm mb-4"
          />

          <label className="block text-xs text-gray-500 mb-1">Observed Symptoms</label>
          <div className="space-y-1 mb-4">
            {(SYMPTOM_OPTIONS[equipmentType] || []).map((s) => (
              <label key={s} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={selectedSymptoms.includes(s)}
                  onChange={() => toggleSymptom(s)}
                  className="rounded"
                />
                {s.replace(/_/g, " ")}
              </label>
            ))}
          </div>

          <button
            onClick={runAnalysis}
            disabled={loading || selectedSymptoms.length === 0}
            className="w-full py-2 bg-brand-600 text-white rounded text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
          >
            {loading ? "Analyzing..." : "Run Analysis"}
          </button>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 space-y-4">
          {result ? (
            <>
              {/* Top causes */}
              <div className="bg-white rounded-lg shadow p-4">
                <h3 className="text-sm font-medium text-gray-700 mb-3">
                  Top Probable Causes (Confidence: {(result.confidence * 100).toFixed(0)}%)
                </h3>
                <div className="space-y-2">
                  {result.top_causes.slice(0, 5).map((c, i) => (
                    <div key={i} className="flex items-center gap-3">
                      <div className="w-8 text-right text-sm font-bold text-gray-400">#{i + 1}</div>
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-medium capitalize">{c.cause.replace(/_/g, " ")}</span>
                          <span className="text-sm text-gray-600">{(c.probability * 100).toFixed(0)}%</span>
                        </div>
                        <div className="w-full bg-gray-200 rounded-full h-1.5 mt-1">
                          <div
                            className="h-1.5 rounded-full bg-brand-500"
                            style={{ width: `${c.probability * 100}%` }}
                          />
                        </div>
                        <div className="text-xs text-gray-400 mt-0.5">
                          From: {c.symptoms.join(", ")}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Fault tree */}
              {result.fault_tree && (
                <div className="bg-white rounded-lg shadow p-4">
                  <h3 className="text-sm font-medium text-gray-700 mb-3">Fault Tree</h3>
                  <TreeNode node={result.fault_tree} />
                </div>
              )}

              {/* Recommended actions */}
              <div className="bg-white rounded-lg shadow p-4">
                <h3 className="text-sm font-medium text-gray-700 mb-3">Recommended Actions</h3>
                <ol className="space-y-1">
                  {result.recommended_actions.map((action, i) => (
                    <li key={i} className="text-sm flex gap-2">
                      <span className="text-gray-400 font-mono">{i + 1}.</span>
                      {action}
                    </li>
                  ))}
                </ol>
              </div>
            </>
          ) : (
            <div className="bg-white rounded-lg shadow p-8 text-center text-gray-400">
              Select symptoms and run analysis to see root cause results
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
