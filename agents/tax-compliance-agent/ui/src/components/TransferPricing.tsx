import { useState } from "react";
import { Scale, AlertCircle, TrendingUp } from "lucide-react";

/* ------------------------------------------------------------------ */
/* OECD TP Methods reference data (mirrors backend)                    */
/* ------------------------------------------------------------------ */
const METHODS = [
  { code: "CUP", name: "Comparable Uncontrolled Price", bestFor: "Commodity transactions, quoted instruments, well-known intangibles", ref: "OECD TP Guidelines Ch. II, Para 2.14-2.20" },
  { code: "cost_plus", name: "Cost Plus Method", bestFor: "Manufacturing, contract manufacturing, services", ref: "OECD TP Guidelines Ch. II, Para 2.39-2.55" },
  { code: "resale_price", name: "Resale Price Method", bestFor: "Distribution without substantial value-add", ref: "OECD TP Guidelines Ch. II, Para 2.21-2.38" },
  { code: "TNMM", name: "Transactional Net Margin Method", bestFor: "Most common; routine tested party", ref: "OECD TP Guidelines Ch. II, Para 2.58-2.107" },
  { code: "profit_split", name: "Transactional Profit Split", bestFor: "Highly integrated, unique intangibles on both sides", ref: "OECD TP Guidelines Ch. II, Para 2.108-2.145" },
];

const TRANSACTION_TYPES = [
  "tangible_goods",
  "services",
  "intangibles",
  "financial",
  "cost_sharing",
];

const PLI_OPTIONS = [
  "operating_margin",
  "berry_ratio",
  "net_cost_plus",
  "return_on_assets",
];

/* Benchmark data (mirrors backend _BENCHMARKS) */
const BENCHMARKS: Record<string, Record<string, { q1: string; median: string; q3: string }>> = {
  tangible_goods: { operating_margin: { q1: "2.5", median: "4.0", q3: "6.5" }, net_cost_plus: { q1: "5.0", median: "8.0", q3: "12.0" } },
  services: { operating_margin: { q1: "5.0", median: "8.0", q3: "12.0" }, net_cost_plus: { q1: "7.0", median: "10.0", q3: "15.0" } },
  intangibles: { operating_margin: { q1: "10.0", median: "18.0", q3: "28.0" }, return_on_assets: { q1: "6.0", median: "10.0", q3: "16.0" } },
  financial: { operating_margin: { q1: "1.0", median: "2.0", q3: "3.5" } },
  cost_sharing: { operating_margin: { q1: "10.0", median: "15.0", q3: "22.0" } },
};

export default function TransferPricing() {
  const [txnType, setTxnType] = useState("tangible_goods");
  const [relatedCountry, setRelatedCountry] = useState("");
  const [testedCountry, setTestedCountry] = useState("");
  const [amount, setAmount] = useState("");
  const [pli, setPli] = useState("operating_margin");
  const [pliValue, setPliValue] = useState("");
  const [result, setResult] = useState<null | {
    status: string;
    inIqr: boolean;
    benchmark: { q1: string; median: string; q3: string };
    method: string;
  }>(null);

  const handleAnalyze = (e: React.FormEvent) => {
    e.preventDefault();
    const bm = BENCHMARKS[txnType]?.[pli] ?? { q1: "5.0", median: "8.0", q3: "12.0" };
    const val = parseFloat(pliValue);
    const inIqr = !isNaN(val) && val >= parseFloat(bm.q1) && val <= parseFloat(bm.q3);
    const methodPriority: Record<string, string> = {
      tangible_goods: "CUP", services: "CUP", intangibles: "CUP",
      financial: "CUP", cost_sharing: "profit_split",
    };
    setResult({
      status: !pliValue ? "pending" : inIqr ? "arm_s_length" : "adjustment_required",
      inIqr,
      benchmark: bm,
      method: methodPriority[txnType] ?? "TNMM",
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Transfer Pricing</h1>
        <p className="mt-1 text-sm text-gray-500">
          OECD methods: CUP, Cost Plus, Resale, TNMM, Profit Split.
          Entity selection, intercompany transaction input, and benchmark results.
        </p>
      </div>

      {/* Methods reference */}
      <div className="rounded-xl border bg-white shadow-sm">
        <div className="flex items-center gap-2 border-b px-5 py-3">
          <Scale className="h-4 w-4 text-gray-400" />
          <h2 className="text-sm font-semibold text-gray-900">
            OECD Transfer Pricing Methods
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="border-b bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-5 py-2 text-left">Method</th>
                <th className="px-3 py-2 text-left">Best For</th>
                <th className="px-3 py-2 text-left">Reference</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {METHODS.map((m) => (
                <tr key={m.code}>
                  <td className="px-5 py-2.5 font-medium text-gray-900">{m.name}</td>
                  <td className="px-3 py-2.5 text-gray-600">{m.bestFor}</td>
                  <td className="px-3 py-2.5 text-xs text-gray-400">{m.ref}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Analysis form */}
      <form
        onSubmit={handleAnalyze}
        className="rounded-xl border bg-white p-6 shadow-sm"
      >
        <h2 className="mb-4 text-sm font-semibold text-gray-900">
          Intercompany Transaction Analysis
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-gray-600">Transaction Type</label>
            <select value={txnType} onChange={(e) => setTxnType(e.target.value)}
              className="mt-1 w-full rounded border px-3 py-2 text-sm">
              {TRANSACTION_TYPES.map((t) => (
                <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">Related Party Country</label>
            <input value={relatedCountry} onChange={(e) => setRelatedCountry(e.target.value)}
              placeholder="e.g. DE" className="mt-1 w-full rounded border px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">Tested Party Country</label>
            <input value={testedCountry} onChange={(e) => setTestedCountry(e.target.value)}
              placeholder="e.g. US" className="mt-1 w-full rounded border px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">Transaction Amount (USD)</label>
            <input type="number" value={amount} onChange={(e) => setAmount(e.target.value)}
              placeholder="1000000" className="mt-1 w-full rounded border px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">Profit Level Indicator</label>
            <select value={pli} onChange={(e) => setPli(e.target.value)}
              className="mt-1 w-full rounded border px-3 py-2 text-sm">
              {PLI_OPTIONS.map((o) => (
                <option key={o} value={o}>{o.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600">Tested Party PLI Value (%)</label>
            <input type="number" step="0.01" value={pliValue} onChange={(e) => setPliValue(e.target.value)}
              placeholder="e.g. 5.2" className="mt-1 w-full rounded border px-3 py-2 text-sm" />
          </div>
        </div>
        <button type="submit"
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-indigo-700">
          <TrendingUp className="h-4 w-4" />
          Analyze
        </button>
      </form>

      {/* Result */}
      {result && (
        <div className="rounded-xl border bg-white p-6 shadow-sm">
          <h2 className="mb-3 text-sm font-semibold text-gray-900">Benchmark Results</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border p-4 text-center">
              <p className="text-xs text-gray-500">Selected Method</p>
              <p className="mt-1 text-lg font-bold text-gray-900">{result.method}</p>
            </div>
            <div className="rounded-lg border p-4 text-center">
              <p className="text-xs text-gray-500">IQR Range</p>
              <p className="mt-1 text-lg font-bold text-gray-900">
                {result.benchmark.q1}% - {result.benchmark.q3}%
              </p>
              <p className="text-xs text-gray-400">Median: {result.benchmark.median}%</p>
            </div>
            <div className={`rounded-lg border p-4 text-center ${result.status === "arm_s_length" ? "border-green-300 bg-green-50" : result.status === "pending" ? "border-gray-200 bg-gray-50" : "border-red-300 bg-red-50"}`}>
              <p className="text-xs text-gray-500">Compliance Status</p>
              <p className={`mt-1 text-lg font-bold ${result.status === "arm_s_length" ? "text-green-700" : result.status === "pending" ? "text-gray-600" : "text-red-700"}`}>
                {result.status.replace(/_/g, " ")}
              </p>
            </div>
          </div>
          {result.status === "adjustment_required" && (
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 flex-shrink-0" />
              Tested party PLI is outside the interquartile range. An adjustment
              to the median may be required. Document the position with robust
              comparability analysis.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
