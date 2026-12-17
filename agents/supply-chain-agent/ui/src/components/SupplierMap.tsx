import { Factory } from "lucide-react";
import { RiskLevelBadge } from "./StatusBadge";

/* ------------------------------------------------------------------ */
/* Mock supplier data                                                 */
/* ------------------------------------------------------------------ */

interface SupplierRow {
  id: string;
  name: string;
  country: string;
  region: string;
  tier: number;
  reliability_score: number;
  lead_time_days: number;
  risk_score: number;
  materials: string[];
  alternatives: string[];
  status: "active" | "at_risk" | "disrupted";
}

const SUPPLIERS: SupplierRow[] = [
  {
    id: "SUP-001",
    name: "TechComp Taiwan",
    country: "Taiwan",
    region: "East Asia",
    tier: 1,
    reliability_score: 0.94,
    lead_time_days: 12,
    risk_score: 3.8,
    materials: ["MAT-100", "MAT-200", "MAT-300"],
    alternatives: ["EuroSupply GmbH", "Alternate Mfg Co"],
    status: "at_risk",
  },
  {
    id: "SUP-002",
    name: "EuroSupply GmbH",
    country: "Germany",
    region: "Europe",
    tier: 1,
    reliability_score: 0.93,
    lead_time_days: 10,
    risk_score: 1.5,
    materials: ["MAT-100", "MAT-500"],
    alternatives: ["TechComp Taiwan"],
    status: "active",
  },
  {
    id: "SUP-003",
    name: "Alternate Mfg Co",
    country: "Vietnam",
    region: "Southeast Asia",
    tier: 1,
    reliability_score: 0.88,
    lead_time_days: 14,
    risk_score: 2.1,
    materials: ["MAT-200", "MAT-400"],
    alternatives: ["SecondSource Ltd"],
    status: "active",
  },
  {
    id: "SUP-004",
    name: "SecondSource Ltd",
    country: "India",
    region: "South Asia",
    tier: 2,
    reliability_score: 0.82,
    lead_time_days: 21,
    risk_score: 2.4,
    materials: ["MAT-400", "MAT-600"],
    alternatives: ["Alternate Mfg Co"],
    status: "active",
  },
  {
    id: "SUP-005",
    name: "PacificParts Inc",
    country: "USA",
    region: "Americas",
    tier: 2,
    reliability_score: 0.76,
    lead_time_days: 7,
    risk_score: 1.2,
    materials: ["MAT-700"],
    alternatives: [],
    status: "active",
  },
  {
    id: "SUP-006",
    name: "Shanghai Electronics",
    country: "China",
    region: "East Asia",
    tier: 1,
    reliability_score: 0.89,
    lead_time_days: 15,
    risk_score: 3.2,
    materials: ["MAT-100", "MAT-300", "MAT-800"],
    alternatives: ["TechComp Taiwan", "EuroSupply GmbH"],
    status: "disrupted",
  },
  {
    id: "SUP-007",
    name: "NordPrecision AB",
    country: "Sweden",
    region: "Europe",
    tier: 3,
    reliability_score: 0.96,
    lead_time_days: 18,
    risk_score: 1.0,
    materials: ["MAT-900"],
    alternatives: [],
    status: "active",
  },
  {
    id: "SUP-008",
    name: "BrasilComp SA",
    country: "Brazil",
    region: "South America",
    tier: 2,
    reliability_score: 0.79,
    lead_time_days: 25,
    risk_score: 2.8,
    materials: ["MAT-600", "MAT-700"],
    alternatives: ["PacificParts Inc"],
    status: "active",
  },
];

const STATUS_STYLES: Record<string, string> = {
  active: "bg-green-100 text-green-700",
  at_risk: "bg-yellow-100 text-yellow-700",
  disrupted: "bg-red-100 text-red-700",
};

/* ------------------------------------------------------------------ */
/* Component                                                          */
/* ------------------------------------------------------------------ */

export default function SupplierMap() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Supplier Network</h1>
        <p className="mt-1 text-sm text-gray-500">
          Health scores, risk levels, and alternative supplier mapping
        </p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="card text-center">
          <p className="text-2xl font-bold text-gray-900">{SUPPLIERS.length}</p>
          <p className="text-xs text-gray-500">Total Suppliers</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-green-600">
            {SUPPLIERS.filter((s) => s.status === "active").length}
          </p>
          <p className="text-xs text-gray-500">Active</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-yellow-600">
            {SUPPLIERS.filter((s) => s.status === "at_risk").length}
          </p>
          <p className="text-xs text-gray-500">At Risk</p>
        </div>
        <div className="card text-center">
          <p className="text-2xl font-bold text-red-600">
            {SUPPLIERS.filter((s) => s.status === "disrupted").length}
          </p>
          <p className="text-xs text-gray-500">Disrupted</p>
        </div>
      </div>

      {/* Table */}
      <div className="card">
        <div className="card-header">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Factory size={18} className="text-purple-500" />
            Supplier Directory
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs font-medium uppercase text-gray-500">
                <th className="pb-2">Supplier</th>
                <th className="pb-2">Country</th>
                <th className="pb-2">Tier</th>
                <th className="pb-2 text-right">Reliability</th>
                <th className="pb-2 text-right">Lead Time</th>
                <th className="pb-2">Risk</th>
                <th className="pb-2">Materials</th>
                <th className="pb-2">Alternatives</th>
                <th className="pb-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-50">
              {SUPPLIERS.map((s) => (
                <tr key={s.id} className="hover:bg-gray-50">
                  <td className="py-2.5">
                    <p className="font-medium">{s.name}</p>
                    <p className="text-xs text-gray-400">{s.id}</p>
                  </td>
                  <td className="py-2.5 text-gray-600">{s.country}</td>
                  <td className="py-2.5 text-center">T{s.tier}</td>
                  <td className="py-2.5 text-right">
                    <span
                      className={`font-medium ${
                        s.reliability_score >= 0.9
                          ? "text-green-600"
                          : s.reliability_score >= 0.8
                            ? "text-yellow-600"
                            : "text-red-600"
                      }`}
                    >
                      {(s.reliability_score * 100).toFixed(0)}%
                    </span>
                  </td>
                  <td className="py-2.5 text-right text-gray-600">{s.lead_time_days}d</td>
                  <td className="py-2.5">
                    <RiskLevelBadge score={s.risk_score} />
                  </td>
                  <td className="py-2.5">
                    <div className="flex flex-wrap gap-1">
                      {s.materials.slice(0, 3).map((m) => (
                        <span
                          key={m}
                          className="inline-flex rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600"
                        >
                          {m}
                        </span>
                      ))}
                      {s.materials.length > 3 && (
                        <span className="text-xs text-gray-400">
                          +{s.materials.length - 3}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-2.5">
                    {s.alternatives.length > 0 ? (
                      <div className="text-xs text-gray-500">
                        {s.alternatives.join(", ")}
                      </div>
                    ) : (
                      <span className="text-xs text-red-500">Single source</span>
                    )}
                  </td>
                  <td className="py-2.5">
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize ${STATUS_STYLES[s.status]}`}
                    >
                      {s.status.replace("_", " ")}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
