import React, { useState } from "react";
import { api } from "../api/client";

interface Props {
  authId: string | null;
  onBack: () => void;
}

interface AppealResult {
  appeal_id: string;
  appeal_number: number;
  letter_preview: string;
  cited_evidence: string[];
  peer_reviewed_references: string[];
}

export default function AppealGenerator({ authId, onBack }: Props) {
  const [manualAuthId, setManualAuthId] = useState(authId || "");
  const [additionalEvidence, setAdditionalEvidence] = useState("");
  const [additionalNotes, setAdditionalNotes] = useState("");
  const [analystId, setAnalystId] = useState("analyst-1");
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<AppealResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetId = manualAuthId.trim();
    if (!targetId) {
      setError("Auth request ID is required");
      return;
    }

    setGenerating(true);
    setError(null);
    setResult(null);

    try {
      const payload: Record<string, unknown> = {
        analyst_id: analystId.trim() || "analyst-1",
      };
      if (additionalEvidence.trim()) payload.additional_evidence = additionalEvidence.trim();
      if (additionalNotes.trim()) payload.additional_clinical_notes = additionalNotes.trim();

      const res = await api.generateAppeal(targetId, payload);
      setResult(res as unknown as AppealResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Appeal generation failed");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div>
      <button onClick={onBack} className="text-sm text-clinical-500 hover:underline mb-4">
        &larr; Back to Dashboard
      </button>

      <h2 className="text-2xl font-bold mb-6">Appeal Generator</h2>
      <p className="text-gray-400 text-sm mb-6">
        Generate a clinically-grounded appeal letter for a denied prior authorization request.
        The AI agent will compile peer-reviewed references, clinical evidence, and regulatory arguments.
      </p>

      <div className="grid grid-cols-2 gap-6">
        {/* Form */}
        <form onSubmit={handleGenerate} className="space-y-4">
          {error && (
            <div className="bg-red-900/50 border border-red-700 rounded p-3 text-red-300 text-sm">
              {error}
            </div>
          )}

          <div className="bg-gray-800 rounded-lg p-6 space-y-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">Auth Request ID *</label>
              <input
                type="text"
                required
                value={manualAuthId}
                onChange={(e) => setManualAuthId(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white font-mono focus:border-clinical-500 focus:outline-none"
                placeholder="Enter the denied auth request ID"
              />
            </div>

            <div>
              <label className="block text-sm text-gray-400 mb-1">Analyst ID</label>
              <input
                type="text"
                value={analystId}
                onChange={(e) => setAnalystId(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none"
                placeholder="analyst-1"
              />
            </div>

            <div>
              <label className="block text-sm text-gray-400 mb-1">Additional Clinical Evidence</label>
              <textarea
                value={additionalEvidence}
                onChange={(e) => setAdditionalEvidence(e.target.value)}
                rows={4}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none resize-y"
                placeholder="Recent lab results, imaging findings, specialist opinions..."
              />
            </div>

            <div>
              <label className="block text-sm text-gray-400 mb-1">Additional Clinical Notes</label>
              <textarea
                value={additionalNotes}
                onChange={(e) => setAdditionalNotes(e.target.value)}
                rows={3}
                className="w-full bg-gray-900 border border-gray-700 rounded px-3 py-2 text-white focus:border-clinical-500 focus:outline-none resize-y"
                placeholder="Any additional notes for the appeal..."
              />
            </div>

            <button
              type="submit"
              disabled={generating}
              className={`w-full px-4 py-3 rounded font-semibold transition-colors ${
                generating
                  ? "bg-gray-600 cursor-not-allowed"
                  : "bg-purple-600 hover:bg-purple-700 text-white"
              }`}
            >
              {generating ? "Generating Appeal Letter..." : "Generate Appeal"}
            </button>
          </div>
        </form>

        {/* Result */}
        <div>
          {result ? (
            <div className="bg-gray-800 rounded-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold">Appeal #{result.appeal_number}</h3>
                <span className="text-xs text-gray-500 font-mono">{result.appeal_id}</span>
              </div>

              <div className="bg-gray-900 rounded p-4 text-sm text-gray-300 whitespace-pre-wrap max-h-[50vh] overflow-y-auto mb-4">
                {result.letter_preview}
              </div>

              {result.cited_evidence.length > 0 && (
                <div className="mb-4">
                  <h4 className="text-sm font-semibold text-gray-400 mb-2">Cited Evidence</h4>
                  <ul className="space-y-1">
                    {result.cited_evidence.map((ev, i) => (
                      <li key={i} className="text-xs text-gray-300 bg-gray-900 rounded px-2 py-1">
                        {ev}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.peer_reviewed_references.length > 0 && (
                <div>
                  <h4 className="text-sm font-semibold text-gray-400 mb-2">
                    Peer-Reviewed References
                  </h4>
                  <ul className="space-y-1">
                    {result.peer_reviewed_references.map((ref, i) => (
                      <li key={i} className="text-xs text-blue-300 bg-gray-900 rounded px-2 py-1">
                        {ref}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-gray-800 rounded-lg p-6 text-center text-gray-400">
              <p className="text-lg mb-2">No appeal generated yet</p>
              <p className="text-sm">
                Enter a denied auth request ID and click Generate Appeal to create
                a clinically-grounded appeal letter with peer-reviewed citations.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
