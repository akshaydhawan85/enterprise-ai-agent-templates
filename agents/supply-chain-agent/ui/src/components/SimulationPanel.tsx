import { useState } from "react";
import { BarChart3, Loader2, Play } from "lucide-react";
import { runSimulation } from "../api/client";
import type { SimulationScenario, SimulationResult, ConfidenceInterval, DisruptionType } from "../types";

function CITable({ label, ci }: { label: string; ci: ConfidenceInterval }) {
  return (
    <div className="rounded-lg border border-gray-200 p-4">
      <h4 className="mb-2 text-sm font-semibold text-gray-700">{label}</h4>
      <table className="w-full text-sm">
        <tbody className="divide-y divide-gray-50">
          <tr>
            <td className="py-1 text-gray-500">Mean</td>
            <td className="py-1 text-right font-medium">{ci.mean.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">Median</td>
            <td className="py-1 text-right">{ci.median.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">Std Dev</td>
            <td className="py-1 text-right">{ci.std_dev.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">
              {(ci.confidence_level * 100).toFixed(0)}% CI Lower
            </td>
            <td className="py-1 text-right">{ci.lower_bound.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">
              {(ci.confidence_level * 100).toFixed(0)}% CI Upper
            </td>
            <td className="py-1 text-right">{ci.upper_bound.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">Min</td>
            <td className="py-1 text-right">{ci.min_value.toFixed(4)}</td>
          </tr>
          <tr>
            <td className="py-1 text-gray-500">Max</td>
            <td className="py-1 text-right">{ci.max_value.toFixed(4)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

export default function SimulationPanel() {
  const [form, setForm] = useState<SimulationScenario>({
    name: "",
    description: "",
    disruption_type: undefined,
    affected_suppliers: [],
    affected_materials: [],
    lead_time_increase_pct: 0,
    demand_change_pct: 0,
    supplier_reliability_override: undefined,
    duration_days: 30,
    iterations: 1000,
  });
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const res = await runSimulation(form);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Monte Carlo Simulation</h1>
        <p className="mt-1 text-sm text-gray-500">
          Configure and run what-if scenarios with confidence intervals
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Config panel */}
        <div className="card lg:col-span-1">
          <div className="card-header">
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <BarChart3 size={18} className="text-blue-500" />
              Scenario Config
            </h2>
          </div>

          <form onSubmit={handleRun} className="space-y-3">
            <div>
              <label className="label-text">Scenario Name</label>
              <input
                className="input-field"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Taiwan typhoon impact"
                required
              />
            </div>

            <div>
              <label className="label-text">Disruption Type (optional)</label>
              <select
                className="input-field"
                value={form.disruption_type ?? ""}
                onChange={(e) =>
                  setForm({
                    ...form,
                    disruption_type: (e.target.value || undefined) as DisruptionType | undefined,
                  })
                }
              >
                <option value="">None</option>
                <option value="weather">Weather</option>
                <option value="geopolitical">Geopolitical</option>
                <option value="supplier_failure">Supplier Failure</option>
                <option value="logistics_delay">Logistics Delay</option>
                <option value="port_congestion">Port Congestion</option>
                <option value="raw_material_shortage">Raw Material Shortage</option>
              </select>
            </div>

            <div>
              <label className="label-text">Iterations</label>
              <input
                type="number"
                className="input-field"
                value={form.iterations}
                onChange={(e) => setForm({ ...form, iterations: parseInt(e.target.value) || 1000 })}
                min={100}
                max={50000}
              />
            </div>

            <div>
              <label className="label-text">Time Horizon (days)</label>
              <input
                type="number"
                className="input-field"
                value={form.duration_days}
                onChange={(e) => setForm({ ...form, duration_days: parseInt(e.target.value) || 30 })}
                min={1}
                max={365}
              />
            </div>

            <div>
              <label className="label-text">Lead Time Increase (%)</label>
              <input
                type="number"
                className="input-field"
                value={form.lead_time_increase_pct}
                onChange={(e) =>
                  setForm({ ...form, lead_time_increase_pct: parseFloat(e.target.value) || 0 })
                }
                step="5"
              />
            </div>

            <div>
              <label className="label-text">Demand Change (%)</label>
              <input
                type="number"
                className="input-field"
                value={form.demand_change_pct}
                onChange={(e) =>
                  setForm({ ...form, demand_change_pct: parseFloat(e.target.value) || 0 })
                }
                step="5"
              />
            </div>

            <div>
              <label className="label-text">Supplier Reliability Override (0-1)</label>
              <input
                type="number"
                className="input-field"
                value={form.supplier_reliability_override ?? ""}
                onChange={(e) =>
                  setForm({
                    ...form,
                    supplier_reliability_override: e.target.value
                      ? parseFloat(e.target.value)
                      : undefined,
                  })
                }
                step="0.05"
                min="0"
                max="1"
                placeholder="Leave blank for default (0.90)"
              />
            </div>

            <div>
              <label className="label-text">Description</label>
              <textarea
                className="input-field min-h-[60px]"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Optional scenario description..."
              />
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <button type="submit" className="btn-primary flex w-full items-center justify-center gap-2" disabled={running}>
              {running ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
              {running ? "Running simulation..." : "Run Simulation"}
            </button>
          </form>
        </div>

        {/* Results */}
        <div className="space-y-6 lg:col-span-2">
          {result ? (
            <>
              {/* Summary */}
              <div className="card">
                <div className="card-header">
                  <h2 className="text-lg font-semibold">Results Summary</h2>
                  <span className="text-xs text-gray-400">
                    {result.iterations_run.toLocaleString()} iterations in{" "}
                    {result.runtime_seconds.toFixed(3)}s
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <CITable label="Stockout Probability" ci={result.stockout_probability} />
                  <CITable label="Days of Supply" ci={result.days_of_supply} />
                  <CITable label="Cost Impact ($)" ci={result.cost_impact} />
                  <CITable label="Delivery Delay (days)" ci={result.delivery_delay_days} />
                </div>
              </div>

              {/* Recommendations */}
              <div className="card">
                <div className="card-header">
                  <h2 className="text-lg font-semibold">Recommendations</h2>
                </div>
                <div className="space-y-2">
                  {result.recommendations.map((rec, i) => (
                    <div key={i} className="rounded-lg bg-blue-50 p-3 text-sm text-blue-800">
                      {rec}
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="card flex h-96 items-center justify-center text-gray-400">
              <div className="text-center">
                <BarChart3 size={48} className="mx-auto mb-3 opacity-30" />
                <p className="text-sm font-medium">Configure and run a simulation</p>
                <p className="text-xs">Results with confidence intervals will appear here</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
