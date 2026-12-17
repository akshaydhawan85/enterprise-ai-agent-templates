import React from "react";
import type { AuthStatus, Urgency, PayerDecision } from "../types";

const authColors: Record<AuthStatus, string> = {
  draft: "bg-gray-500 text-white",
  submitted: "bg-blue-500 text-white",
  in_review: "bg-yellow-500 text-black",
  approved: "bg-green-600 text-white",
  denied: "bg-red-600 text-white",
  appeal: "bg-purple-600 text-white",
  expired: "bg-gray-400 text-white",
  cancelled: "bg-gray-500 text-white",
};

const urgencyColors: Record<Urgency, string> = {
  urgent: "bg-red-600 text-white pulse-urgent",
  standard: "bg-blue-500 text-white",
  retrospective: "bg-gray-500 text-white",
};

const decisionColors: Record<PayerDecision, string> = {
  approved: "bg-green-600 text-white",
  denied: "bg-red-600 text-white",
  pending: "bg-yellow-500 text-black",
  partial: "bg-orange-500 text-white",
  modified: "bg-blue-500 text-white",
  cancelled: "bg-gray-500 text-white",
};

const mnScoreColor = (score: number): string => {
  if (score >= 75) return "bg-green-600 text-white";
  if (score >= 50) return "bg-yellow-500 text-black";
  if (score >= 25) return "bg-orange-500 text-white";
  return "bg-red-600 text-white";
};

interface Props {
  type: "auth" | "urgency" | "decision" | "mn-score";
  value: string;
}

export default function StatusBadge({ type, value }: Props) {
  let colorClass = "bg-gray-500 text-white";
  let label = value.replace(/_/g, " ").toUpperCase();

  if (type === "auth") {
    colorClass = authColors[value as AuthStatus] || colorClass;
  } else if (type === "urgency") {
    colorClass = urgencyColors[value as Urgency] || colorClass;
  } else if (type === "decision") {
    colorClass = decisionColors[value as PayerDecision] || colorClass;
  } else if (type === "mn-score") {
    const score = parseInt(value, 10);
    colorClass = mnScoreColor(score);
    label = `MN: ${value}`;
  }

  return (
    <span
      className={`inline-block px-2 py-0.5 rounded text-xs font-bold tracking-wide ${colorClass}`}
    >
      {label}
    </span>
  );
}
