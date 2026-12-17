import { useState } from "react";
import { FileText, Filter, Search } from "lucide-react";
import type { RiskLevel, WorkpaperStatus, TaxType, ApprovalTier } from "../types";
import { RiskBadge, StatusBadge, materialityColor, TierBadge } from "./StatusBadge";

/* ------------------------------------------------------------------ */
/* Demo data (in production this comes from GET /workpapers)           */
/* ------------------------------------------------------------------ */
interface PositionRow {
  id: string;
  title: string;
  jurisdiction_code: string;
  entity_name: string;
  amount: number;
  currency: string;
  risk_level: RiskLevel;
  status: WorkpaperStatus;
  approval_tier: ApprovalTier | null;
  tax_type: TaxType;
}

const DEMO_POSITIONS: PositionRow[] = [
  { id: "p1", title: "GILTI Inclusion - SG Sub", jurisdiction_code: "US-FED", entity_name: "Acme Singapore Pte Ltd", amount: 2_350_000, currency: "USD", risk_level: "medium", status: "under_review", approval_tier: "partner", tax_type: "corporate_income" },
  { id: "p2", title: "R&D Enhanced Deduction", jurisdiction_code: "UK", entity_name: "Acme Advisory UK Ltd", amount: 480_000, currency: "GBP", risk_level: "low", status: "approved", approval_tier: "manager", tax_type: "corporate_income" },
  { id: "p3", title: "Intercompany Royalty - DE to US", jurisdiction_code: "DE", entity_name: "Acme GmbH", amount: 1_200_000, currency: "EUR", risk_level: "high", status: "submitted", approval_tier: "partner", tax_type: "transfer_pricing" },
  { id: "p4", title: "CA Apportionment Adjustment", jurisdiction_code: "US-CA", entity_name: "Acme US Holdings Inc", amount: 85_000, currency: "USD", risk_level: "low", status: "draft", approval_tier: "associate", tax_type: "corporate_income" },
  { id: "p5", title: "SG Startup Exemption", jurisdiction_code: "SG", entity_name: "Acme Singapore Pte Ltd", amount: 52_000, currency: "SGD", risk_level: "low", status: "filed", approval_tier: "associate", tax_type: "corporate_income" },
  { id: "p6", title: "BEAT Analysis - Intercompany Services", jurisdiction_code: "US-FED", entity_name: "Acme US Holdings Inc", amount: 4_500_000, currency: "USD", risk_level: "critical", status: "prepared", approval_tier: "partner", tax_type: "corporate_income" },
];

interface Props {
  onSelect: (id: string) => void;
}

export default function PositionList({ onSelect }: Props) {
  const [search, setSearch] = useState("");
  const [filterJurisdiction, setFilterJurisdiction] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterRisk, setFilterRisk] = useState("");

  const filtered = DEMO_POSITIONS.filter((p) => {
    if (search && !`${p.title} ${p.entity_name}`.toLowerCase().includes(search.toLowerCase())) return false;
    if (filterJurisdiction && p.jurisdiction_code !== filterJurisdiction) return false;
    if (filterStatus && p.status !== filterStatus) return false;
    if (filterRisk && p.risk_level !== filterRisk) return false;
    return true;
  });

  const uniqueJurisdictions = [...new Set(DEMO_POSITIONS.map((p) => p.jurisdiction_code))];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Tax Positions</h1>
        <p className="mt-1 text-sm text-gray-500">
          All positions across jurisdictions with status and approval tracking.
        </p>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-white px-5 py-3 shadow-sm">
        <Filter className="h-4 w-4 text-gray-400" />

        <div className="relative">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-gray-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search..."
            className="rounded border border-gray-200 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-400 focus:outline-none"
          />
        </div>

        <select
          value={filterJurisdiction}
          onChange={(e) => setFilterJurisdiction(e.target.value)}
          className="rounded border border-gray-200 px-2 py-1.5 text-xs"
        >
          <option value="">All Jurisdictions</option>
          {uniqueJurisdictions.map((j) => (
            <option key={j} value={j}>{j}</option>
          ))}
        </select>

        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="rounded border border-gray-200 px-2 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          {["draft","prepared","submitted","under_review","approved","returned","filed"].map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
          ))}
        </select>

        <select
          value={filterRisk}
          onChange={(e) => setFilterRisk(e.target.value)}
          className="rounded border border-gray-200 px-2 py-1.5 text-xs"
        >
          <option value="">All Risk Levels</option>
          {["low","medium","high","critical"].map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border bg-white shadow-sm">
        <table className="w-full text-sm">
          <thead className="border-b bg-gray-50 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
            <tr>
              <th className="px-5 py-3">Position</th>
              <th className="px-3 py-3">Jurisdiction</th>
              <th className="px-3 py-3">Entity</th>
              <th className="px-3 py-3 text-right">Amount</th>
              <th className="px-3 py-3">Risk</th>
              <th className="px-3 py-3">Status</th>
              <th className="px-3 py-3">Approval</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {filtered.map((p) => (
              <tr
                key={p.id}
                className="cursor-pointer transition hover:bg-gray-50"
                onClick={() => onSelect(p.id)}
              >
                <td className="px-5 py-3">
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-gray-400" />
                    <span className="font-medium text-gray-900">{p.title}</span>
                  </div>
                </td>
                <td className="px-3 py-3">
                  <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                    {p.jurisdiction_code}
                  </span>
                </td>
                <td className="px-3 py-3 text-gray-600">{p.entity_name}</td>
                <td className={`px-3 py-3 text-right font-mono ${materialityColor(p.amount)}`}>
                  {p.currency} {p.amount.toLocaleString()}
                </td>
                <td className="px-3 py-3">
                  <RiskBadge level={p.risk_level} />
                </td>
                <td className="px-3 py-3">
                  <StatusBadge status={p.status} />
                </td>
                <td className="px-3 py-3">
                  {p.approval_tier && <TierBadge tier={p.approval_tier} />}
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="px-5 py-8 text-center text-gray-400">
                  No positions match the current filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
