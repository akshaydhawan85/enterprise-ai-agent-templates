import { useState } from "react";
import {
  Link2,
  FileText,
  ShieldCheck,
  AlertTriangle,
  Search,
  CheckCircle2,
  XCircle,
} from "lucide-react";

/* ------------------------------------------------------------------ */
/* Demo evidence chain data (mirrors backend evidence/chain.py)        */
/* ------------------------------------------------------------------ */
interface ChainDoc {
  id: string;
  filename: string;
  content_type: string;
  file_hash_sha256: string;
  file_size_bytes: number;
  link_type: "supporting" | "calculation" | "authority";
  uploaded_by: string;
  created_at: string;
}

interface ChainData {
  tax_position_id: string;
  description: string;
  amount: string;
  risk_level: string;
  citations: { authority_type: string; citation_ref: string; title: string }[];
  documents: ChainDoc[];
  chain_hash: string;
  chain_complete: boolean;
  completeness: {
    has_citations: boolean;
    has_supporting_documents: boolean;
    has_calculation_documents: boolean;
    has_authority_documents: boolean;
    issues: string[];
  };
}

const DEMO_CHAINS: ChainData[] = [
  {
    tax_position_id: "p1",
    description: "GILTI Inclusion - SG Sub",
    amount: "2,350,000",
    risk_level: "medium",
    citations: [
      { authority_type: "statute", citation_ref: "IRC Sec. 951A", title: "GILTI" },
      { authority_type: "regulation", citation_ref: "Treas. Reg. 1.951A-2(c)(7)", title: "High-Tax Exclusion" },
    ],
    documents: [
      { id: "d1", filename: "sg_sub_trial_balance_2025.xlsx", content_type: "application/vnd.ms-excel", file_hash_sha256: "a1b2c3d4e5f6...789abc", file_size_bytes: 245000, link_type: "supporting", uploaded_by: "jsmith", created_at: "2026-10-25T10:30:00Z" },
      { id: "d2", filename: "qbai_fixed_assets_schedule.xlsx", content_type: "application/vnd.ms-excel", file_hash_sha256: "f6e5d4c3b2a1...def012", file_size_bytes: 128000, link_type: "calculation", uploaded_by: "jsmith", created_at: "2026-10-26T14:15:00Z" },
      { id: "d3", filename: "board_resolution_high_tax.pdf", content_type: "application/pdf", file_hash_sha256: "123abc456def...789ghi", file_size_bytes: 34000, link_type: "authority", uploaded_by: "tpatel", created_at: "2026-10-27T09:00:00Z" },
    ],
    chain_hash: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    chain_complete: true,
    completeness: {
      has_citations: true,
      has_supporting_documents: true,
      has_calculation_documents: true,
      has_authority_documents: true,
      issues: [],
    },
  },
  {
    tax_position_id: "p4",
    description: "CA Apportionment Adjustment",
    amount: "85,000",
    risk_level: "low",
    citations: [
      { authority_type: "statute", citation_ref: "Cal. Rev. & Tax. Code Sec. 25136", title: "Market-Based Sourcing" },
    ],
    documents: [
      { id: "d5", filename: "ca_apportionment_calc.xlsx", content_type: "application/vnd.ms-excel", file_hash_sha256: "abcdef012345...678901", file_size_bytes: 95000, link_type: "calculation", uploaded_by: "jsmith", created_at: "2026-10-28T16:00:00Z" },
    ],
    chain_hash: "abc123def456789012345678901234567890abcdef123456789012345678901234",
    chain_complete: false,
    completeness: {
      has_citations: true,
      has_supporting_documents: false,
      has_calculation_documents: true,
      has_authority_documents: false,
      issues: ["No supporting documents attached", "No authority documents attached"],
    },
  },
];

const LINK_TYPE_COLORS: Record<string, string> = {
  supporting: "bg-blue-100 text-blue-700",
  calculation: "bg-purple-100 text-purple-700",
  authority: "bg-amber-100 text-amber-700",
};

export default function EvidenceChainView() {
  const [search, setSearch] = useState("");

  const filtered = DEMO_CHAINS.filter(
    (c) =>
      !search ||
      c.description.toLowerCase().includes(search.toLowerCase()) ||
      c.tax_position_id.includes(search)
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Evidence Chain</h1>
        <p className="mt-1 text-sm text-gray-500">
          Linked documents per position: financial statements, board minutes,
          management memos, external advice. Cryptographic integrity verification.
        </p>
      </div>

      {/* Search */}
      <div className="flex items-center gap-3 rounded-xl border bg-white px-5 py-3 shadow-sm">
        <Search className="h-4 w-4 text-gray-400" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by position description or ID..."
          className="flex-1 border-0 text-sm focus:outline-none"
        />
      </div>

      {/* Chains */}
      {filtered.map((chain) => (
        <div
          key={chain.tax_position_id}
          className="rounded-xl border bg-white shadow-sm"
        >
          {/* Header */}
          <div className="flex items-center justify-between border-b px-5 py-3">
            <div className="flex items-center gap-3">
              <Link2 className="h-4 w-4 text-gray-400" />
              <div>
                <h3 className="font-semibold text-gray-900">
                  {chain.description}
                </h3>
                <p className="text-xs text-gray-400">
                  Position: {chain.tax_position_id} &middot; Amount: ${chain.amount}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {chain.chain_complete ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-semibold text-green-800">
                  <CheckCircle2 className="h-3 w-3" />
                  Complete
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-800">
                  <XCircle className="h-3 w-3" />
                  Incomplete
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-0 divide-y lg:grid-cols-2 lg:divide-x lg:divide-y-0">
            {/* Citations */}
            <div className="p-5">
              <h4 className="mb-2 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-gray-500">
                <ShieldCheck className="h-3.5 w-3.5" />
                Authority Citations ({chain.citations.length})
              </h4>
              <div className="space-y-2">
                {chain.citations.map((c, i) => (
                  <div key={i} className="rounded border bg-gray-50 px-3 py-2 text-sm">
                    <p className="font-medium text-gray-800">{c.citation_ref}</p>
                    <p className="text-xs text-gray-400">
                      {c.authority_type} &middot; {c.title}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            {/* Documents */}
            <div className="p-5">
              <h4 className="mb-2 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-gray-500">
                <FileText className="h-3.5 w-3.5" />
                Linked Documents ({chain.documents.length})
              </h4>
              <div className="space-y-2">
                {chain.documents.map((d) => (
                  <div key={d.id} className="rounded border bg-gray-50 px-3 py-2 text-sm">
                    <div className="flex items-center justify-between">
                      <p className="font-medium text-gray-800 truncate">
                        {d.filename}
                      </p>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${LINK_TYPE_COLORS[d.link_type] ?? "bg-gray-100 text-gray-600"}`}
                      >
                        {d.link_type}
                      </span>
                    </div>
                    <p className="text-xs text-gray-400">
                      SHA-256: {d.file_hash_sha256.slice(0, 16)}... &middot;{" "}
                      {(d.file_size_bytes / 1024).toFixed(0)} KB &middot;{" "}
                      {d.uploaded_by}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Integrity + completeness footer */}
          <div className="border-t bg-gray-50 px-5 py-3">
            <div className="flex flex-wrap items-center gap-4 text-xs">
              <span className="text-gray-500">
                Chain Hash:{" "}
                <code className="rounded bg-gray-200 px-1 py-0.5 font-mono text-gray-700">
                  {chain.chain_hash.slice(0, 24)}...
                </code>
              </span>
              {chain.completeness.issues.length > 0 && (
                <div className="flex items-start gap-1 text-red-600">
                  <AlertTriangle className="mt-0.5 h-3 w-3 flex-shrink-0" />
                  <span>{chain.completeness.issues.join("; ")}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      ))}

      {filtered.length === 0 && (
        <div className="rounded-xl border bg-white px-5 py-10 text-center text-gray-400 shadow-sm">
          No evidence chains match the search criteria.
        </div>
      )}
    </div>
  );
}
