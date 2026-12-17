import type { Severity, DisruptionStatus, ShipmentStatus, AlertPriority } from "../types";

/* ------------------------------------------------------------------ */
/* Colour maps                                                        */
/* ------------------------------------------------------------------ */

const SEVERITY_COLORS: Record<Severity, string> = {
  1: "bg-green-100 text-green-800",
  2: "bg-green-100 text-green-800",
  3: "bg-yellow-100 text-yellow-800",
  4: "bg-orange-100 text-orange-800",
  5: "bg-red-100 text-red-800",
};

const SEVERITY_LABELS: Record<Severity, string> = {
  1: "Minimal",
  2: "Low",
  3: "Moderate",
  4: "High",
  5: "Critical",
};

const DISRUPTION_STATUS_COLORS: Record<DisruptionStatus, string> = {
  reported: "bg-blue-100 text-blue-800",
  analysing: "bg-purple-100 text-purple-800",
  response_planned: "bg-yellow-100 text-yellow-800",
  mitigating: "bg-orange-100 text-orange-800",
  resolved: "bg-green-100 text-green-800",
};

const SHIPMENT_STATUS_COLORS: Record<ShipmentStatus, string> = {
  booked: "bg-gray-100 text-gray-800",
  picked_up: "bg-blue-100 text-blue-800",
  in_transit: "bg-indigo-100 text-indigo-800",
  at_port: "bg-purple-100 text-purple-800",
  customs: "bg-yellow-100 text-yellow-800",
  out_for_delivery: "bg-orange-100 text-orange-800",
  delivered: "bg-green-100 text-green-800",
  exception: "bg-red-100 text-red-800",
};

const ALERT_PRIORITY_COLORS: Record<AlertPriority, string> = {
  info: "bg-blue-100 text-blue-800",
  warning: "bg-yellow-100 text-yellow-800",
  urgent: "bg-orange-100 text-orange-800",
  critical: "bg-red-100 text-red-800",
};

/* ------------------------------------------------------------------ */
/* Components                                                         */
/* ------------------------------------------------------------------ */

function Badge({ className, children }: { className: string; children: React.ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${className}`}>
      {children}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <Badge className={SEVERITY_COLORS[severity]}>
      {SEVERITY_LABELS[severity]} ({severity}/5)
    </Badge>
  );
}

export function DisruptionStatusBadge({ status }: { status: DisruptionStatus }) {
  return (
    <Badge className={DISRUPTION_STATUS_COLORS[status]}>
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

export function ShipmentStatusBadge({ status }: { status: ShipmentStatus }) {
  return (
    <Badge className={SHIPMENT_STATUS_COLORS[status]}>
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

export function AlertPriorityBadge({ priority }: { priority: AlertPriority }) {
  return (
    <Badge className={ALERT_PRIORITY_COLORS[priority]}>
      {priority}
    </Badge>
  );
}

export function RiskLevelBadge({ score }: { score: number }) {
  let cls = "bg-green-100 text-green-800";
  let label = "Low";
  if (score >= 4) {
    cls = "bg-red-100 text-red-800";
    label = "Critical";
  } else if (score >= 3) {
    cls = "bg-orange-100 text-orange-800";
    label = "High";
  } else if (score >= 2) {
    cls = "bg-yellow-100 text-yellow-800";
    label = "Medium";
  }
  return <Badge className={cls}>{label} ({score.toFixed(1)})</Badge>;
}
