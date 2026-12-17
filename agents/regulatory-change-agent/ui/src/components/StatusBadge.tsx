import { AssessmentStatus, ActionItemPriority, ActionItemStatus } from "../types";

/* -----------------------------------------------------------------------
   Reusable badge components for status, priority, and impact.
   Color mapping follows the specification:
     - DRAFT = gray, PENDING_REVIEW = amber, APPROVED = green, REJECTED = red
     - CRITICAL = red, HIGH = orange, MEDIUM = yellow, LOW = blue
     - Impact: 1-2 = green-500, 3 = yellow-500, 4 = orange-500, 5 = red-500
     - Confidence: >0.7 = green, >0.4 = yellow, <=0.4 = red
   ----------------------------------------------------------------------- */

/* ---- Assessment Status Badge ---- */

const statusColors: Record<AssessmentStatus, string> = {
  [AssessmentStatus.DRAFT]: "bg-gray-100 text-gray-700 ring-gray-300",
  [AssessmentStatus.PENDING_REVIEW]: "bg-amber-50 text-amber-700 ring-amber-300",
  [AssessmentStatus.APPROVED]: "bg-green-50 text-green-700 ring-green-300",
  [AssessmentStatus.REJECTED]: "bg-red-50 text-red-700 ring-red-300",
};

const statusLabels: Record<AssessmentStatus, string> = {
  [AssessmentStatus.DRAFT]: "Draft",
  [AssessmentStatus.PENDING_REVIEW]: "Pending Review",
  [AssessmentStatus.APPROVED]: "Approved",
  [AssessmentStatus.REJECTED]: "Rejected",
};

export function AssessmentStatusBadge({ status }: { status: AssessmentStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${statusColors[status] ?? "bg-gray-100 text-gray-700 ring-gray-300"}`}
    >
      {statusLabels[status] ?? status}
    </span>
  );
}

/* ---- Priority Badge ---- */

const priorityColors: Record<ActionItemPriority, string> = {
  [ActionItemPriority.CRITICAL]: "bg-red-600 text-white",
  [ActionItemPriority.HIGH]: "bg-orange-500 text-white",
  [ActionItemPriority.MEDIUM]: "bg-yellow-400 text-yellow-900",
  [ActionItemPriority.LOW]: "bg-blue-100 text-blue-700",
};

export function PriorityBadge({ priority }: { priority: ActionItemPriority }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${priorityColors[priority] ?? "bg-gray-200 text-gray-700"}`}
    >
      {priority}
    </span>
  );
}

/* ---- Action Item Status Badge ---- */

const actionStatusColors: Record<ActionItemStatus, string> = {
  [ActionItemStatus.OPEN]: "bg-blue-50 text-blue-700 ring-blue-300",
  [ActionItemStatus.IN_PROGRESS]: "bg-indigo-50 text-indigo-700 ring-indigo-300",
  [ActionItemStatus.COMPLETED]: "bg-green-50 text-green-700 ring-green-300",
  [ActionItemStatus.CANCELLED]: "bg-gray-100 text-gray-500 ring-gray-300",
};

export function ActionStatusBadge({ status }: { status: ActionItemStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${actionStatusColors[status] ?? "bg-gray-100 text-gray-500 ring-gray-300"}`}
    >
      {status.replace(/_/g, " ")}
    </span>
  );
}

/* ---- Impact Score Badge ---- */

function impactScoreColor(score: number): string {
  if (score <= 2) return "bg-green-100 text-green-800 ring-green-500";
  if (score === 3) return "bg-yellow-100 text-yellow-800 ring-yellow-500";
  if (score === 4) return "bg-orange-100 text-orange-800 ring-orange-500";
  return "bg-red-100 text-red-800 ring-red-500";
}

export function ImpactBadge({ score }: { score: number }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold ring-1 ring-inset ${impactScoreColor(score)}`}
    >
      Impact: {score}/5
    </span>
  );
}

/** Returns just the Tailwind text color class for a given impact score. */
export function impactTextColor(score: number): string {
  if (score <= 2) return "text-green-500";
  if (score === 3) return "text-yellow-500";
  if (score === 4) return "text-orange-500";
  return "text-red-500";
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
