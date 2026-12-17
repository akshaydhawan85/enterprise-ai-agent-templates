import React from "react";
import clsx from "clsx";
import type { FindingSeverity, FindingStatus, DocumentStatus } from "../types";

/* ------------------------------------------------------------------ */
/* Severity badge                                                      */
/* ------------------------------------------------------------------ */

const SEVERITY_STYLES: Record<FindingSeverity, string> = {
  critical: "bg-red-600 text-white",
  high: "bg-orange-500 text-white",
  medium: "bg-amber-500 text-white",
  low: "bg-yellow-400 text-gray-900",
  informational: "bg-gray-400 text-white",
};

export function SeverityBadge({ severity }: { severity: FindingSeverity }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide",
        SEVERITY_STYLES[severity],
      )}
    >
      {severity}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Finding status badge                                                */
/* ------------------------------------------------------------------ */

const STATUS_STYLES: Record<FindingStatus, string> = {
  draft: "bg-gray-200 text-gray-700",
  in_review: "bg-blue-100 text-blue-800",
  approved: "bg-green-100 text-green-800",
  needs_revision: "bg-amber-100 text-amber-800",
  final: "bg-emerald-600 text-white",
  rejected: "bg-red-100 text-red-800",
};

const STATUS_LABELS: Record<FindingStatus, string> = {
  draft: "Draft",
  in_review: "In Review",
  approved: "Approved",
  needs_revision: "Needs Revision",
  final: "Final",
  rejected: "Rejected",
};

export function FindingStatusBadge({ status }: { status: FindingStatus }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        STATUS_STYLES[status],
      )}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Document status badge                                               */
/* ------------------------------------------------------------------ */

const DOC_STATUS_STYLES: Record<DocumentStatus, string> = {
  pending: "bg-gray-200 text-gray-700",
  processing: "bg-blue-100 text-blue-800 animate-pulse",
  processed: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
};

export function DocStatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        DOC_STATUS_STYLES[status],
      )}
    >
      {status}
    </span>
  );
}
