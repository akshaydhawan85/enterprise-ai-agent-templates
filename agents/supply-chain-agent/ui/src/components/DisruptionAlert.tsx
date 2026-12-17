import { useState, useCallback } from "react";
import { AlertTriangle, Send, Loader2 } from "lucide-react";
import { reportDisruption, fetchDisruption } from "../api/client";
import { usePolling } from "../hooks/usePolling";
import type { Disruption, DisruptionType, DisruptionCreate } from "../types";
import { SeverityBadge, DisruptionStatusBadge } from "./StatusBadge";

const DISRUPTION_TYPES: { value: DisruptionType; label: string }[] = [
  { value: "weather", label: "Weather" },
  { value: "geopolitical", label: "Geopolitical" },
  { value: "supplier_failure", label: "Supplier Failure" },
  { value: "logistics_delay", label: "Logistics Delay" },
  { value: "quality_issue", label: "Quality Issue" },
  { value: "demand_spike", label: "Demand Spike" },
  { value: "port_congestion", label: "Port Congestion" },
  { value: "raw_material_shortage", label: "Raw Material Shortage" },
];

export default function DisruptionAlert() {
  const [form, setForm] = useState<DisruptionCreate>({
    title: "",
    description: "",
    disruption_type: "weather",
    region: "",
    affected_suppliers: [],
    affected_materials: [],
    reported_by: "",
  });
  const [suppliersText, setSuppliersText] = useState("");
  const [materialsText, setMaterialsText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<Disruption | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Poll the disruption status after submission
  const pollFetcher = useCallback(
    () => (submitted ? fetchDisruption(submitted.id) : Promise.reject("no id")),
    [submitted],
  );
  const { data: polledDisruption } = usePolling<Disruption>(pollFetcher, 3_000, !!submitted);

  const displayDisruption = polledDisruption || submitted;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const payload: DisruptionCreate = {
        ...form,
        affected_suppliers: suppliersText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        affected_materials: materialsText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      };
      const result = await reportDisruption(payload);
      setSubmitted(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleReset() {
    setSubmitted(null);
    setForm({
      title: "",
      description: "",
      disruption_type: "weather",
      region: "",
      affected_suppliers: [],
      affected_materials: [],
      reported_by: "",
    });
    setSuppliersText("");
    setMaterialsText("");
    setError(null);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Report Disruption</h1>
        <p className="mt-1 text-sm text-gray-500">
          Submit a new supply chain disruption for AI-powered analysis and response planning
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Form */}
        <div className="card">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <AlertTriangle size={18} className="text-orange-500" />
              Disruption Details
            </h2>
          </div>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="label-text">Title</label>
              <input
                className="input-field"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Typhoon Gaemi approaching Taiwan"
                required
              />
            </div>

            <div>
              <label className="label-text">Disruption Type</label>
              <select
                className="input-field"
                value={form.disruption_type}
                onChange={(e) =>
                  setForm({ ...form, disruption_type: e.target.value as DisruptionType })
                }
              >
                {DISRUPTION_TYPES.map((dt) => (
                  <option key={dt.value} value={dt.value}>
                    {dt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="label-text">Region</label>
              <input
                className="input-field"
                value={form.region}
                onChange={(e) => setForm({ ...form, region: e.target.value })}
                placeholder="e.g. East Asia, US Gulf Coast"
                required
              />
            </div>

            <div>
              <label className="label-text">Description</label>
              <textarea
                className="input-field min-h-[80px]"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Detailed description of the disruption..."
                required
              />
            </div>

            <div>
              <label className="label-text">Affected Suppliers (comma-separated IDs)</label>
              <input
                className="input-field"
                value={suppliersText}
                onChange={(e) => setSuppliersText(e.target.value)}
                placeholder="SUP-001, SUP-002"
              />
            </div>

            <div>
              <label className="label-text">Affected Materials (comma-separated)</label>
              <input
                className="input-field"
                value={materialsText}
                onChange={(e) => setMaterialsText(e.target.value)}
                placeholder="MAT-100, MAT-200"
              />
            </div>

            <div>
              <label className="label-text">Reported By</label>
              <input
                className="input-field"
                value={form.reported_by}
                onChange={(e) => setForm({ ...form, reported_by: e.target.value })}
                placeholder="Your name or team"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <div className="flex gap-3">
              <button type="submit" className="btn-primary flex items-center gap-2" disabled={submitting}>
                {submitting ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
                {submitting ? "Submitting..." : "Report Disruption"}
              </button>
              {submitted && (
                <button type="button" className="btn-secondary" onClick={handleReset}>
                  Report Another
                </button>
              )}
            </div>
          </form>
        </div>

        {/* Result / Status */}
        <div className="card">
          <div className="card-header">
            <h2 className="text-lg font-semibold">Analysis Status</h2>
          </div>

          {displayDisruption ? (
            <div className="space-y-4">
              <div className="flex items-center gap-3">
                <DisruptionStatusBadge status={displayDisruption.status} />
                <SeverityBadge severity={displayDisruption.severity} />
              </div>

              <div>
                <p className="text-sm font-medium text-gray-900">{displayDisruption.title}</p>
                <p className="mt-1 text-xs text-gray-500">ID: {displayDisruption.id}</p>
              </div>

              {displayDisruption.status === "analysing" && (
                <div className="flex items-center gap-2 text-sm text-purple-600">
                  <Loader2 size={16} className="animate-spin" />
                  Multi-agent analysis in progress...
                </div>
              )}

              {displayDisruption.analyst_notes && (
                <div>
                  <p className="text-sm font-medium text-gray-700">Analyst Notes</p>
                  <div className="mt-1 max-h-64 overflow-y-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-xs text-gray-600">
                    {displayDisruption.analyst_notes}
                  </div>
                </div>
              )}

              {displayDisruption.response_plan && (
                <div>
                  <p className="text-sm font-medium text-gray-700">
                    Response Plan ({displayDisruption.response_plan.actions.length} actions)
                  </p>
                  <div className="mt-2 space-y-2">
                    {displayDisruption.response_plan.actions.map((action, idx) => (
                      <div
                        key={action.id}
                        className="rounded-lg border border-gray-100 p-2 text-xs"
                      >
                        <span className="font-medium text-gray-700">
                          {idx + 1}. {action.action_type}
                        </span>
                        <p className="mt-0.5 text-gray-500">{action.description}</p>
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-xs text-gray-400">
                    Confidence: {(displayDisruption.response_plan.confidence_score * 100).toFixed(0)}
                    % | By: {displayDisruption.response_plan.recommended_by}
                  </p>
                </div>
              )}
            </div>
          ) : (
            <div className="flex h-48 items-center justify-center text-sm text-gray-400">
              Submit a disruption to see AI analysis results
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
