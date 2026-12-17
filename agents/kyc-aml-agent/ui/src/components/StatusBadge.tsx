import React from "react";
import type { RiskLevel, AlertStatus, CaseStatus, SARStatus } from "../types";

const riskColors: Record<RiskLevel, string> = {
  low: "bg-green-600 text-white",
  medium: "bg-yellow-500 text-black",
  high: "bg-red-500 text-white",
  critical: "bg-red-700 text-white pulse-critical",
};

const alertColors: Record<AlertStatus, string> = {
  new: "bg-blue-500 text-white",
  acknowledged: "bg-yellow-500 text-black",
  investigating: "bg-orange-500 text-white",
  escalated: "bg-red-500 text-white",
  resolved: "bg-green-600 text-white",
  false_positive: "bg-gray-500 text-white",
};

const caseColors: Record<CaseStatus, string> = {
  new: "bg-blue-500 text-white",
  investigating: "bg-orange-500 text-white",
  escalated: "bg-red-500 text-white",
  resolved: "bg-green-600 text-white",
  sar_filed: "bg-purple-600 text-white",
  closed: "bg-gray-500 text-white",
};

const sarColors: Record<SARStatus, string> = {
  draft: "bg-gray-500 text-white",
  review: "bg-yellow-500 text-black",
  approved: "bg-blue-500 text-white",
  filed: "bg-green-600 text-white",
  acknowledged: "bg-green-700 text-white",
};

interface Props {
  type: "risk" | "alert" | "case" | "sar";
  value: string;
}

export default function StatusBadge({ type, value }: Props) {
  let colorClass = "bg-gray-500 text-white";
  const label = value.replace(/_/g, " ").toUpperCase();

  if (type === "risk") colorClass = riskColors[value as RiskLevel] || colorClass;
  if (type === "alert") colorClass = alertColors[value as AlertStatus] || colorClass;
  if (type === "case") colorClass = caseColors[value as CaseStatus] || colorClass;
  if (type === "sar") colorClass = sarColors[value as SARStatus] || colorClass;

  return (
    <span
      className={`inline-block px-2 py-0.5 rounded text-xs font-bold tracking-wide ${colorClass}`}
    >
      {label}
    </span>
  );
}
