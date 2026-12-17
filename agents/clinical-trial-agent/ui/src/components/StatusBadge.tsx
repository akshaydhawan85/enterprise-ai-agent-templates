import { MatchStatus, IRBDecision, ConsentStatus, TrialStatus, TrialPhase } from "../types";

/* -----------------------------------------------------------------------
   Reusable badge components for clinical trial statuses.
   Color mapping follows the healthcare specification:
     - Match: pending = gray, matched = green, no_match = red,
       review_required = amber, irb_pending = blue, irb_approved = green,
       irb_rejected = red
     - Consent: granted = green, denied = red, withdrawn = orange, expired = gray
     - IRB: pending = amber, approved = green, rejected = red,
       modifications_required = blue
     - Score: 80-100 = green, 60-79 = yellow, below 60 = red
   ----------------------------------------------------------------------- */

/* ---- Match Status Badge ---- */

const matchStatusColors: Record<MatchStatus, string> = {
  [MatchStatus.PENDING]: "bg-gray-100 text-gray-700 ring-gray-300",
  [MatchStatus.MATCHED]: "bg-green-50 text-green-700 ring-green-300",
  [MatchStatus.NO_MATCH]: "bg-red-50 text-red-700 ring-red-300",
  [MatchStatus.REVIEW_REQUIRED]: "bg-amber-50 text-amber-700 ring-amber-300",
  [MatchStatus.IRB_PENDING]: "bg-blue-50 text-blue-700 ring-blue-300",
  [MatchStatus.IRB_APPROVED]: "bg-green-50 text-green-700 ring-green-300",
  [MatchStatus.IRB_REJECTED]: "bg-red-50 text-red-700 ring-red-300",
};

const matchStatusLabels: Record<MatchStatus, string> = {
  [MatchStatus.PENDING]: "Pending",
  [MatchStatus.MATCHED]: "Matched",
  [MatchStatus.NO_MATCH]: "No Match",
  [MatchStatus.REVIEW_REQUIRED]: "Review Required",
  [MatchStatus.IRB_PENDING]: "IRB Pending",
  [MatchStatus.IRB_APPROVED]: "IRB Approved",
  [MatchStatus.IRB_REJECTED]: "IRB Rejected",
};

export function MatchStatusBadge({ status }: { status: MatchStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${matchStatusColors[status] ?? "bg-gray-100 text-gray-700 ring-gray-300"}`}
    >
      {matchStatusLabels[status] ?? status}
    </span>
  );
}

/* ---- IRB Decision Badge ---- */

const irbColors: Record<IRBDecision, string> = {
  [IRBDecision.PENDING]: "bg-amber-50 text-amber-700 ring-amber-300",
  [IRBDecision.APPROVED]: "bg-green-50 text-green-700 ring-green-300",
  [IRBDecision.REJECTED]: "bg-red-50 text-red-700 ring-red-300",
  [IRBDecision.MODIFICATIONS_REQUIRED]: "bg-blue-50 text-blue-700 ring-blue-300",
};

const irbLabels: Record<IRBDecision, string> = {
  [IRBDecision.PENDING]: "Pending",
  [IRBDecision.APPROVED]: "Approved",
  [IRBDecision.REJECTED]: "Rejected",
  [IRBDecision.MODIFICATIONS_REQUIRED]: "Modifications Required",
};

export function IRBDecisionBadge({ decision }: { decision: IRBDecision }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${irbColors[decision] ?? "bg-gray-100 text-gray-700 ring-gray-300"}`}
    >
      {irbLabels[decision] ?? decision}
    </span>
  );
}

/* ---- Consent Status Badge ---- */

const consentColors: Record<ConsentStatus, string> = {
  [ConsentStatus.GRANTED]: "bg-green-50 text-green-700 ring-green-300",
  [ConsentStatus.DENIED]: "bg-red-50 text-red-700 ring-red-300",
  [ConsentStatus.WITHDRAWN]: "bg-orange-50 text-orange-700 ring-orange-300",
  [ConsentStatus.EXPIRED]: "bg-gray-100 text-gray-600 ring-gray-300",
};

export function ConsentStatusBadge({ status }: { status: ConsentStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${consentColors[status] ?? "bg-gray-100 text-gray-600 ring-gray-300"}`}
    >
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

/* ---- Trial Status Badge ---- */

const trialStatusColors: Record<TrialStatus, string> = {
  [TrialStatus.RECRUITING]: "bg-green-50 text-green-700 ring-green-300",
  [TrialStatus.NOT_YET_RECRUITING]: "bg-blue-50 text-blue-700 ring-blue-300",
  [TrialStatus.ENROLLING_BY_INVITATION]: "bg-indigo-50 text-indigo-700 ring-indigo-300",
  [TrialStatus.ACTIVE_NOT_RECRUITING]: "bg-amber-50 text-amber-700 ring-amber-300",
  [TrialStatus.COMPLETED]: "bg-gray-100 text-gray-700 ring-gray-300",
  [TrialStatus.SUSPENDED]: "bg-orange-50 text-orange-700 ring-orange-300",
  [TrialStatus.TERMINATED]: "bg-red-50 text-red-700 ring-red-300",
  [TrialStatus.WITHDRAWN]: "bg-red-50 text-red-600 ring-red-300",
};

export function TrialStatusBadge({ status }: { status: TrialStatus }) {
  const label = status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${trialStatusColors[status] ?? "bg-gray-100 text-gray-700 ring-gray-300"}`}
    >
      {label}
    </span>
  );
}

/* ---- Trial Phase Badge ---- */

export function TrialPhaseBadge({ phase }: { phase: TrialPhase | null }) {
  if (!phase) return null;
  return (
    <span className="inline-flex items-center rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-medium text-purple-700 ring-1 ring-inset ring-purple-300">
      {phase}
    </span>
  );
}

/* ---- Match Score Badge ---- */

function scoreColor(score: number): string {
  const pct = score * 100;
  if (pct >= 80) return "bg-green-100 text-green-800 ring-green-500";
  if (pct >= 60) return "bg-yellow-100 text-yellow-800 ring-yellow-500";
  return "bg-red-100 text-red-800 ring-red-500";
}

export function ScoreBadge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold ring-1 ring-inset ${scoreColor(score)}`}
    >
      {pct}%
    </span>
  );
}

/** Returns the Tailwind text color class for a given score (0-1). */
export function scoreTextColor(score: number): string {
  const pct = score * 100;
  if (pct >= 80) return "text-green-600";
  if (pct >= 60) return "text-yellow-600";
  return "text-red-600";
}

/* ---- Confidence Bar ---- */

export function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  let barColor: string;
  if (value > 0.7) barColor = "bg-green-500";
  else if (value > 0.4) barColor = "bg-yellow-500";
  else barColor = "bg-red-500";

  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 rounded-full bg-gray-200">
        <div
          className={`h-2 rounded-full transition-all ${barColor}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs text-gray-500">{pct}%</span>
    </div>
  );
}

/* ---- Criterion Met/Not-Met Indicator ---- */

export function CriterionIndicator({ met }: { met: boolean | null }) {
  if (met === true) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-green-700">
        <span className="h-2 w-2 rounded-full bg-green-500" />
        Met
      </span>
    );
  }
  if (met === false) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-red-700">
        <span className="h-2 w-2 rounded-full bg-red-500" />
        Not Met
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700">
      <span className="h-2 w-2 rounded-full bg-amber-400" />
      Unknown
    </span>
  );
}
