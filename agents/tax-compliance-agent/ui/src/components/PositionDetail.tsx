import { ArrowLeft, FileText, BookOpen, Link2, Shield, Code } from "lucide-react";
import { RiskBadge, StatusBadge, TierBadge, materialityBg } from "./StatusBadge";

interface Props {
  positionId: string;
  onBack: () => void;
}

/* Demo data for the selected position (would come from API in production) */
const POSITION = {
  id: "p1",
  title: "GILTI Inclusion - SG Sub",
  jurisdiction_code: "US-FED",
  entity_name: "Acme Singapore Pte Ltd",
  amount: 2_350_000,
  currency: "USD",
  risk_level: "medium" as const,
  status: "under_review" as const,
  approval_tier: "partner" as const,
  tax_type: "corporate_income",
  analysis:
    "Under IRC Sec. 951A, US shareholders of CFCs must include GILTI in income. " +
    "The Singapore subsidiary's tested income of $3.2M less DTIR (10% of QBAI $8.5M = $850K) " +
    "yields a GILTI inclusion of $2.35M. A 50% deduction under Sec. 250(a)(1)(B)(i) reduces " +
    "the effective rate to 10.5%. Foreign tax credits from Singapore (17% headline rate) may " +
    "offset the US liability under the high-tax exclusion election (Treas. Reg. 1.951A-2(c)(7)).",
  purpose:
    "Determine the GILTI inclusion amount for the Singapore manufacturing subsidiary " +
    "and evaluate available elections and credits.",
  conclusion:
    "The GILTI inclusion of $2.35M is supportable with available Sec. 250 deduction and " +
    "potential high-tax exclusion. Risk level: MEDIUM due to interpretive questions around " +
    "the QBAI calculation for leased assets. Partner review required (materiality > $1M).",
  citations: [
    { authority_type: "statute", citation_ref: "IRC Sec. 951A", title: "GILTI Definition" },
    { authority_type: "statute", citation_ref: "IRC Sec. 250(a)(1)(B)", title: "GILTI Deduction" },
    { authority_type: "regulation", citation_ref: "Treas. Reg. 1.951A-2(c)(7)", title: "High-Tax Exclusion" },
    { authority_type: "guidance", citation_ref: "ITA Sec. 43(1)(a)", title: "SG Corporate Tax Rate 17%" },
  ],
  documents: [
    { id: "d1", filename: "sg_sub_trial_balance_2025.xlsx", link_type: "supporting", size: "245 KB" },
    { id: "d2", filename: "qbai_fixed_assets_schedule.xlsx", link_type: "calculation", size: "128 KB" },
    { id: "d3", filename: "gilti_computation_workpaper.pdf", link_type: "calculation", size: "89 KB" },
    { id: "d4", filename: "board_resolution_high_tax_election.pdf", link_type: "authority", size: "34 KB" },
  ],
  xbrl_preview: `<us-gaap:CurrentForeignTaxExpenseBenefit contextRef="FY_Duration" unitRef="U_USD" decimals="-3">2350000</us-gaap:CurrentForeignTaxExpenseBenefit>`,
  approval_history: [
    { actor: "jsmith", action: "Prepared", date: "2026-10-28", comment: "Approval tier: partner" },
    { actor: "jsmith", action: "Submitted", date: "2026-10-29", comment: "Ready for partner review" },
    { actor: "mwilliams", action: "Review started", date: "2026-10-30", comment: null },
  ],
};

export default function PositionDetail({ positionId: _positionId, onBack }: Props) {
  const p = POSITION;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <button
          onClick={onBack}
          className="rounded-lg border p-2 text-gray-500 transition hover:bg-gray-100"
        >
          <ArrowLeft className="h-4 w-4" />
        </button>
        <div className="flex-1">
          <h1 className="text-xl font-bold text-gray-900">{p.title}</h1>
          <p className="text-sm text-gray-500">
            {p.entity_name} &middot; {p.jurisdiction_code}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <RiskBadge level={p.risk_level} />
          <StatusBadge status={p.status} />
          <TierBadge tier={p.approval_tier} />
        </div>
      </div>

      {/* Materiality bar */}
      <div className={`rounded-lg border px-5 py-3 ${materialityBg(p.amount)}`}>
        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-600">Materiality Amount</span>
          <span className="text-lg font-bold">
            {p.currency} {p.amount.toLocaleString()}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left: Research + Analysis */}
        <div className="space-y-6 lg:col-span-2">
          {/* Purpose */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="border-b px-5 py-3">
              <h2 className="text-sm font-semibold text-gray-900">I. Purpose</h2>
            </div>
            <p className="px-5 py-4 text-sm text-gray-700">{p.purpose}</p>
          </div>

          {/* Analysis */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="border-b px-5 py-3">
              <h2 className="text-sm font-semibold text-gray-900">III. Analysis</h2>
            </div>
            <p className="analysis-prose px-5 py-4">{p.analysis}</p>
          </div>

          {/* Conclusion */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="border-b px-5 py-3">
              <h2 className="text-sm font-semibold text-gray-900">IV. Conclusion</h2>
            </div>
            <p className="px-5 py-4 text-sm text-gray-700">{p.conclusion}</p>
          </div>

          {/* XBRL Preview */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b px-5 py-3">
              <Code className="h-4 w-4 text-gray-400" />
              <h2 className="text-sm font-semibold text-gray-900">XBRL Preview</h2>
            </div>
            <pre className="overflow-x-auto bg-gray-900 px-5 py-4 text-xs text-green-400">
              {p.xbrl_preview}
            </pre>
          </div>
        </div>

        {/* Right sidebar */}
        <div className="space-y-6">
          {/* Citations */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b px-5 py-3">
              <BookOpen className="h-4 w-4 text-gray-400" />
              <h2 className="text-sm font-semibold text-gray-900">
                Citations ({p.citations.length})
              </h2>
            </div>
            <div className="divide-y text-sm">
              {p.citations.map((c, i) => (
                <div key={i} className="px-5 py-2.5">
                  <p className="font-medium text-gray-800">{c.citation_ref}</p>
                  <p className="text-xs text-gray-400">
                    {c.authority_type} &middot; {c.title}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Evidence documents */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b px-5 py-3">
              <Link2 className="h-4 w-4 text-gray-400" />
              <h2 className="text-sm font-semibold text-gray-900">
                Evidence ({p.documents.length})
              </h2>
            </div>
            <div className="divide-y text-sm">
              {p.documents.map((d) => (
                <div key={d.id} className="flex items-center gap-3 px-5 py-2.5">
                  <FileText className="h-4 w-4 text-gray-400" />
                  <div className="flex-1 truncate">
                    <p className="truncate font-medium text-gray-800">
                      {d.filename}
                    </p>
                    <p className="text-xs text-gray-400">
                      {d.link_type} &middot; {d.size}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Approval workflow */}
          <div className="rounded-xl border bg-white shadow-sm">
            <div className="flex items-center gap-2 border-b px-5 py-3">
              <Shield className="h-4 w-4 text-gray-400" />
              <h2 className="text-sm font-semibold text-gray-900">
                Approval Workflow
              </h2>
            </div>
            <div className="px-5 py-3">
              <ol className="relative border-l border-gray-200">
                {p.approval_history.map((ev, i) => (
                  <li key={i} className="mb-4 ml-4 last:mb-0">
                    <div className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white bg-indigo-500" />
                    <p className="text-sm font-medium text-gray-800">
                      {ev.action}
                    </p>
                    <p className="text-xs text-gray-400">
                      {ev.actor} &middot; {ev.date}
                    </p>
                    {ev.comment && (
                      <p className="mt-0.5 text-xs text-gray-500">
                        {ev.comment}
                      </p>
                    )}
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
